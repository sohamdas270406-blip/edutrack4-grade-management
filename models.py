def get_grade_and_point(total_marks):
    """Maps total marks (out of 100) to Letter Grade and 10-point Grade Point."""
    if total_marks >= 90:
        return "O", 10
    elif total_marks >= 80:
        return "E", 9
    elif total_marks >= 70:
        return "A", 8
    elif total_marks >= 60:
        return "B", 7
    elif total_marks >= 50:
        return "C", 6
    elif total_marks >= 40:
        return "D", 5
    else:
        return "F", 0


def compute_full_academic_profile(student_row, mark_rows):
    """Groups subjects by semester (1-8), computes each SGPA, and calculates cumulative CGPA."""
    semesters = {}
    total_backlogs = 0

    for m in mark_rows:
        sem = m["semester"]
        if sem not in semesters:
            semesters[sem] = {
                "semester": sem,
                "year": (sem + 1) // 2,
                "subjects": [],
                "total_obtained": 0,
                "total_max": 0,
                "credits": 0,
                "weighted_points": 0,
                "backlogs": 0,
            }

        sub_total = round(m["internal_marks"] + m["external_marks"], 1)
        grade, gp = get_grade_and_point(sub_total)

        # Pass rule: >= 40 overall and >= 28 in external exam
        if sub_total < 40 or m["external_marks"] < 28:
            grade, gp = "F", 0
            semesters[sem]["backlogs"] += 1
            total_backlogs += 1

        sem_data = semesters[sem]
        sem_data["total_obtained"] += sub_total
        sem_data["total_max"] += 100
        sem_data["credits"] += m["credits"]
        sem_data["weighted_points"] += m["credits"] * gp
        sem_data["subjects"].append({
            "mark_id": m["mark_id"],
            "subject_code": m["subject_code"],
            "subject_name": m["subject_name"],
            "internal": m["internal_marks"],
            "external": m["external_marks"],
            "total": sub_total,
            "credits": m["credits"],
            "grade": grade,
            "grade_point": gp,
        })

    overall_credits = 0
    overall_weighted_points = 0
    semester_list = []

    for sem_num in sorted(semesters.keys()):
        s = semesters[sem_num]
        s["sgpa"] = round(s["weighted_points"] / s["credits"], 2) if s["credits"] > 0 else 0.0
        s["percentage"] = round((s["total_obtained"] / s["total_max"]) * 100, 2) if s["total_max"] > 0 else 0.0
        s["status"] = "FAIL" if s["backlogs"] > 0 else "PASS"

        overall_credits += s["credits"]
        overall_weighted_points += s["weighted_points"]
        semester_list.append(s)

    cgpa = round(overall_weighted_points / overall_credits, 2) if overall_credits > 0 else 0.0
    latest_sem = max(semesters.keys()) if semesters else (student_row["current_year"] * 2 - 1)
    active_year = (latest_sem + 1) // 2

    return {
        "student_id": student_row["student_id"],
        "roll_no": student_row["roll_no"],
        "name": student_row["name"],
        "department": student_row["department"],
        "batch_year": student_row["batch_year"],
        "current_year": active_year,
        "semesters": semester_list,
        "total_credits": overall_credits,
        "cgpa": cgpa,
        "total_backlogs": total_backlogs,
        "overall_status": "ACTIVE BACKLOG" if total_backlogs > 0 else "ALL CLEAR",
    }