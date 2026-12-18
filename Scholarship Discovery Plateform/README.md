# ScholarConnect — India's Scholarship Discovery Platform

ScholarConnect is a full-stack EdTech web application built with **HTML, CSS, JavaScript, Python Flask, and SQLite**. It helps Indian students—especially rural, first-generation, and financially weaker students—discover scholarships that strictly match their personal, financial, and academic profile.

> **Demonstration Notice:** All pre-loaded scholarships, deadlines, and external application links are **sample demonstration data** for educational purposes only.

---

## Features

- **Modern EdTech UI:** Responsive Blue, Purple & White interface with Font Awesome icons, Chart.js analytics, and mobile navigation.
- **Student Authentication:** Registration and login with secure password hashing (`werkzeug.security`).
- **3-Step Eligibility Form:** Guided multi-step form with client-side and server-side validation for State, Gender, Category, Family Income, Education Level, Course, College, Percentage/CGPA, and Disability status.
- **Deterministic Matching Engine (`matching.py`):** Evaluates income limits, categories, state domicile, education level, minimum percentage/CGPA, course keywords, gender, and disability criteria—showing only eligible scholarships with transparent match reasons.
- **Results & Filters:** Search by name/keyword and filter by `Government`, `Private`, `State`, `Merit-based`, and `Need-based`.
- **Student Dashboard:** Total matching scholarships, saved favorites, upcoming 30-day deadline reminders, recently viewed scholarships, profile summary, and Chart.js breakdown.
- **Admin Dashboard:** Add, edit, and delete scholarships, update deadlines inline, manage user accounts, and view platform statistics.
- **Extra Features:** Downloadable `.pdf` Required Document Checklists and **English / Gujarati (ગુજરાતી)** language switcher.

---

## Project Structure

```
Scholarship Discovery Plateform/
├── app.py                  # Flask routes, auth, APIs, student & admin dashboards
├── database.py             # SQLite schema & demonstration data seeder
├── matching.py             # Deterministic scholarship eligibility matching engine
├── tests.py                # Automated route & database verification script
├── requirements.txt        # Python dependencies
├── scholarconnect.db       # Auto-created SQLite database on first run
├── static/
│   ├── css/style.css       # Responsive Blue/Purple/White EdTech styles
│   └── js/
│       ├── main.js         # Navbar, toast notifications, AJAX save toggle
│       ├── i18n.js         # English & Gujarati language switcher
│       └── eligibility.js  # Multi-step form navigation & validation
└── templates/
    ├── base.html
    ├── index.html
    ├── about.html
    ├── register.html
    ├── login.html
    ├── eligibility.html
    ├── results.html
    ├── scholarship_detail.html
    ├── dashboard.html
    └── admin.html
```

---

## Installation & Running Locally

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Run the Flask application:**
   ```bash
   python app.py
   ```

3. **Open in your browser:**
   Visit `http://127.0.0.1:5000`

4. **Run automated tests (optional):**
   ```bash
   python tests.py
   ```

---

## Demo Accounts

- **Student Account:** `student@scholarconnect.demo` / `Student@123`
- **Admin Account:** `admin@scholarconnect.demo` / `Admin@123`

---

## Deploying to Render

1. **Push your code to GitHub** (`.gitignore` automatically excludes `__pycache__/`, `venv/`, `.env`, and local `.db` files).
2. **Create a new Web Service** on [Render](https://render.com) connected to your GitHub repository:
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT`
   - **Health Check Path:** `/health`
3. **Add Environment Variables** in Render Dashboard → **Environment**:
   - `SECRET_KEY`: A strong random secret string (e.g. generated with `python -c "import secrets; print(secrets.token_hex(32))"`).
   - `FLASK_DEBUG`: `false`
4. **Important Note on SQLite Persistence on Render:**
   - On Render's **Free** plan, the local filesystem is ephemeral—any new user registrations or admin edits saved to `scholarconnect.db` will reset when the service restarts or redeploys (only the seeded demo records will persist).
   - To preserve user data in production on Render, either attach a **Render Persistent Disk** (e.g. mounted at `/var/data`) and set `DATABASE_PATH=/var/data/scholarconnect.db`, or migrate the database layer in `database.py` to **Render PostgreSQL**.
