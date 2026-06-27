import os
import django
from datetime import timedelta

# Set settings module and setup Django to utilize hashers
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'lims_portal.settings')
django.setup()

from django.contrib.auth.hashers import make_password
from django.utils import timezone
from lims_app.db import users_col, books_col, readers_col, rentals_col

def seed_db():
    print("Connecting to MongoDB and clearing existing catalog data...")
    # Clear collections to avoid duplication
    users_col.delete_many({})
    books_col.delete_many({})
    readers_col.delete_many({})
    rentals_col.delete_many({})
    
    # 1. Create Admin Account
    admin_pwd = make_password('admin123')
    admin_user = {
        'username': 'admin',
        'password': admin_pwd,
        'email': 'admin@bookeleted.com',
        'role': 'admin',
        'created_at': timezone.now()
    }
    users_col.insert_one(admin_user)
    print("SUCCESS: Created Admin Account -> Username: admin | Password: admin123")

    # 2. Create Reader Account
    reader_pwd = make_password('reader123')
    reader_user = {
        'username': 'reader',
        'password': reader_pwd,
        'email': 'reader@bookeleted.com',
        'role': 'reader',
        'created_at': timezone.now()
    }
    reader_inserted = users_col.insert_one(reader_user)
    reader_user_id = str(reader_inserted.inserted_id)
    print("SUCCESS: Created Reader Account -> Username: reader | Password: reader123")

    # 3. Create Reader Profile linked to the reader account
    reader_profile = {
        'reference_id': 'REF-READER',
        'reader_name': 'Sample Reader User',
        'reader_contact': '+1 555-0100',
        'reader_address': '123 Library Lane, Reading City',
        'active': True,
        'user_id': reader_user_id
    }
    readers_col.insert_one(reader_profile)
    print("SUCCESS: Registered Reader Profile linked to 'reader' account.")

    # 4. Insert Premium Initial Books
    sample_books = [
        {
            'title': 'The Intelligent Investor',
            'author': 'Benjamin Graham',
            'isbn': '9780060555665',
            'category': 'Finance',
            'publisher': 'HarperBusiness',
            'status': 'available',
            'book_file': None,
            'created_at': timezone.now(),
            'updated_at': timezone.now()
        },
        {
            'title': 'The Overthinking Cure',
            'author': 'Nick Trenton',
            'isbn': '9781956983030',
            'category': 'Self-Help',
            'publisher': 'Nick Trenton Publications',
            'status': 'available',
            'book_file': None,
            'created_at': timezone.now() - timedelta(days=1),
            'updated_at': timezone.now() - timedelta(days=1)
        },
        {
            'title': 'Zero to One',
            'author': 'Peter Thiel',
            'isbn': '9780804139298',
            'category': 'Business',
            'publisher': 'Crown Business',
            'status': 'available',
            'book_file': None,
            'created_at': timezone.now() - timedelta(days=2),
            'updated_at': timezone.now() - timedelta(days=2)
        }
    ]
    books_col.insert_many(sample_books)
    print("SUCCESS: Seeded initial book collection.")
    print("Database seeding completed successfully!")

if __name__ == '__main__':
    seed_db()
