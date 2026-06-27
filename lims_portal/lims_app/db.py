import pymongo
import mongomock
import logging
from bson.objectid import ObjectId

logger = logging.getLogger(__name__)

MONGO_URI = 'mongodb://localhost:27017/'
DB_NAME = 'bookeleted'

try:
    # Attempt connection to real MongoDB with a 1.5s timeout
    client = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=1500)
    # Ping the server to verify the connection is active
    client.admin.command('ping')
    db = client[DB_NAME]
    logger.info("Connected to local MongoDB successfully.")
    is_mock = False
except Exception as e:
    logger.warning(f"Could not connect to local MongoDB: {e}. Falling back to in-memory mongomock.")
    client = mongomock.MongoClient()
    db = client[DB_NAME]
    is_mock = True

# Collections
books_col = db['books']
readers_col = db['readers']
rentals_col = db['rentals']
users_col = db['users']

# Create indexes for faster lookups
books_col.create_index('isbn', unique=True)
books_col.create_index('status')
books_col.create_index([('title', 1), ('author', 1)])
readers_col.create_index('user_id')
rentals_col.create_index('book_id')
rentals_col.create_index('reader_id')
rentals_col.create_index('status')
users_col.create_index('username', unique=True)

def get_object_id(id_str):
    """Helper to convert string ID to ObjectId, returning None if invalid."""
    try:
        return ObjectId(id_str) if id_str else None
    except Exception:
        return None

def clean_doc(doc):
    """Helper to clean a mongo document, converting ObjectId to string for templates."""
    if doc and '_id' in doc:
        doc['id'] = str(doc['_id'])
    return doc

def clean_docs(docs):
    """Helper to clean a list of documents."""
    return [clean_doc(doc) for doc in docs]
