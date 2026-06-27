# BOOKELETED Backend Deep Dive - How MongoDB Powers Your App

This guide walks through **every place MongoDB is used** in BOOKELETED, explains **why** each operation works the way it does, and teaches you the core concepts so you can extend the backend yourself.

---

## 1. Architecture Overview

```mermaid
graph TB
    subgraph "Browser"
        U["User Browser"]
    end
    
    subgraph "Django Server"
        URL["urls.py - Route Matching"]
        V["views.py - Business Logic"]
        T["Templates - HTML Rendering"]
        DB["db.py - MongoDB Connection Layer"]
    end
    
    subgraph "MongoDB Server localhost:27017"
        MDB["Database: bookeleted"]
        C1["Collection: users"]
        C2["Collection: books"]
        C3["Collection: readers"]
        C4["Collection: rentals"]
    end
    
    U -->|"HTTP Request"| URL
    URL --> V
    V --> DB
    DB -->|"PyMongo Driver"| MDB
    MDB --> C1
    MDB --> C2
    MDB --> C3
    MDB --> C4
    V --> T
    T -->|"HTML Response"| U
```

### How the request flows:
1. **User** clicks a link or submits a form in the browser
2. **Django's URL router** ([urls.py](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/urls.py)) matches the URL to a view function
3. **The view function** ([views.py](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py)) contains the business logic - it talks to MongoDB via the connection layer
4. **The connection layer** ([db.py](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/db.py)) provides collection handles and helper functions
5. **MongoDB** stores and retrieves data as JSON-like documents
6. The view passes data to a **template** which renders HTML back to the browser

---

## 2. MongoDB vs SQL - The Core Difference

Before we dive into code, understand this fundamental shift:

| Concept | SQL (SQLite/PostgreSQL) | MongoDB |
|---------|------------------------|---------|
| Storage unit | **Row** in a table | **Document** (like a Python dict) |
| Schema | Fixed columns, defined upfront | Flexible - each doc can have different fields |
| Primary Key | `id` (auto-increment integer) | `_id` (auto-generated `ObjectId` hex string) |
| Relationships | Foreign Keys + JOINs | Manual references (store `_id` of related doc) |
| Query Language | SQL (`SELECT * FROM...`) | PyMongo methods (`.find()`, `.insert_one()`, etc.) |

### What a MongoDB document looks like:

```python
# A "book" document stored in the "books" collection:
{
    "_id": ObjectId("6830a1b2c3d4e5f6a7b8c9d0"),   # Auto-generated unique ID
    "title": "The Intelligent Investor",
    "author": "Benjamin Graham",
    "isbn": "9780060555665",
    "category": "Finance",
    "publisher": "HarperBusiness",
    "status": "available",                            # No enum constraints - just a string
    "book_file": None,
    "created_at": datetime(2026, 6, 27, 8, 0, 0),
    "updated_at": datetime(2026, 6, 27, 8, 0, 0)
}
```

> [!IMPORTANT]
> In SQL, you define tables with strict columns. In MongoDB, you just insert a Python dictionary and it becomes a document. There's no `CREATE TABLE` step.

---

## 3. The Connection Layer - [db.py](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/db.py)

This is the **foundation** of the entire backend. Every view imports from here.

### Line-by-line breakdown:

```python
import pymongo          # The official MongoDB driver for Python
import mongomock        # An in-memory fake MongoDB (fallback if real server is down)
from bson.objectid import ObjectId  # MongoDB's special ID type

MONGO_URI = 'mongodb://localhost:27017/'  # Your MongoDB is running here
DB_NAME = 'bookeleted'                   # The database name we chose
```

**Connection with graceful fallback:**
```python
try:
    # Step 1: Create a client connection to MongoDB
    client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=1500)
    
    # Step 2: "Ping" the server to verify it's actually running
    client.admin.command('ping')
    
    # Step 3: Select our database (creates it if it doesn't exist!)
    db = client[DB_NAME]
    is_mock = False
    
except Exception:
    # If MongoDB isn't running, use an in-memory fake
    client = mongomock.MongoClient()
    db = client[DB_NAME]
    is_mock = True
```

> [!TIP]
> **Why `client[DB_NAME]`?** In MongoDB, databases and collections are created **lazily** - they don't exist until you insert the first document. `client['bookeleted']` doesn't create anything yet; it just gives you a handle.

**Collection handles - these are like "table references":**
```python
books_col   = db['books']     # Handle to the "books" collection
readers_col = db['readers']   # Handle to the "readers" collection
rentals_col = db['rentals']   # Handle to the "rentals" collection
users_col   = db['users']     # Handle to the "users" collection
```

**Helper functions:**
```python
def get_object_id(id_str):
    """Converts a string like '6830a1b2c3d4e5f6a7b8c9d0' into an ObjectId.
    MongoDB uses ObjectId internally, but URLs and templates use strings."""
    return ObjectId(id_str) if id_str else None

def clean_doc(doc):
    """Templates can't use ObjectId directly, so we add a string 'id' field."""
    if doc and '_id' in doc:
        doc['id'] = str(doc['_id'])  # '6830a1b2...' as a string
    return doc
```

> [!NOTE]
> **Why do we need `clean_doc`?** MongoDB's `_id` is an `ObjectId` object, not a string. Django templates can't render it in URLs. So we create `doc['id']` as a plain string version that templates can use in links like `/books/delete/{{ book.id }}/`.

---

## 4. Every MongoDB Operation in BOOKELETED

Here is a complete map of **every single MongoDB call** in the project, organized by the CRUD pattern:

### CREATE Operations (`.insert_one()` / `.insert_many()`)

| Where | Collection | What it does |
|-------|-----------|--------------|
| [views.py:125](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L125) | `users_col` | Inserts a new user document on registration |
| [views.py:142](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L142) | `readers_col` | Inserts a reader profile linked to the new user |
| [views.py:76](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L76) | `readers_col` | Auto-creates reader profile during login if missing |
| [views.py:252](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L252) | `books_col` | Inserts a new book document (admin only) |
| [views.py:326](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L326) | `rentals_col` | Creates a new rental transaction |

**Example - Creating a user during registration:**

```python
# In register_view(), line 116-126:
hashed_password = make_password(password)     # Django's secure hashing

new_user = {                                   # This Python dict becomes a MongoDB document
    'username': username,
    'email': email,
    'password': hashed_password,               # Never store plaintext passwords!
    'role': role,                              # 'admin' or 'reader'
    'created_at': timezone.now()
}

user_result = users_col.insert_one(new_user)   # INSERT INTO users VALUES(...)
user_id_str = str(user_result.inserted_id)     # Get the auto-generated _id back
```

> [!IMPORTANT]
> `insert_one()` returns an `InsertOneResult` object. The `.inserted_id` property gives you the `ObjectId` that MongoDB automatically assigned. This is how we link documents together (like foreign keys).

---

### READ Operations (`.find()` / `.find_one()` / `.count_documents()`)

| Where | Collection | What it does | MongoDB equivalent of |
|-------|-----------|--------------|----------------------|
| [views.py:53](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L53) | `users_col` | Find user by username for login | `SELECT * FROM users WHERE username=?` |
| [views.py:62](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L62) | `readers_col` | Find reader profile by user_id | `SELECT * FROM readers WHERE user_id=?` |
| [views.py:166-169](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L166-L169) | Multiple | Count documents for dashboard stats | `SELECT COUNT(*) FROM...` |
| [views.py:172](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L172) | `books_col` | Get recent books sorted by date | `SELECT * FROM books ORDER BY created_at DESC LIMIT 4` |
| [views.py:190-201](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L190-L201) | `books_col` | Search books with regex | `SELECT * FROM books WHERE title LIKE '%query%'` |

**Example - Dashboard statistics (Home page):**

```python
# In home(), lines 166-172:
total_books    = books_col.count_documents({})                    # COUNT all books
active_rentals = rentals_col.count_documents(                     # COUNT with a filter
    {'status': {'$in': ['active', 'overdue']}}                    # WHERE status IN ('active','overdue')
)
overdue_rentals = rentals_col.count_documents({'status': 'overdue'})
total_readers   = readers_col.count_documents({'active': True})   # WHERE active = true

# Get the 4 most recently added books, sorted newest first
recent_books = list(
    books_col.find()           # SELECT * FROM books
    .sort('created_at', -1)    # ORDER BY created_at DESC
    .limit(4)                  # LIMIT 4
)
```

**Example - Searching books with regex (powerful!):**

```python
# In books_tab(), lines 190-199:
if search_query:
    query = {
        '$or': [   # WHERE ... OR ... OR ... (matches ANY condition)
            {'title':     {'$regex': search_query, '$options': 'i'}},  # Case-insensitive regex
            {'author':    {'$regex': search_query, '$options': 'i'}},
            {'isbn':      {'$regex': search_query, '$options': 'i'}},
            {'category':  {'$regex': search_query, '$options': 'i'}},
            {'publisher': {'$regex': search_query, '$options': 'i'}}
        ]
    }

books = list(books_col.find(query).sort('created_at', -1))
```

> [!TIP]
> **`$regex` with `$options: 'i'`** is MongoDB's way of doing case-insensitive `LIKE '%text%'` searches. The `$or` operator lets you search across multiple fields at once.

---

### UPDATE Operations (`.update_one()` with `$set`)

| Where | Collection | What it does |
|-------|-----------|--------------|
| [views.py:329](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L329) | `books_col` | Set book status to 'rented' after rental | 
| [views.py:396-398](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L396-L398) | `rentals_col` | Update overdue status and fine amount |
| [views.py:448-453](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L448-L453) | `rentals_col` | Mark rental as 'returned' with timestamp |
| [views.py:457-459](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L457-L459) | `books_col` | Set book status back to 'available' on return |

**Example - Renting a book (two-step update):**

```python
# Step 1: Mark the book as rented
books_col.update_one(
    {'_id': get_object_id(book_id)},        # WHERE _id = ?  (the filter)
    {'$set': {'status': 'rented'}}           # SET status = 'rented'  (the update)
)

# Step 2: Create the rental document
rental = {
    'book_id': get_object_id(book_id),       # Reference to the book (like a foreign key)
    'reader_id': get_object_id(reader_id),   # Reference to the reader
    'rental_date': timezone.now(),
    'due_date': rental_date + timedelta(days=14),
    'status': 'active',
    'fine_amount': 0.0
}
rentals_col.insert_one(rental)
```

> [!IMPORTANT]
> **`$set` operator**: This is MongoDB's way of updating specific fields without replacing the entire document. Without `$set`, `update_one` would **replace** the whole document with just `{'status': 'rented'}`, losing all other fields!

**Example - Dynamic fine calculation in My Bag:**

```python
# In my_bag(), lines 390-399:
if current_time > rental['due_date']:
    status = 'overdue'
    overdue_days = (current_time - rental['due_date']).days
    fine_amount = float(overdue_days * 1.0)    # $1 per day
    
    # Persist the calculated fine back to MongoDB
    rentals_col.update_one(
        {'_id': rental['_id']},                 # Find THIS specific rental
        {'$set': {
            'status': 'overdue',
            'fine_amount': fine_amount           # Store the computed fine
        }}
    )
```

---

### DELETE Operations (`.delete_one()` / `.delete_many()`)

| Where | Collection | What it does |
|-------|-----------|--------------|
| [views.py:266](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L266) | `rentals_col` | Delete all rentals for a book being deleted |
| [views.py:269](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/views.py#L269) | `books_col` | Delete the book document itself |

**Example - Deleting a book (cascading delete):**

```python
# In delete_book(), lines 260-269:

# Step 1: Find the book first (to get its title for the success message)
book = books_col.find_one({'_id': get_object_id(book_id)})

# Step 2: Delete ALL rental records that reference this book
# This is like CASCADE DELETE in SQL - but we do it manually
rentals_col.delete_many({'book_id': get_object_id(book_id)})

# Step 3: Delete the book itself
books_col.delete_one({'_id': get_object_id(book_id)})
```

> [!WARNING]
> **No automatic cascading!** In SQL with foreign keys, `ON DELETE CASCADE` automatically removes child rows. In MongoDB, **you must manually delete related documents**. If you forget, you'll have "orphaned" rental documents pointing to a deleted book.

---

## 5. How Documents Reference Each Other

Since MongoDB doesn't have JOINs, we store references manually and resolve them in Python:

```mermaid
erDiagram
    USERS ||--o| READERS : "user_id links to"
    READERS ||--o{ RENTALS : "reader_id references"
    BOOKS ||--o{ RENTALS : "book_id references"
    
    USERS {
        ObjectId _id
        string username
        string email
        string password
        string role
    }
    
    READERS {
        ObjectId _id
        string reference_id
        string reader_name
        string user_id
        bool active
    }
    
    BOOKS {
        ObjectId _id
        string title
        string author
        string isbn
        string status
    }
    
    RENTALS {
        ObjectId _id
        ObjectId book_id
        ObjectId reader_id
        datetime rental_date
        datetime due_date
        string status
        float fine_amount
    }
```

**Manual "JOIN" in Python (My Bag view):**

```python
# In my_bag(), lines 364-370:
for rental in raw_rentals:
    # This is the equivalent of a SQL JOIN - we do it manually
    book_doc   = books_col.find_one({'_id': rental['book_id']})     # JOIN books ON rental.book_id = books._id
    reader_doc = readers_col.find_one({'_id': rental['reader_id']}) # JOIN readers ON rental.reader_id = readers._id
    
    if not book_doc or not reader_doc:
        continue   # Skip if referenced document was deleted (orphan protection)
```

> [!NOTE]
> This "manual join" pattern is the biggest difference from SQL. In SQL, you'd write `SELECT * FROM rentals JOIN books ON ...`. In MongoDB, you query the rental, then separately query the book and reader. This is called the **application-level join** pattern.

---

## 6. Authentication Flow with MongoDB

```mermaid
sequenceDiagram
    participant B as Browser
    participant V as views.py
    participant M as MongoDB users_col
    participant S as Django Session
    
    B->>V: POST /login (username, password)
    V->>M: find_one({'username': 'admin'})
    M-->>V: User document (with hashed password)
    V->>V: check_password(input, stored_hash)
    
    alt Password matches
        V->>S: Store user_id, username, role in session
        V-->>B: Redirect to /home
    else Password wrong
        V-->>B: Show "Invalid credentials" error
    end
    
    Note over B,S: Subsequent requests check session
    B->>V: GET /books
    V->>S: Check if 'user_id' in session
    alt Session exists
        V->>M: Query books collection
        V-->>B: Render books page
    else No session
        V-->>B: Redirect to /login
    end
```

**Key security detail**: We use Django's `make_password()` and `check_password()` to hash passwords securely. The stored hash looks like:
```
pbkdf2_sha256$720000$salt$hash...
```
The raw password is **never** stored in MongoDB.

---

## 7. MongoDB Query Operators Cheat Sheet

Here are all the MongoDB operators used in BOOKELETED:

| Operator | Used in | Python Code | SQL Equivalent |
|----------|---------|-------------|----------------|
| `$in` | Filtering by multiple statuses | `{'status': {'$in': ['active', 'overdue']}}` | `WHERE status IN ('active', 'overdue')` |
| `$or` | Multi-field search | `{'$or': [{'title': ...}, {'author': ...}]}` | `WHERE title LIKE ... OR author LIKE ...` |
| `$regex` | Pattern matching | `{'title': {'$regex': 'invest', '$options': 'i'}}` | `WHERE title ILIKE '%invest%'` |
| `$set` | Partial update | `{'$set': {'status': 'returned'}}` | `SET status = 'returned'` |
| `.sort()` | Ordering results | `.sort('created_at', -1)` | `ORDER BY created_at DESC` |
| `.limit()` | Capping results | `.limit(4)` | `LIMIT 4` |
| `.count_documents()` | Counting matches | `.count_documents({'active': True})` | `SELECT COUNT(*) WHERE active = true` |

---

## 8. Where Your Data Lives on Disk

Your MongoDB stores data at:
```
C:\Program Files\MongoDB\Server\<version>\data\
```

You can inspect it using **MongoDB Compass** (GUI) or the **`mongosh`** shell:

```bash
# Open MongoDB shell
mongosh

# Switch to your database
use bookeleted

# See all collections
show collections

# See all books
db.books.find().pretty()

# Count users
db.users.countDocuments()

# Find a specific book
db.books.findOne({ isbn: "9780060555665" })
```

---

## 9. Key Takeaways

1. **`db.py`** is the single connection point - all views import collection handles from here
2. **No migrations needed** - MongoDB doesn't require `makemigrations` or `migrate` for your app data
3. **Documents are flexible** - you can add new fields to a book (like `rating`, `cover_image`) without altering a schema
4. **References are manual** - store `ObjectId` values and query related docs separately
5. **`$set` is essential** - always use it in `update_one()` to avoid replacing entire documents
6. **Indexes matter** - we've added indexes on frequently queried fields like `isbn`, `status`, `username` for performance
