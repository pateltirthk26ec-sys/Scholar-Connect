import os
import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "scholarconnect.db"))


def get_db_connection():
    """Return a SQLite connection with Row factory enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create database tables if they do not exist and seed demonstration data."""
    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            mobile TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            is_admin INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS scholarships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            provider TEXT NOT NULL,
            category_type TEXT NOT NULL,
            amount TEXT NOT NULL,
            amount_numeric INTEGER NOT NULL DEFAULT 0,
            max_income INTEGER NOT NULL,
            eligible_categories TEXT NOT NULL,
            eligible_states TEXT NOT NULL,
            education_levels TEXT NOT NULL,
            min_percentage REAL NOT NULL DEFAULT 0,
            course_keywords TEXT NOT NULL,
            eligible_gender TEXT NOT NULL DEFAULT 'All',
            disability_only INTEGER NOT NULL DEFAULT 0,
            deadline TEXT NOT NULL,
            required_documents TEXT NOT NULL,
            description TEXT NOT NULL,
            apply_url TEXT NOT NULL,
            is_demo INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS student_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            state TEXT NOT NULL,
            gender TEXT NOT NULL,
            category TEXT NOT NULL,
            annual_income INTEGER NOT NULL,
            education_level TEXT NOT NULL,
            course_name TEXT NOT NULL,
            college_name TEXT NOT NULL,
            score_type TEXT NOT NULL DEFAULT 'Percentage',
            score_value REAL NOT NULL,
            percentage_equivalent REAL NOT NULL,
            disability_status TEXT NOT NULL DEFAULT 'None',
            updated_at TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS saved_scholarships (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            scholarship_id INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE (user_id, scholarship_id),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (scholarship_id) REFERENCES scholarships (id) ON DELETE CASCADE
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS recently_viewed (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            scholarship_id INTEGER NOT NULL,
            viewed_at TEXT NOT NULL,
            UNIQUE (user_id, scholarship_id),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
            FOREIGN KEY (scholarship_id) REFERENCES scholarships (id) ON DELETE CASCADE
        )
        """
    )

    conn.commit()
    seed_demo_data(conn)
    migrate_placeholder_urls(conn)
    conn.close()


def migrate_placeholder_urls(conn):
    """Replace any legacy example.org placeholder URLs in existing DBs with official portals or empty string."""
    url_updates = {
        "[DEMO] Central Sector Merit-cum-Means Scholarship": "https://scholarships.gov.in",
        "[DEMO] Digital Gujarat Post-Matric Scholarship (OBC/SC/ST)": "https://www.digitalgujarat.gov.in",
        "[DEMO] Mukhyamantri Yuva Swavalamban Yojana (MYSY)": "https://mysy.guj.nic.in",
        "[DEMO] Pragati Scholarship for Girls in Technical Education": "https://scholarships.gov.in",
        "[DEMO] MahaDBT Rajarshi Chhatrapati Shahu Maharaj Merit Award": "https://mahadbt.maharashtra.gov.in",
        "[DEMO] Saksham Scholarship for Differently Abled Students": "https://scholarships.gov.in",
        "[DEMO] Karnataka Vidyasiri Food & Accommodation Grant": "https://ssp.postmatric.karnataka.gov.in",
    }
    cursor = conn.cursor()
    rows = cursor.execute("SELECT id, name, apply_url FROM scholarships").fetchall()
    for row in rows:
        if "example.org" in (row["apply_url"] or "").lower():
            new_url = url_updates.get(row["name"], "")
            cursor.execute("UPDATE scholarships SET apply_url = ? WHERE id = ?", (new_url, row["id"]))
    conn.commit()


def seed_demo_data(conn):
    """Seed demonstration users and sample scholarships if tables are empty."""
    cursor = conn.cursor()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Seed demo admin and demo student if no users exist
    user_count = cursor.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    if user_count == 0:
        cursor.execute(
            """
            INSERT INTO users (name, email, mobile, password_hash, is_admin, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "Admin Coordinator",
                "admin@scholarconnect.demo",
                "9876543210",
                generate_password_hash("Admin@123"),
                1,
                now_str,
            ),
        )
        cursor.execute(
            """
            INSERT INTO users (name, email, mobile, password_hash, is_admin, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                "Aarav Patel",
                "student@scholarconnect.demo",
                "9876501234",
                generate_password_hash("Student@123"),
                0,
                now_str,
            ),
        )
        demo_student_id = cursor.lastrowid
        cursor.execute(
            """
            INSERT INTO student_profiles (
                user_id, full_name, state, gender, category, annual_income,
                education_level, course_name, college_name, score_type,
                score_value, percentage_equivalent, disability_status, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                demo_student_id,
                "Aarav Patel",
                "Gujarat",
                "Male",
                "OBC",
                220000,
                "Undergraduate",
                "B.Tech Computer Engineering",
                "Government Engineering College, Gandhinagar",
                "Percentage",
                82.5,
                82.5,
                "None",
                now_str,
            ),
        )

    # Seed sample demonstration scholarships if empty
    sch_count = cursor.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0]
    if sch_count == 0:
        today = datetime.now().date()
        sample_scholarships = [
            (
                "[DEMO] Central Sector Merit-cum-Means Scholarship",
                "Ministry of Education (Demo Portal)",
                "Government",
                "₹20,000 / year",
                20000,
                450000,
                "General,OBC,SC,ST,EWS",
                "All India",
                "Undergraduate,Postgraduate",
                80.0,
                "All",
                "All",
                0,
                (today + timedelta(days=22)).strftime("%Y-%m-%d"),
                "Aadhaar Card, Income Certificate, Previous Marksheet, Bonafide Certificate, Bank Passbook",
                "Demonstration record illustrating a central merit-cum-means scholarship for high-scoring college students from families with annual income up to ₹4.5 Lakh.",
                "https://scholarships.gov.in",
                1,
                now_str,
            ),
            (
                "[DEMO] Digital Gujarat Post-Matric Scholarship (OBC/SC/ST)",
                "Social Justice & Empowerment Dept, Gujarat (Demo)",
                "State",
                "₹15,000 – ₹35,000 / year",
                35000,
                250000,
                "OBC,SC,ST",
                "Gujarat",
                "Class 12,Diploma,Undergraduate,Postgraduate",
                50.0,
                "All",
                "All",
                0,
                (today + timedelta(days=14)).strftime("%Y-%m-%d"),
                "Domicile Certificate, Caste Certificate, Income Certificate, Fee Receipt, Aadhaar Card, Bank Passbook",
                "Demonstration state scholarship for Gujarat students belonging to OBC, SC, or ST categories pursuing post-matriculation studies.",
                "https://www.digitalgujarat.gov.in",
                1,
                now_str,
            ),
            (
                "[DEMO] Mukhyamantri Yuva Swavalamban Yojana (MYSY)",
                "Government of Gujarat (Demo)",
                "State",
                "Up to ₹50,000 / year",
                50000,
                600000,
                "General,OBC,SC,ST,EWS",
                "Gujarat",
                "Diploma,Undergraduate",
                80.0,
                "Engineering,Medical,Pharmacy,Diploma,Science",
                "All",
                0,
                (today + timedelta(days=35)).strftime("%Y-%m-%d"),
                "Class 10/12 Marksheet, Income Certificate, Admission Letter, Hostel/Fee Receipt, Aadhaar Card",
                "Demonstration state scheme supporting meritorious Gujarat students entering Diploma or Undergraduate professional courses.",
                "https://mysy.guj.nic.in",
                1,
                now_str,
            ),
            (
                "[DEMO] Pragati Scholarship for Girls in Technical Education",
                "AICTE Technical Board (Demo)",
                "Government",
                "₹50,000 / year",
                50000,
                800000,
                "General,OBC,SC,ST,EWS",
                "All India",
                "Diploma,Undergraduate",
                60.0,
                "Engineering,Technology,Diploma,Computer,IT,Mechanical,Civil,Electrical",
                "Female",
                0,
                (today + timedelta(days=18)).strftime("%Y-%m-%d"),
                "Aadhaar Card, Income Certificate, 10th & 12th Marksheets, College Admission Proof, Bank Account Details",
                "Demonstration scholarship aimed at empowering female students pursuing technical diploma or degree programs across India.",
                "https://scholarships.gov.in",
                1,
                now_str,
            ),
            (
                "[DEMO] VidyaDhan Rural First-Year College Grant",
                "Bharat Shiksha Foundation (Demo CSR)",
                "Private",
                "₹25,000 / year",
                25000,
                300000,
                "General,OBC,SC,ST,EWS",
                "All India",
                "Undergraduate",
                65.0,
                "All",
                "All",
                0,
                (today + timedelta(days=9)).strftime("%Y-%m-%d"),
                "Income Certificate, 12th Marksheet, College ID / Bonafide, Ration Card / Residence Proof, Passport Photo",
                "Demonstration private CSR grant designed for first-year undergraduate students from rural and economically weaker backgrounds.",
                "",
                1,
                now_str,
            ),
            (
                "[DEMO] National EWS Higher Education Support Scheme",
                "Department of Higher Education (Demo)",
                "Need-based",
                "₹30,000 / year",
                30000,
                800000,
                "EWS,General",
                "All India",
                "Undergraduate,Postgraduate",
                60.0,
                "All",
                "All",
                0,
                (today + timedelta(days=45)).strftime("%Y-%m-%d"),
                "EWS Certificate, Family Income Certificate, Previous Exam Marksheet, Aadhaar Card, Bank Passbook",
                "Demonstration need-based financial assistance for Economically Weaker Section (EWS) students enrolled in degree programs.",
                "",
                1,
                now_str,
            ),
            (
                "[DEMO] Pre-Matric Minority & Backward Class Stipend",
                "State Welfare Directorate (Demo)",
                "Need-based",
                "₹8,000 / year",
                8000,
                200000,
                "OBC,SC,ST,EWS",
                "All India",
                "Class 10,Class 12",
                50.0,
                "All",
                "All",
                0,
                (today + timedelta(days=28)).strftime("%Y-%m-%d"),
                "School Bonafide, Income Certificate, Caste/Category Certificate, Aadhaar Card, Parent Bank Passbook",
                "Demonstration pre-matric stipend helping Class 10 and Class 12 students cover books, uniforms, and examination fees.",
                "",
                1,
                now_str,
            ),
            (
                "[DEMO] MahaDBT Rajarshi Chhatrapati Shahu Maharaj Merit Award",
                "Government of Maharashtra (Demo)",
                "State",
                "50% – 100% Tuition Fee",
                40000,
                800000,
                "General,EWS,OBC",
                "Maharashtra",
                "Diploma,Undergraduate,Postgraduate",
                60.0,
                "All",
                "All",
                0,
                (today + timedelta(days=40)).strftime("%Y-%m-%d"),
                "Maharashtra Domicile, Income Certificate, CAP Allotment Letter, Previous Marksheet, Aadhaar Card",
                "Demonstration Maharashtra state scholarship reimbursing tuition and exam fees for eligible students in professional and degree courses.",
                "https://mahadbt.maharashtra.gov.in",
                1,
                now_str,
            ),
            (
                "[DEMO] Infosys-Style STEM Excellence Merit Fellowship",
                "TechFuture India Trust (Demo Private)",
                "Merit-based",
                "₹75,000 / year",
                75000,
                1000000,
                "General,OBC,SC,ST,EWS",
                "All India",
                "Undergraduate,Postgraduate",
                85.0,
                "Engineering,Computer,Science,Data,AI,Mathematics,IT",
                "All",
                0,
                (today + timedelta(days=12)).strftime("%Y-%m-%d"),
                "Academic Transcripts, Statement of Purpose, College Bonafide, Income Proof, Aadhaar Card",
                "Demonstration merit-based private fellowship rewarding top academic performers in STEM disciplines.",
                "",
                1,
                now_str,
            ),
            (
                "[DEMO] Saksham Scholarship for Differently Abled Students",
                "Department of Empowerment of PwD (Demo)",
                "Government",
                "₹50,000 / year",
                50000,
                800000,
                "General,OBC,SC,ST,EWS",
                "All India",
                "Class 12,Diploma,Undergraduate,Postgraduate",
                45.0,
                "All",
                "All",
                1,
                (today + timedelta(days=50)).strftime("%Y-%m-%d"),
                "UDID / Disability Certificate (40%+), Income Certificate, Marksheet, College Admission Proof, Bank Passbook",
                "Demonstration inclusive scholarship supporting students with disabilities across secondary, diploma, and college levels.",
                "https://scholarships.gov.in",
                1,
                now_str,
            ),
            (
                "[DEMO] Karnataka Vidyasiri Food & Accommodation Grant",
                "Backward Classes Welfare Dept, Karnataka (Demo)",
                "State",
                "₹15,000 / year",
                15000,
                250000,
                "OBC,SC,ST",
                "Karnataka",
                "Diploma,Undergraduate,Postgraduate",
                50.0,
                "All",
                "All",
                0,
                (today + timedelta(days=33)).strftime("%Y-%m-%d"),
                "Karnataka Domicile, Caste & Income Certificate, Hostel/Distance Proof, College Bonafide, Aadhaar",
                "Demonstration Karnataka state grant assisting rural students with hostel and meal expenses during college.",
                "https://ssp.postmatric.karnataka.gov.in",
                1,
                now_str,
            ),
            (
                "[DEMO] Tata-Style Community Arts & Commerce Scholars",
                "JanKalyan Education Trust (Demo Private)",
                "Merit-based",
                "₹18,000 / year",
                18000,
                500000,
                "General,OBC,SC,ST,EWS",
                "All India",
                "Undergraduate",
                70.0,
                "Arts,Commerce,BA,BCom,BBA,Economics,Humanities",
                "All",
                0,
                (today + timedelta(days=26)).strftime("%Y-%m-%d"),
                "12th Marksheet, College Fee Receipt, Income Declaration, Aadhaar Card, Bank Passbook",
                "Demonstration private merit scholarship encouraging talented students in Arts, Commerce, and Humanities.",
                "",
                1,
                now_str,
            ),
        ]

        cursor.executemany(
            """
            INSERT INTO scholarships (
                name, provider, category_type, amount, amount_numeric, max_income,
                eligible_categories, eligible_states, education_levels, min_percentage,
                course_keywords, eligible_gender, disability_only, deadline,
                required_documents, description, apply_url, is_demo, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            sample_scholarships,
        )

    conn.commit()
