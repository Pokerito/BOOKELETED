# BOOKELETED 📚✨

**BOOKELETED** is a premium Library Information & Management System designed with a gorgeous dark-mode, glassmorphic UI/UX and backed by a modern, schema-less NoSQL MongoDB architecture.

---

## 🌟 Key Features

*   **Premium Glassmorphic Design:** A modern, dark-themed user interface featuring glass panels, smooth micro-animations, vibrant gradients, and responsive layouts built with modern typography (Outfit/Inter).
*   **MongoDB NoSQL Database:** Full data migration from relational SQL to MongoDB using the official `PyMongo` client (with a seamless fallback to `mongomock` in-memory testing driver).
*   **Role-Based Access Control:** Separate login and dashboard capabilities for **Administrators** and **Readers**.
*   **Interactive Book Catalog:** Add, view, edit, search, and delete books, with optional PDF uploads for digital reading.
*   **Dynamic Rental Engine:** Automated borrowing and returning system with real-time overdue checks and dynamic fine calculations ($1.00/day).
*   **Live Dashboard Metrics:** Visual statistics tracking total catalog size, active readers, active rentals, overdue status alerts, and total accumulated fines.
*   **JSON Stats API Endpoint:** An authentication-secured API endpoint `/api/stats/` delivering platform data in real-time.

---

## 🛠️ Technology Stack

*   **Frontend:** HTML5, CSS3 (Vanilla Glassmorphism), Bootstrap 5, Bootstrap Icons, Google Fonts (Outfit & Inter).
*   **Backend:** Python, Django Framework.
*   **Database:** MongoDB, PyMongo (with `mongomock` fallback).

---

## ⚙️ Project Setup & Installation

### Prerequisites
*   Python 3.10+
*   MongoDB Server installed locally on `mongodb://localhost:27017` (Optional: MongoDB Compass for visual GUI exploration).

### 1. Clone & Navigate
```bash
git clone https://github.com/Pokerito/BOOKELETED.git
cd BOOKELETED
```

### 2. Activate Virtual Environment
```bash
# On Windows
.venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install django pymongo mongomock bcrypt django-bootstrap-icons
```

### 4. Run Initial Seeding (Optional)
This will populate your local MongoDB with default books, readers, and admin/reader accounts.
```bash
cd lims_portal
python seed.py
```

### 5. Start the Server
```bash
python manage.py runserver
```
Visit the local site at: **[http://127.0.0.1:8000/](http://127.0.0.1:8000/)**

---

## 🔑 Default Accounts (Seeded)

| Username | Password | Role |
| :--- | :--- | :--- |
| `admin` | `admin123` | Administrator |
| `reader` | `reader123` | Library Reader |

---

## 📁 Project Structure

```
├── lims_portal/
│   ├── lims_app/          # Core Django Application
│   │   ├── db.py          # MongoDB PyMongo Connection Driver & Helpers
│   │   ├── views.py       # Main views (Authentication, Catalog, Rentals, API)
│   │   ├── urls.py        # Routing Paths
│   │   └── templates/     # HTML Templates (Glassmorphic Layouts)
│   ├── lims_portal/       # Django Settings & Configurations
│   ├── seed.py            # MongoDB Initial Database Populator
│   └── manage.py          # Django execution entry point
├── mongodb_backend_guide.md  # Detailed Backend Tutorial & Guide
└── README.md
```

---

## 🎨 Design Theme Customization
The visual identity relies on dynamic CSS variables defined in [index.html](file:///c:/Users/HP/OneDrive/Desktop/BOOKELETED/lims_portal/lims_app/templates/index.html):
```css
:root {
  --bg-color: #0b0f19;
  --panel-bg: rgba(17, 24, 39, 0.45);
  --border-color: rgba(255, 255, 255, 0.08);
  --accent-color: #6366f1;
  --accent-gradient: linear-gradient(135deg, #6366f1 0%, #a855f7 100%);
}
```
