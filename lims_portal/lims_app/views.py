from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.conf import settings
from django.contrib.auth.hashers import make_password, check_password
from django.core.files.storage import FileSystemStorage
from datetime import datetime, timedelta
from functools import wraps
import os

from .db import (
    books_col, readers_col, rentals_col, users_col,
    get_object_id, clean_doc, clean_docs
)

# ==========================================
# Decorators for Authentication & Roles
# ==========================================

def login_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if 'user_id' not in request.session:
            messages.warning(request, "Please log in to access BOOKELETED.")
            return redirect('/login')
        return view_func(request, *args, **kwargs)
    return wrapper

def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if 'user_id' not in request.session:
            messages.warning(request, "Please log in first.")
            return redirect('/login')
        if request.session.get('role') != 'admin':
            messages.error(request, "Access denied. Admin privileges required.")
            return redirect('/home')
        return view_func(request, *args, **kwargs)
    return wrapper

# ==========================================
# Authentication Views
# ==========================================

def login_view(request):
    if 'user_id' in request.session:
        return redirect('/home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '').strip()

        user = users_col.find_one({'username': username})
        if user and check_password(password, user['password']):
            # Set session variables
            request.session['user_id'] = str(user['_id'])
            request.session['username'] = user['username']
            request.session['role'] = user['role']

            # If user is a reader, fetch or link their reader profile ID
            if user['role'] == 'reader':
                reader_profile = readers_col.find_one({'user_id': str(user['_id'])})
                if reader_profile:
                    request.session['reader_id'] = str(reader_profile['_id'])
                    request.session['reader_name'] = reader_profile['reader_name']
                else:
                    # Create fallback reader profile if missing
                    new_reader = {
                        'reference_id': f"REF-{username.upper()}",
                        'reader_name': username,
                        'reader_contact': 'Not Provided',
                        'reader_address': 'Not Provided',
                        'active': True,
                        'user_id': str(user['_id'])
                    }
                    result = readers_col.insert_one(new_reader)
                    request.session['reader_id'] = str(result.inserted_id)
                    request.session['reader_name'] = username
            
            messages.success(request, f"Welcome back, {username}!")
            return redirect('/home')
        else:
            messages.error(request, "Invalid username or password.")
            return render(request, 'login.html')
            
    return render(request, 'login.html')


def register_view(request):
    if 'user_id' in request.session:
        return redirect('/home')

    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '').strip()
        role = request.POST.get('role', 'reader')

        # Check fields
        if not username or not password or not email:
            messages.error(request, "Please fill out all fields.")
            return render(request, 'register.html')

        # Check existing user
        if users_col.find_one({'username': username}):
            messages.error(request, "Username is already taken.")
            return render(request, 'register.html')

        # Admin passcode verification
        if role == 'admin':
            admin_passcode = request.POST.get('admin_passcode', '').strip()
            if admin_passcode != 'admin123':
                messages.error(request, "Incorrect admin passcode. Cannot register as Admin.")
                return render(request, 'register.html')

        # Create user
        hashed_password = make_password(password)
        new_user = {
            'username': username,
            'email': email,
            'password': hashed_password,
            'role': role,
            'created_at': timezone.now()
        }
        user_result = users_col.insert_one(new_user)
        user_id_str = str(user_result.inserted_id)

        # Create reader profile if role is reader
        if role == 'reader':
            reader_name = request.POST.get('reader_name', username).strip() or username
            reader_contact = request.POST.get('reader_contact', '').strip() or 'Not Provided'
            reader_address = request.POST.get('reader_address', '').strip() or 'Not Provided'
            
            new_reader = {
                'reference_id': f"REF-{username.upper()}",
                'reader_name': reader_name,
                'reader_contact': reader_contact,
                'reader_address': reader_address,
                'active': True,
                'user_id': user_id_str
            }
            readers_col.insert_one(new_reader)

        messages.success(request, "Registration successful! You can now log in.")
        return redirect('/login')

    return render(request, 'register.html')


def logout_view(request):
    request.session.flush()
    messages.info(request, "Logged out successfully.")
    return redirect('/login')


def home_redirect(request):
    return redirect('/home')

# ==========================================
# Core Platform Features
# ==========================================

@login_required
def home(request):
    # Fetch platform stats
    total_books = books_col.count_documents({})
    active_rentals = rentals_col.count_documents({'status': {'$in': ['active', 'overdue']}})
    overdue_rentals = rentals_col.count_documents({'status': 'overdue'})
    total_readers = readers_col.count_documents({'active': True})

    # Fetch recently added books
    recent_books = clean_docs(list(books_col.find().sort('created_at', -1).limit(4)))

    context = {
        'current_tab': 'home',
        'total_books': total_books,
        'active_rentals': active_rentals,
        'overdue_rentals': overdue_rentals,
        'total_readers': total_readers,
        'recent_books': recent_books
    }
    return render(request, 'home.html', context)


@login_required
def books_tab(request):
    search_query = request.GET.get('search', '').strip()
    query = {}
    
    if search_query:
        query = {
            '$or': [
                {'title': {'$regex': search_query, '$options': 'i'}},
                {'author': {'$regex': search_query, '$options': 'i'}},
                {'isbn': {'$regex': search_query, '$options': 'i'}},
                {'category': {'$regex': search_query, '$options': 'i'}},
                {'publisher': {'$regex': search_query, '$options': 'i'}}
            ]
        }

    books = clean_docs(list(books_col.find(query).sort('created_at', -1)))
    
    # Fetch readers for the admin's rental form dropdown
    readers = clean_docs(list(readers_col.find({'active': True})))

    context = {
        'current_tab': 'books',
        'books': books,
        'search_query': search_query,
        'readers': readers
    }
    return render(request, 'books.html', context)


@admin_required
def add_book(request):
    if request.method == 'POST':
        title = request.POST.get('book_title', '').strip()
        author = request.POST.get('book_author', '').strip()
        isbn = request.POST.get('book_isbn', '').strip()
        category = request.POST.get('book_category', '').strip()
        publisher = request.POST.get('book_publisher', '').strip()

        if not title or not author or not isbn:
            messages.error(request, "Title, Author, and ISBN are required fields.")
            return redirect('/books')

        # Check unique ISBN in MongoDB
        if books_col.find_one({'isbn': isbn}):
            messages.error(request, "A book with this ISBN already exists!")
            return redirect('/books')

        book_file_url = None
        if 'book_file' in request.FILES:
            uploaded_file = request.FILES['book_file']
            fs = FileSystemStorage()
            filename = fs.save(f"books/{uploaded_file.name}", uploaded_file)
            book_file_url = fs.url(filename)

        new_book = {
            'title': title,
            'author': author,
            'isbn': isbn,
            'category': category,
            'publisher': publisher,
            'status': 'available',
            'book_file': book_file_url,
            'created_at': timezone.now(),
            'updated_at': timezone.now()
        }

        books_col.insert_one(new_book)
        messages.success(request, f'Book "{title}" added successfully!')
        
    return redirect('/books')


@admin_required
def delete_book(request, book_id):
    book = books_col.find_one({'_id': get_object_id(book_id)})
    if not book:
        messages.error(request, "Book not found.")
        return redirect('/books')

    # Terminate active rentals of this book
    rentals_col.delete_many({'book_id': get_object_id(book_id)})
    
    # Delete the book document
    books_col.delete_one({'_id': get_object_id(book_id)})
    
    # Remove file from storage if present
    if book.get('book_file'):
        file_path = os.path.join(settings.MEDIA_ROOT, book['book_file'].replace('/media/', ''))
        if os.path.exists(file_path):
            try:
                os.remove(file_path)
            except Exception:
                pass

    messages.success(request, f'Book "{book["title"]}" and its rentals were deleted.')
    return redirect('/books')


@login_required
def rent_book(request, book_id):
    if request.method == 'POST':
        book = books_col.find_one({'_id': get_object_id(book_id)})
        if not book:
            messages.error(request, "Book not found.")
            return redirect('/books')

        if book.get('status') != 'available':
            messages.error(request, "This book is not available for rental.")
            return redirect('/books')

        # Determine reader profile
        if request.session.get('role') == 'admin':
            reader_id = request.POST.get('reader_id')
            if not reader_id:
                messages.error(request, "Please select a reader.")
                return redirect('/books')
        else:
            # Current logged-in reader
            reader_id = request.session.get('reader_id')

        reader_obj = readers_col.find_one({'_id': get_object_id(reader_id)})
        if not reader_obj:
            messages.error(request, "Reader profile not found.")
            return redirect('/books')

        # Create rental document
        rental_date = timezone.now()
        due_date = rental_date + timedelta(days=14)  # 2 weeks rental period
        
        rental = {
            'book_id': get_object_id(book_id),
            'reader_id': get_object_id(reader_id),
            'rental_date': rental_date,
            'due_date': due_date,
            'return_date': None,
            'status': 'active',
            'fine_amount': 0.0,
            'notes': request.POST.get('notes', '').strip()
        }
        
        rentals_col.insert_one(rental)
        
        # Update book status to rented
        books_col.update_one({'_id': get_object_id(book_id)}, {'$set': {'status': 'rented'}})

        messages.success(request, f'Book "{book["title"]}" successfully rented to {reader_obj["reader_name"]}!')
        
    return redirect('/books')


@login_required
def my_bag(request):
    search_query = request.GET.get('search', '').strip()
    reader_id_filter = request.GET.get('reader_id')
    current_time = timezone.now()

    # Determine user access and filter rentals
    if request.session.get('role') == 'admin':
        # Admin views all active/overdue rentals
        rental_query = {'status': {'$in': ['active', 'overdue']}}
        if reader_id_filter:
            rental_query['reader_id'] = get_object_id(reader_id_filter)
    else:
        # Reader views their own active/overdue rentals
        reader_id = request.session.get('reader_id')
        rental_query = {
            'reader_id': get_object_id(reader_id),
            'status': {'$in': ['active', 'overdue']}
        }

    raw_rentals = list(rentals_col.find(rental_query).sort('rental_date', -1))
    
    # Process & update overdue states and fines, and join collections manually
    rentals = []
    overdue_count = 0
    active_count = 0
    unique_readers_set = set()

    for rental in raw_rentals:
        # Fetch related Book and Reader documents
        book_doc = books_col.find_one({'_id': rental['book_id']})
        reader_doc = readers_col.find_one({'_id': rental['reader_id']})
        
        if not book_doc or not reader_doc:
            continue

        # Check search query matching book or reader details
        if search_query:
            match = (
                search_query.lower() in book_doc['title'].lower() or
                search_query.lower() in book_doc['author'].lower() or
                search_query.lower() in book_doc['isbn'].lower() or
                search_query.lower() in reader_doc['reader_name'].lower() or
                search_query.lower() in reader_doc['reference_id'].lower()
            )
            if not match:
                continue

        # Overdue Check & dynamic fine calculation ($1/day)
        status = rental.get('status', 'active')
        fine_amount = rental.get('fine_amount', 0.0)
        
        # Calculate dynamic fine if active and past due date
        # Note: timezone-aware comparison
        if status in ['active', 'overdue'] and current_time > rental['due_date']:
            status = 'overdue'
            overdue_days = (current_time - rental['due_date']).days
            fine_amount = float(overdue_days * 1.0)
            
            # Persist the status and fine update in MongoDB
            rentals_col.update_one(
                {'_id': rental['_id']},
                {'$set': {'status': 'overdue', 'fine_amount': fine_amount}}
            )

        if status == 'overdue':
            overdue_count += 1
        else:
            active_count += 1
            
        unique_readers_set.add(str(rental['reader_id']))

        # Prepare clean display item
        rental_item = {
            'id': str(rental['_id']),
            'book': clean_doc(book_doc),
            'reader': clean_doc(reader_doc),
            'rental_date': rental['rental_date'],
            'due_date': rental['due_date'],
            'return_date': rental.get('return_date'),
            'status': status,
            'fine_amount': fine_amount,
            'notes': rental.get('notes', '')
        }
        rentals.append(rental_item)

    # Fetch active readers for filter dropdown (Admins only)
    readers = clean_docs(list(readers_col.find({'active': True})))

    context = {
        'current_tab': 'my_bag',
        'rentals': rentals,
        'search_query': search_query,
        'overdue_count': overdue_count,
        'active_count': active_count,
        'unique_readers': len(unique_readers_set),
        'readers': readers,
        'reader_id_filter': reader_id_filter
    }
    
    return render(request, 'my-bag.html', context)


@login_required
def return_book(request, rental_id):
    if request.method == 'POST':
        rental = rentals_col.find_one({'_id': get_object_id(rental_id)})
        if not rental:
            messages.error(request, "Rental record not found.")
            return redirect('/my-bag')

        # Update rental status
        rentals_col.update_one(
            {'_id': get_object_id(rental_id)},
            {'$set': {
                'status': 'returned',
                'return_date': timezone.now()
            }}
        )

        # Update book status to available
        books_col.update_one(
            {'_id': rental['book_id']},
            {'$set': {'status': 'available'}}
        )

        book_doc = books_col.find_one({'_id': rental['book_id']})
        book_title = book_doc['title'] if book_doc else "Selected Book"
        messages.success(request, f'Book "{book_title}" returned successfully!')
        
    return redirect('/my-bag')


@admin_required
def readers_tab(request):
    readers = clean_docs(list(readers_col.find()))
    return render(request, 'readers.html', {
        'current_tab': 'readers',
        'readers': readers
    })


@admin_required
def save_reader(request):
    if request.method == 'POST':
        ref_id = request.POST.get('reader_ref_id', '').strip()
        name = request.POST.get('reader_name', '').strip()
        contact = request.POST.get('reader_contact', '').strip()
        address = request.POST.get('address', '').strip()

        if not ref_id or not name:
            messages.error(request, "Reference ID and Reader Name are required.")
            return redirect('/readers')

        new_reader = {
            'reference_id': ref_id,
            'reader_name': name,
            'reader_contact': contact,
            'reader_address': address,
            'active': True,
            'user_id': None  # Admin created profile has no direct linked authentication user initially
        }

        readers_col.insert_one(new_reader)
        messages.success(request, 'Reader profile added successfully!')
        
    return redirect('/readers')


def get_readers_ajax(request):
    """AJAX endpoint to load readers list dynamically inside modal dropdowns"""
    readers = list(readers_col.find({'active': True}))
    cleaned = [{'id': str(r['_id']), 'reader_name': r['reader_name']} for r in readers]
    return JsonResponse(cleaned, safe=False)


# ==========================================
# Profile, Edit Book, History & Stats
# ==========================================

@login_required
def profile_view(request):
    user_id = request.session['user_id']
    user = users_col.find_one({'_id': get_object_id(user_id)})
    if not user:
        messages.error(request, "User not found.")
        return redirect('/home')

    user = clean_doc(user)
    reader = None
    total_rentals = 0
    active_rentals = 0
    returned_rentals = 0

    if user.get('role') == 'reader':
        reader = clean_doc(readers_col.find_one({'user_id': user_id}))
        if reader:
            reader_oid = get_object_id(reader['id'])
            total_rentals = rentals_col.count_documents({'reader_id': reader_oid})
            active_rentals = rentals_col.count_documents({
                'reader_id': reader_oid,
                'status': {'$in': ['active', 'overdue']}
            })
            returned_rentals = rentals_col.count_documents({
                'reader_id': reader_oid,
                'status': 'returned'
            })

    context = {
        'current_tab': 'profile',
        'user': user,
        'reader': reader,
        'total_rentals': total_rentals,
        'active_rentals': active_rentals,
        'returned_rentals': returned_rentals,
    }
    return render(request, 'profile.html', context)


@admin_required
def edit_book(request, book_id):
    book = books_col.find_one({'_id': get_object_id(book_id)})
    if not book:
        messages.error(request, "Book not found.")
        return redirect('/books')

    if request.method == 'POST':
        title = request.POST.get('book_title', '').strip()
        author = request.POST.get('book_author', '').strip()
        isbn = request.POST.get('book_isbn', '').strip()
        category = request.POST.get('book_category', '').strip()
        publisher = request.POST.get('book_publisher', '').strip()

        if not title or not author or not isbn:
            messages.error(request, "Title, Author, and ISBN are required fields.")
            return render(request, 'edit_book.html', {'book': clean_doc(book)})

        # Check unique ISBN if changed
        if isbn != book.get('isbn'):
            if books_col.find_one({'isbn': isbn}):
                messages.error(request, "A book with this ISBN already exists!")
                return render(request, 'edit_book.html', {'book': clean_doc(book)})

        update_fields = {
            'title': title,
            'author': author,
            'isbn': isbn,
            'category': category,
            'publisher': publisher,
            'updated_at': timezone.now()
        }

        if 'book_file' in request.FILES:
            uploaded_file = request.FILES['book_file']
            fs = FileSystemStorage()
            filename = fs.save(f"books/{uploaded_file.name}", uploaded_file)
            update_fields['book_file'] = fs.url(filename)

        books_col.update_one(
            {'_id': get_object_id(book_id)},
            {'$set': update_fields}
        )

        messages.success(request, f'Book "{title}" updated successfully!')
        return redirect('/books')

    return render(request, 'edit_book.html', {'book': clean_doc(book)})


@login_required
def rental_history(request):
    search_query = request.GET.get('search', '').strip()

    if request.session.get('role') == 'admin':
        rental_query = {}
    else:
        reader_id = request.session.get('reader_id')
        rental_query = {'reader_id': get_object_id(reader_id)}

    raw_rentals = list(rentals_col.find(rental_query).sort('rental_date', -1))

    rentals = []
    for rental in raw_rentals:
        book_doc = books_col.find_one({'_id': rental['book_id']})
        reader_doc = readers_col.find_one({'_id': rental['reader_id']})

        if not book_doc or not reader_doc:
            continue

        if search_query:
            match = (
                search_query.lower() in book_doc['title'].lower() or
                search_query.lower() in book_doc['author'].lower() or
                search_query.lower() in book_doc['isbn'].lower() or
                search_query.lower() in reader_doc['reader_name'].lower() or
                search_query.lower() in reader_doc['reference_id'].lower()
            )
            if not match:
                continue

        rental_item = {
            'id': str(rental['_id']),
            'book': clean_doc(book_doc),
            'reader': clean_doc(reader_doc),
            'rental_date': rental['rental_date'],
            'due_date': rental['due_date'],
            'return_date': rental.get('return_date'),
            'status': rental.get('status', 'active'),
            'fine_amount': rental.get('fine_amount', 0.0),
            'notes': rental.get('notes', '')
        }
        rentals.append(rental_item)

    context = {
        'current_tab': 'history',
        'rentals': rentals,
        'search_query': search_query,
    }
    return render(request, 'history.html', context)


@login_required
def api_stats(request):
    total_books = books_col.count_documents({})
    available_books = books_col.count_documents({'status': 'available'})
    rented_books = books_col.count_documents({'status': 'rented'})
    total_readers = readers_col.count_documents({})
    total_rentals = rentals_col.count_documents({})
    active_rentals = rentals_col.count_documents({'status': 'active'})
    overdue_rentals = rentals_col.count_documents({'status': 'overdue'})
    returned_rentals = rentals_col.count_documents({'status': 'returned'})

    # Sum fine_amount from all overdue rentals
    pipeline = [
        {'$match': {'status': 'overdue'}},
        {'$group': {'_id': None, 'total_fines': {'$sum': '$fine_amount'}}}
    ]
    fines_result = list(rentals_col.aggregate(pipeline))
    total_fines = fines_result[0]['total_fines'] if fines_result else 0.0

    data = {
        'total_books': total_books,
        'available_books': available_books,
        'rented_books': rented_books,
        'total_readers': total_readers,
        'total_rentals': total_rentals,
        'active_rentals': active_rentals,
        'overdue_rentals': overdue_rentals,
        'returned_rentals': returned_rentals,
        'total_fines': total_fines,
    }
    return JsonResponse(data)