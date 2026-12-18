import os
import re
from datetime import datetime
from functools import wraps
from urllib.parse import urlparse

from flask import (
    Flask,
    Response,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

from database import get_db_connection, init_db
from matching import (
    compute_percentage_equivalent,
    days_until_deadline,
    evaluate_scholarship,
    match_scholarships,
)
from pdf_generator import generate_checklist_pdf

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
app.secret_key = os.environ.get("SECRET_KEY", "scholarconnect-dev-secret-key-2026")
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

INDIAN_STATES = [
    "Andhra Pradesh", "Arunachal Pradesh", "Assam", "Bihar", "Chhattisgarh",
    "Goa", "Gujarat", "Haryana", "Himachal Pradesh", "Jharkhand", "Karnataka",
    "Kerala", "Madhya Pradesh", "Maharashtra", "Manipur", "Meghalaya", "Mizoram",
    "Nagaland", "Odisha", "Punjab", "Rajasthan", "Sikkim", "Tamil Nadu",
    "Telangana", "Tripura", "Uttar Pradesh", "Uttarakhand", "West Bengal",
    "Andaman and Nicobar Islands", "Chandigarh",
    "Dadra and Nagar Haveli and Daman and Diu", "Delhi", "Jammu and Kashmir",
    "Ladakh", "Lakshadweep", "Puducherry",
]

CATEGORIES = ["General", "OBC", "SC", "ST", "EWS"]
EDUCATION_LEVELS = ["Class 10", "Class 12", "Diploma", "Undergraduate", "Postgraduate"]
SCHOLARSHIP_TYPES = ["Government", "Private", "State", "Merit-based", "Need-based"]


# Ensure database is initialized on startup
init_db()


@app.before_request
def load_logged_in_user():
    user_id = session.get("user_id")
    if user_id is None:
        g.user = None
        g.profile = session.get("guest_profile")
    else:
        conn = get_db_connection()
        g.user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        profile_row = conn.execute(
            "SELECT * FROM student_profiles WHERE user_id = ?", (user_id,)
        ).fetchone()
        g.profile = dict(profile_row) if profile_row else session.get("guest_profile")
        conn.close()


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(**kwargs)

    return wrapped_view


def admin_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            flash("Please log in as an administrator.", "warning")
            return redirect(url_for("login", next=request.path))
        if not g.user["is_admin"]:
            flash("Administrator privileges are required to access that page.", "danger")
            return redirect(url_for("dashboard"))
        return view(**kwargs)

    return wrapped_view


def get_saved_ids(conn, user_id):
    if not user_id:
        return set()
    rows = conn.execute(
        "SELECT scholarship_id FROM saved_scholarships WHERE user_id = ?", (user_id,)
    ).fetchall()
    return {row["scholarship_id"] for row in rows}


def is_valid_official_url(url):
    """Return True if url is a valid http(s) URL and not a placeholder domain."""
    if not url or not isinstance(url, str):
        return False
    cleaned = url.strip()
    if not cleaned:
        return False
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    host = parsed.netloc.lower().split(":")[0]
    blocked_hosts = {"example.org", "example.com", "example.net", "localhost", "127.0.0.1"}
    if host in blocked_hosts or host.endswith(".example.org") or host.endswith(".example.com"):
        return False
    return True


def enrich_scholarship(row, saved_ids):
    item = dict(row)
    item["days_left"] = days_until_deadline(item["deadline"])
    item["is_saved"] = item["id"] in saved_ids
    item["documents_list"] = [
        d.strip() for d in item["required_documents"].split(",") if d.strip()
    ]
    item["has_valid_apply_url"] = is_valid_official_url(item.get("apply_url"))
    return item


# ---------------------------------------------------------------------------
# Public Routes
# ---------------------------------------------------------------------------


@app.route("/")
def index():
    conn = get_db_connection()
    total_scholarships = conn.execute("SELECT COUNT(*) FROM scholarships").fetchone()[0]
    total_students = conn.execute("SELECT COUNT(*) FROM users WHERE is_admin = 0").fetchone()[0]
    featured_rows = conn.execute(
        "SELECT * FROM scholarships ORDER BY amount_numeric DESC LIMIT 3"
    ).fetchall()
    saved_ids = get_saved_ids(conn, g.user["id"] if g.user else None)
    featured = [enrich_scholarship(r, saved_ids) for r in featured_rows]
    conn.close()

    return render_template(
        "index.html",
        total_scholarships=total_scholarships,
        total_students=total_students,
        featured_scholarships=featured,
    )


@app.route("/about")
def about():
    return render_template("about.html")


# ---------------------------------------------------------------------------
# Authentication Routes
# ---------------------------------------------------------------------------


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        mobile = request.form.get("mobile", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        errors = []
        if len(name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            errors.append("Please enter a valid email address.")
        if not re.match(r"^[6-9]\d{9}$", mobile):
            errors.append("Please enter a valid 10-digit Indian mobile number.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")

        if not errors:
            conn = get_db_connection()
            existing = conn.execute(
                "SELECT id FROM users WHERE email = ?", (email,)
            ).fetchone()
            if existing:
                errors.append("An account with this email already exists.")
            else:
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                conn.execute(
                    """
                    INSERT INTO users (name, email, mobile, password_hash, is_admin, created_at)
                    VALUES (?, ?, ?, ?, 0, ?)
                    """,
                    (name, email, mobile, generate_password_hash(password), now_str),
                )
                conn.commit()
                new_user = conn.execute(
                    "SELECT * FROM users WHERE email = ?", (email,)
                ).fetchone()
                conn.close()

                session.clear()
                session["user_id"] = new_user["id"]
                flash("Registration successful! Complete your eligibility profile to discover scholarships.", "success")
                return redirect(url_for("eligibility"))
            conn.close()

        for err in errors:
            flash(err, "danger")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("admin_dashboard") if g.user["is_admin"] else url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            guest_profile = session.get("guest_profile")
            session.clear()
            session["user_id"] = user["id"]
            if guest_profile:
                session["guest_profile"] = guest_profile
            flash(f"Welcome back, {user['name']}!", "success")
            next_url = request.args.get("next")
            if next_url:
                return redirect(next_url)
            if user["is_admin"]:
                return redirect(url_for("admin_dashboard"))
            return redirect(url_for("dashboard"))

        flash("Invalid email or password. Please try again.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------------------------------------------------------------------
# Eligibility Form & Matching Results
# ---------------------------------------------------------------------------


@app.route("/eligibility", methods=["GET", "POST"])
def eligibility():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        state = request.form.get("state", "").strip()
        gender = request.form.get("gender", "").strip()
        category = request.form.get("category", "").strip()
        annual_income_raw = request.form.get("annual_income", "").strip()
        education_level = request.form.get("education_level", "").strip()
        course_name = request.form.get("course_name", "").strip()
        college_name = request.form.get("college_name", "").strip()
        score_type = request.form.get("score_type", "Percentage").strip()
        score_value_raw = request.form.get("score_value", "").strip()
        disability_status = request.form.get("disability_status", "None").strip() or "None"

        errors = []
        if len(full_name) < 2:
            errors.append("Full Name is required.")
        if state not in INDIAN_STATES:
            errors.append("Please select a valid State/UT.")
        if gender not in ("Male", "Female", "Other"):
            errors.append("Please select your Gender.")
        if category not in CATEGORIES:
            errors.append("Please select a valid Category.")
        if education_level not in EDUCATION_LEVELS:
            errors.append("Please select your Education Level.")
        if len(course_name) < 2:
            errors.append("Course Name is required.")
        if len(college_name) < 2:
            errors.append("School / College Name is required.")

        try:
            annual_income = int(float(annual_income_raw))
            if annual_income < 0:
                errors.append("Family Annual Income cannot be negative.")
        except ValueError:
            annual_income = 0
            errors.append("Please enter a valid numeric Family Annual Income.")

        try:
            score_value = float(score_value_raw)
            if score_type == "CGPA" and not (0 <= score_value <= 10):
                errors.append("CGPA must be between 0 and 10.")
            elif score_type == "Percentage" and not (0 <= score_value <= 100):
                errors.append("Percentage must be between 0 and 100.")
        except ValueError:
            score_value = 0.0
            errors.append("Please enter a valid numeric Percentage or CGPA.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template(
                "eligibility.html",
                states=INDIAN_STATES,
                categories=CATEGORIES,
                education_levels=EDUCATION_LEVELS,
                profile=request.form,
            )

        pct_equiv = compute_percentage_equivalent(score_type, score_value)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        profile_data = {
            "full_name": full_name,
            "state": state,
            "gender": gender,
            "category": category,
            "annual_income": annual_income,
            "education_level": education_level,
            "course_name": course_name,
            "college_name": college_name,
            "score_type": score_type,
            "score_value": score_value,
            "percentage_equivalent": pct_equiv,
            "disability_status": disability_status,
            "updated_at": now_str,
        }

        if g.user:
            conn = get_db_connection()
            existing = conn.execute(
                "SELECT id FROM student_profiles WHERE user_id = ?", (g.user["id"],)
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE student_profiles SET
                        full_name=?, state=?, gender=?, category=?, annual_income=?,
                        education_level=?, course_name=?, college_name=?, score_type=?,
                        score_value=?, percentage_equivalent=?, disability_status=?, updated_at=?
                    WHERE user_id=?
                    """,
                    (
                        full_name, state, gender, category, annual_income,
                        education_level, course_name, college_name, score_type,
                        score_value, pct_equiv, disability_status, now_str,
                        g.user["id"],
                    ),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO student_profiles (
                        user_id, full_name, state, gender, category, annual_income,
                        education_level, course_name, college_name, score_type,
                        score_value, percentage_equivalent, disability_status, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        g.user["id"], full_name, state, gender, category, annual_income,
                        education_level, course_name, college_name, score_type,
                        score_value, pct_equiv, disability_status, now_str,
                    ),
                )
            conn.commit()
            conn.close()
        else:
            session["guest_profile"] = profile_data

        flash("Eligibility profile saved! Here are your matched scholarships.", "success")
        return redirect(url_for("results"))

    return render_template(
        "eligibility.html",
        states=INDIAN_STATES,
        categories=CATEGORIES,
        education_levels=EDUCATION_LEVELS,
        profile=g.profile or {},
    )


@app.route("/results")
@app.route("/scholarships")
def results():
    query = request.args.get("q", "").strip()
    filter_type = request.args.get("type", "All").strip()
    mode = request.args.get("mode", "matched" if g.profile else "all").strip()

    conn = get_db_connection()
    all_rows = conn.execute("SELECT * FROM scholarships ORDER BY deadline ASC").fetchall()
    saved_ids = get_saved_ids(conn, g.user["id"] if g.user else None)
    conn.close()

    if mode == "matched" and g.profile:
        items = match_scholarships(g.profile, all_rows)
        for item in items:
            item["is_saved"] = item["id"] in saved_ids
            item["documents_list"] = [
                d.strip() for d in item["required_documents"].split(",") if d.strip()
            ]
            item["has_valid_apply_url"] = is_valid_official_url(item.get("apply_url"))
    else:
        items = [enrich_scholarship(r, saved_ids) for r in all_rows]
        if g.profile:
            for item in items:
                ok, reasons = evaluate_scholarship(g.profile, item)
                item["is_eligible"] = ok
                item["match_reasons"] = reasons

    # Apply type filter
    if filter_type and filter_type != "All":
        items = [s for s in items if s["category_type"].lower() == filter_type.lower()]

    # Apply search query
    if query:
        q_lower = query.lower()
        items = [
            s
            for s in items
            if q_lower in s["name"].lower()
            or q_lower in s["provider"].lower()
            or q_lower in s["description"].lower()
            or q_lower in s["course_keywords"].lower()
        ]

    return render_template(
        "results.html",
        scholarships=items,
        query=query,
        filter_type=filter_type,
        mode=mode,
        scholarship_types=SCHOLARSHIP_TYPES,
        has_profile=bool(g.profile),
    )


@app.route("/scholarship/<int:sch_id>")
def scholarship_detail(sch_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM scholarships WHERE id = ?", (sch_id,)).fetchone()
    if not row:
        conn.close()
        flash("Scholarship not found.", "danger")
        return redirect(url_for("results"))

    # Record recently viewed for logged-in user
    if g.user:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO recently_viewed (user_id, scholarship_id, viewed_at)
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, scholarship_id) DO UPDATE SET viewed_at = excluded.viewed_at
            """,
            (g.user["id"], sch_id, now_str),
        )
        conn.commit()

    saved_ids = get_saved_ids(conn, g.user["id"] if g.user else None)
    conn.close()

    sch = enrich_scholarship(row, saved_ids)
    match_reasons = []
    is_eligible = None
    if g.profile:
        is_eligible, match_reasons = evaluate_scholarship(g.profile, sch)

    return render_template(
        "scholarship_detail.html",
        scholarship=sch,
        is_eligible=is_eligible,
        match_reasons=match_reasons,
    )


@app.route("/scholarship/<int:sch_id>/apply")
def scholarship_apply(sch_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM scholarships WHERE id = ?", (sch_id,)).fetchone()
    saved_ids = get_saved_ids(conn, g.user["id"] if g.user else None)
    conn.close()

    if not row:
        flash("Scholarship not found.", "danger")
        return redirect(url_for("results"))

    sch = enrich_scholarship(row, saved_ids)
    if sch["has_valid_apply_url"]:
        return redirect(sch["apply_url"])

    return render_template("scholarship_apply.html", scholarship=sch)


@app.route("/scholarship/<int:sch_id>/checklist")
def download_checklist(sch_id):
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM scholarships WHERE id = ?", (sch_id,)).fetchone()
    conn.close()
    if not row:
        flash("Scholarship not found.", "danger")
        return redirect(url_for("results"))

    pdf_bytes = generate_checklist_pdf(row)
    safe_name = re.sub(r"[^a-zA-Z0-9_-]+", "_", row["name"]).strip("_")[:45]
    return Response(
        pdf_bytes,
        mimetype="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename={safe_name}_checklist.pdf"
        },
    )


@app.route("/api/save/<int:sch_id>", methods=["POST"])
def toggle_save_scholarship(sch_id):
    if g.user is None:
        return jsonify({"ok": False, "error": "Please log in to save scholarships."}), 401

    conn = get_db_connection()
    sch = conn.execute("SELECT id FROM scholarships WHERE id = ?", (sch_id,)).fetchone()
    if not sch:
        conn.close()
        return jsonify({"ok": False, "error": "Scholarship not found."}), 404

    existing = conn.execute(
        "SELECT id FROM saved_scholarships WHERE user_id = ? AND scholarship_id = ?",
        (g.user["id"], sch_id),
    ).fetchone()

    if existing:
        conn.execute("DELETE FROM saved_scholarships WHERE id = ?", (existing["id"],))
        saved = False
    else:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            "INSERT INTO saved_scholarships (user_id, scholarship_id, created_at) VALUES (?, ?, ?)",
            (g.user["id"], sch_id, now_str),
        )
        saved = True

    conn.commit()
    conn.close()
    return jsonify({"ok": True, "saved": saved})


# ---------------------------------------------------------------------------
# Student Dashboard
# ---------------------------------------------------------------------------


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db_connection()
    all_rows = conn.execute("SELECT * FROM scholarships ORDER BY deadline ASC").fetchall()
    saved_ids = get_saved_ids(conn, g.user["id"])

    saved_rows = conn.execute(
        """
        SELECT s.* FROM scholarships s
        JOIN saved_scholarships ss ON s.id = ss.scholarship_id
        WHERE ss.user_id = ?
        ORDER BY s.deadline ASC
        """,
        (g.user["id"],),
    ).fetchall()

    recent_rows = conn.execute(
        """
        SELECT s.*, rv.viewed_at FROM scholarships s
        JOIN recently_viewed rv ON s.id = rv.scholarship_id
        WHERE rv.user_id = ?
        ORDER BY rv.viewed_at DESC
        LIMIT 4
        """,
        (g.user["id"],),
    ).fetchall()
    conn.close()

    matched = match_scholarships(g.profile, all_rows) if g.profile else []
    for item in matched:
        item["is_saved"] = item["id"] in saved_ids

    saved_scholarships = [enrich_scholarship(r, saved_ids) for r in saved_rows]
    recently_viewed = [enrich_scholarship(r, saved_ids) for r in recent_rows]

    # Upcoming deadlines within 30 days (from matched or all)
    source_for_deadlines = matched if matched else [enrich_scholarship(r, saved_ids) for r in all_rows]
    upcoming_deadlines = [
        s for s in source_for_deadlines if s["days_left"] is not None and 0 <= s["days_left"] <= 30
    ][:5]

    # Chart.js breakdown by category_type
    type_counts = {t: 0 for t in SCHOLARSHIP_TYPES}
    for s in (matched if matched else all_rows):
        ctype = s["category_type"]
        if ctype in type_counts:
            type_counts[ctype] += 1

    return render_template(
        "dashboard.html",
        matched_scholarships=matched,
        saved_scholarships=saved_scholarships,
        recently_viewed=recently_viewed,
        upcoming_deadlines=upcoming_deadlines,
        chart_labels=list(type_counts.keys()),
        chart_values=list(type_counts.values()),
    )


# ---------------------------------------------------------------------------
# Admin Dashboard
# ---------------------------------------------------------------------------


@app.route("/admin")
@admin_required
def admin_dashboard():
    conn = get_db_connection()
    scholarships = [
        enrich_scholarship(r, set())
        for r in conn.execute("SELECT * FROM scholarships ORDER BY id DESC").fetchall()
    ]
    users = conn.execute(
        """
        SELECT u.*, sp.state, sp.category, sp.education_level
        FROM users u
        LEFT JOIN student_profiles sp ON u.id = sp.user_id
        ORDER BY u.id DESC
        """
    ).fetchall()
    total_saved = conn.execute("SELECT COUNT(*) FROM saved_scholarships").fetchone()[0]
    conn.close()

    type_counts = {t: 0 for t in SCHOLARSHIP_TYPES}
    for s in scholarships:
        if s["category_type"] in type_counts:
            type_counts[s["category_type"]] += 1

    return render_template(
        "admin.html",
        scholarships=scholarships,
        users=users,
        total_saved=total_saved,
        scholarship_types=SCHOLARSHIP_TYPES,
        chart_labels=list(type_counts.keys()),
        chart_values=list(type_counts.values()),
    )


@app.route("/admin/scholarship/add", methods=["POST"])
@admin_required
def admin_add_scholarship():
    name = request.form.get("name", "").strip()
    provider = request.form.get("provider", "").strip()
    category_type = request.form.get("category_type", "Government").strip()
    amount = request.form.get("amount", "").strip()
    amount_numeric = int(request.form.get("amount_numeric", 0) or 0)
    max_income = int(request.form.get("max_income", 500000) or 500000)
    eligible_categories = request.form.get("eligible_categories", "General,OBC,SC,ST,EWS").strip()
    eligible_states = request.form.get("eligible_states", "All India").strip()
    education_levels = request.form.get("education_levels", "Undergraduate").strip()
    min_percentage = float(request.form.get("min_percentage", 0) or 0)
    course_keywords = request.form.get("course_keywords", "All").strip()
    eligible_gender = request.form.get("eligible_gender", "All").strip()
    disability_only = 1 if request.form.get("disability_only") == "1" else 0
    deadline = request.form.get("deadline", "").strip()
    required_documents = request.form.get("required_documents", "").strip()
    description = request.form.get("description", "").strip()
    apply_url = request.form.get("apply_url", "").strip()

    if not name or not provider or not deadline:
        flash("Name, Provider, and Deadline are required.", "danger")
        return redirect(url_for("admin_dashboard"))

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO scholarships (
            name, provider, category_type, amount, amount_numeric, max_income,
            eligible_categories, eligible_states, education_levels, min_percentage,
            course_keywords, eligible_gender, disability_only, deadline,
            required_documents, description, apply_url, is_demo, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        """,
        (
            name, provider, category_type, amount, amount_numeric, max_income,
            eligible_categories, eligible_states, education_levels, min_percentage,
            course_keywords, eligible_gender, disability_only, deadline,
            required_documents, description, apply_url, now_str,
        ),
    )
    conn.commit()
    conn.close()
    flash(f"Scholarship '{name}' added successfully.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/scholarship/<int:sch_id>/edit", methods=["POST"])
@admin_required
def admin_edit_scholarship(sch_id):
    name = request.form.get("name", "").strip()
    provider = request.form.get("provider", "").strip()
    category_type = request.form.get("category_type", "Government").strip()
    amount = request.form.get("amount", "").strip()
    amount_numeric = int(request.form.get("amount_numeric", 0) or 0)
    max_income = int(request.form.get("max_income", 500000) or 500000)
    eligible_categories = request.form.get("eligible_categories", "General,OBC,SC,ST,EWS").strip()
    eligible_states = request.form.get("eligible_states", "All India").strip()
    education_levels = request.form.get("education_levels", "Undergraduate").strip()
    min_percentage = float(request.form.get("min_percentage", 0) or 0)
    course_keywords = request.form.get("course_keywords", "All").strip()
    eligible_gender = request.form.get("eligible_gender", "All").strip()
    disability_only = 1 if request.form.get("disability_only") == "1" else 0
    deadline = request.form.get("deadline", "").strip()
    required_documents = request.form.get("required_documents", "").strip()
    description = request.form.get("description", "").strip()
    apply_url = request.form.get("apply_url", "").strip()

    conn = get_db_connection()
    conn.execute(
        """
        UPDATE scholarships SET
            name=?, provider=?, category_type=?, amount=?, amount_numeric=?, max_income=?,
            eligible_categories=?, eligible_states=?, education_levels=?, min_percentage=?,
            course_keywords=?, eligible_gender=?, disability_only=?, deadline=?,
            required_documents=?, description=?, apply_url=?
        WHERE id=?
        """,
        (
            name, provider, category_type, amount, amount_numeric, max_income,
            eligible_categories, eligible_states, education_levels, min_percentage,
            course_keywords, eligible_gender, disability_only, deadline,
            required_documents, description, apply_url, sch_id,
        ),
    )
    conn.commit()
    conn.close()
    flash(f"Scholarship '{name}' updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/scholarship/<int:sch_id>/deadline", methods=["POST"])
@admin_required
def admin_update_deadline(sch_id):
    new_deadline = request.form.get("deadline", "").strip()
    if new_deadline:
        conn = get_db_connection()
        conn.execute(
            "UPDATE scholarships SET deadline = ? WHERE id = ?", (new_deadline, sch_id)
        )
        conn.commit()
        conn.close()
        flash("Application deadline updated.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/scholarship/<int:sch_id>/delete", methods=["POST"])
@admin_required
def admin_delete_scholarship(sch_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM scholarships WHERE id = ?", (sch_id,))
    conn.commit()
    conn.close()
    flash("Scholarship deleted.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/user/<int:user_id>/toggle-admin", methods=["POST"])
@admin_required
def admin_toggle_user(user_id):
    if user_id == g.user["id"]:
        flash("You cannot change your own admin status.", "warning")
        return redirect(url_for("admin_dashboard"))
    conn = get_db_connection()
    user = conn.execute("SELECT is_admin FROM users WHERE id = ?", (user_id,)).fetchone()
    if user:
        new_status = 0 if user["is_admin"] else 1
        conn.execute("UPDATE users SET is_admin = ? WHERE id = ?", (new_status, user_id))
        conn.commit()
        flash("User role updated.", "success")
    conn.close()
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/user/<int:user_id>/delete", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    if user_id == g.user["id"]:
        flash("You cannot delete your own logged-in account.", "warning")
        return redirect(url_for("admin_dashboard"))
    conn = get_db_connection()
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    flash("User account removed.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/health")
def health_check():
    return jsonify({"status": "ok"}), 200


@app.errorhandler(404)
def not_found_error(error):
    flash("The requested page was not found.", "warning")
    return redirect(url_for("index"))


@app.errorhandler(500)
def internal_error(error):
    flash("An unexpected error occurred. Please try again.", "danger")
    return redirect(url_for("index"))


if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    host = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
    app.run(debug=debug_mode, host=host, port=port)
