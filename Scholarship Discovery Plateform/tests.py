import app as sc_app
from database import get_db_connection


def run_all_tests():
    client = sc_app.app.test_client()

    # 1. Public pages & health check
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json() == {"status": "ok"}

    for path in ["/", "/about", "/login", "/register", "/eligibility", "/results"]:
        res = client.get(path)
        assert res.status_code == 200, f"GET {path} failed with {res.status_code}"

    # 2. Student registration
    res = client.post(
        "/register",
        data={
            "name": "Kavya Mehta",
            "email": "kavya.test@example.com",
            "mobile": "9876543219",
            "password": "Password123",
            "confirm_password": "Password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Scholarship Eligibility Finder" in res.data

    # 3. Eligibility form + deterministic matching
    res = client.post(
        "/eligibility",
        data={
            "full_name": "Kavya Mehta",
            "state": "Gujarat",
            "gender": "Female",
            "category": "OBC",
            "annual_income": "200000",
            "education_level": "Undergraduate",
            "course_name": "B.Tech Computer Engineering",
            "college_name": "LD College of Engineering",
            "score_type": "Percentage",
            "score_value": "86",
            "disability_status": "None",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Pragati Scholarship" in res.data
    assert b"Digital Gujarat" in res.data

    # 4. Filters, search, and empty state
    assert client.get("/results?type=Government").status_code == 200
    res_empty = client.get("/results?q=NonExistentScholarshipXYZ")
    assert res_empty.status_code == 200
    assert b"No Matching Scholarships Found" in res_empty.data

    # 5. Detail page, Apply Now route, checklist download, and save API
    conn = get_db_connection()
    all_sch = conn.execute("SELECT id, apply_url FROM scholarships").fetchall()
    conn.close()
    assert len(all_sch) >= 12
    for row in all_sch:
        sch_id = row["id"]
        assert client.get(f"/scholarship/{sch_id}").status_code == 200
        apply_res = client.get(f"/scholarship/{sch_id}/apply")
        if sc_app.is_valid_official_url(row["apply_url"]):
            assert apply_res.status_code == 302
        else:
            assert apply_res.status_code == 200
            assert b"Official Application Link Not Available" in apply_res.data

    res_results_all = client.get("/results?mode=all")
    assert res_results_all.status_code == 200
    assert b'target="_blank" rel="noopener noreferrer"' in res_results_all.data
    assert b"/scholarship/5/apply" in res_results_all.data

    res_chk = client.get("/scholarship/1/checklist")
    assert res_chk.status_code == 200
    assert res_chk.mimetype == "application/pdf"
    assert ".pdf" in res_chk.headers.get("Content-Disposition", "")
    assert res_chk.data.startswith(b"%PDF-1.4")
    assert b"REQUIRED DOCUMENTS:" in res_chk.data

    res_save = client.post("/api/save/1")
    assert res_save.status_code == 200
    assert res_save.get_json()["saved"] is True

    # 6. Student dashboard
    res_dash = client.get("/dashboard")
    assert res_dash.status_code == 200
    assert b"Kavya Mehta" in res_dash.data

    # 7. Admin login & CRUD
    client.get("/logout")
    res_admin = client.post(
        "/login",
        data={"email": "admin@scholarconnect.demo", "password": "Admin@123"},
        follow_redirects=True,
    )
    assert res_admin.status_code == 200
    assert b"Admin Dashboard" in res_admin.data

    client.post(
        "/admin/scholarship/add",
        data={
            "name": "[DEMO] Test Temp Scholarship",
            "provider": "Test Trust",
            "category_type": "Private",
            "amount": "10000",
            "amount_numeric": "10000",
            "max_income": "500000",
            "deadline": "2026-12-31",
        },
        follow_redirects=True,
    )

    conn = get_db_connection()
    temp_sch = conn.execute(
        "SELECT id FROM scholarships WHERE name = ?", ("[DEMO] Test Temp Scholarship",)
    ).fetchone()
    assert temp_sch is not None
    temp_id = temp_sch["id"]
    conn.close()

    client.post(f"/admin/scholarship/{temp_id}/delete", follow_redirects=True)

    # Cleanup test user
    conn = get_db_connection()
    conn.execute("DELETE FROM users WHERE email = ?", ("kavya.test@example.com",))
    conn.commit()
    conn.close()

    print("ALL_TESTS_PASSED")


if __name__ == "__main__":
    run_all_tests()
