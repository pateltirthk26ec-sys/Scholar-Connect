from datetime import datetime


COURSE_SYNONYMS = {
    "engineering": ["b.tech", "btech", "b.e", "be ", "computer", "it", "mechanical", "civil", "electrical", "electronics", "technology", "cse", "ece"],
    "medical": ["mbbs", "bds", "bams", "bhms", "nursing", "pharmacy", "b.pharm", "d.pharm", "medical", "health"],
    "science": ["b.sc", "bsc", "m.sc", "msc", "science", "physics", "chemistry", "mathematics", "biology", "data", "ai"],
    "commerce": ["b.com", "bcom", "m.com", "mcom", "bba", "mba", "commerce", "accounting", "finance", "economics"],
    "arts": ["b.a", "ba ", "m.a", "ma ", "arts", "humanities", "history", "sociology", "english", "psychology"],
    "diploma": ["diploma", "polytechnic", "iti"],
}


def compute_percentage_equivalent(score_type, score_value):
    """Convert Percentage or CGPA (10-point scale) into a comparable percentage."""
    val = float(score_value)
    if score_type == "CGPA":
        return round(min(val * 9.5, 100.0), 2)
    return round(min(val, 100.0), 2)


def _split_csv(value):
    return [item.strip().lower() for item in (value or "").split(",") if item.strip()]


def _course_matches(student_course, course_keywords):
    keywords = _split_csv(course_keywords)
    if not keywords or "all" in keywords:
        return True

    course_lower = (student_course or "").strip().lower()
    if not course_lower:
        return False

    for kw in keywords:
        if kw in course_lower:
            return True
        # Check common Indian degree synonyms
        for group, synonyms in COURSE_SYNONYMS.items():
            if kw == group or kw in synonyms:
                if any(syn in course_lower for syn in synonyms):
                    return True
    return False


def days_until_deadline(deadline_str):
    """Return integer days remaining until YYYY-MM-DD deadline (can be negative if expired)."""
    try:
        dl = datetime.strptime(deadline_str, "%Y-%m-%d").date()
        return (dl - datetime.now().date()).days
    except (ValueError, TypeError):
        return None


def evaluate_scholarship(profile, scholarship):
    """
    Deterministically evaluate whether a student profile satisfies all
    eligibility requirements of a scholarship.
    Returns (is_eligible: bool, match_reasons: list[str]).
    """
    reasons = []

    # 1. Income check
    income = int(profile.get("annual_income", 0))
    max_income = int(scholarship["max_income"])
    if income > max_income:
        return False, []
    reasons.append(f"Family income (₹{income:,}) is within ₹{max_income:,} limit")

    # 2. Category check
    allowed_cats = _split_csv(scholarship["eligible_categories"])
    student_cat = (profile.get("category") or "").strip().lower()
    if "all" not in allowed_cats and student_cat not in allowed_cats:
        return False, []
    reasons.append(f"Category ({profile.get('category')}) is eligible")

    # 3. State check
    allowed_states = _split_csv(scholarship["eligible_states"])
    student_state = (profile.get("state") or "").strip().lower()
    if "all india" not in allowed_states and "all" not in allowed_states and student_state not in allowed_states:
        return False, []
    state_label = "All India" if "all india" in allowed_states else profile.get("state")
    reasons.append(f"State domicile ({state_label}) qualifies")

    # 4. Education level check
    allowed_levels = _split_csv(scholarship["education_levels"])
    student_level = (profile.get("education_level") or "").strip().lower()
    if "all" not in allowed_levels and student_level not in allowed_levels:
        return False, []
    reasons.append(f"Education level ({profile.get('education_level')}) matches")

    # 5. Minimum percentage check
    pct = float(profile.get("percentage_equivalent", 0))
    min_pct = float(scholarship["min_percentage"])
    if pct < min_pct:
        return False, []
    reasons.append(f"Academic score ({pct:.1f}%) meets {min_pct:.0f}% minimum")

    # 6. Course requirement check
    if not _course_matches(profile.get("course_name", ""), scholarship["course_keywords"]):
        return False, []
    if scholarship["course_keywords"].strip().lower() != "all":
        reasons.append(f"Course ({profile.get('course_name')}) matches eligible stream")

    # 7. Gender check
    allowed_gender = (scholarship["eligible_gender"] or "All").strip().lower()
    student_gender = (profile.get("gender") or "").strip().lower()
    if allowed_gender != "all" and student_gender != allowed_gender:
        return False, []

    # 8. Disability check
    if int(scholarship["disability_only"] or 0) == 1:
        disability = (profile.get("disability_status") or "None").strip().lower()
        if disability in ("", "none", "no"):
            return False, []
        reasons.append("Eligible under PwD / Disability support criteria")

    return True, reasons


def match_scholarships(profile, scholarships):
    """Filter and return only scholarships that strictly match the student profile."""
    matched = []
    for sch in scholarships:
        is_ok, reasons = evaluate_scholarship(profile, sch)
        if is_ok:
            item = dict(sch)
            item["match_reasons"] = reasons
            item["days_left"] = days_until_deadline(item["deadline"])
            matched.append(item)

    # Sort by soonest valid deadline first, then highest amount
    matched.sort(key=lambda s: (s["days_left"] if s["days_left"] is not None else 9999, -s["amount_numeric"]))
    return matched
