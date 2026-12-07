import csv
import io
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, Response
from werkzeug.security import check_password_hash
from database import get_db_connection, init_db
from models import compute_full_academic_profile

app = Flask(__name__)
app.secret_key = "edutrack_4year_engineering_secret_key"


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access the Faculty Dashboard.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        with get_db_connection() as conn:
            user = conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["user_id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    search = request.args.get("search", "").strip()
    dept = request.args.get("dept", "").strip()
    year = request.args.get("year", "").strip()

    query = "SELECT * FROM students WHERE 1=1"
    params = []

    if search:
        query += " AND (name LIKE ? OR roll_no LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if dept:
        query += " AND department = ?"
        params.append(dept)
    if year:
        query += " AND current_year = ?"
        params.append(int(year))

    query += " ORDER BY current_year ASC, roll_no ASC"

    profiles = []
    with get_db_connection() as conn:
        students = conn.execute(query, params).fetchall()
        for s in students:
            marks = conn.execute(
                "SELECT * FROM marks WHERE student_id = ? ORDER BY semester ASC, subject_code ASC",
                (s["student_id"],),
            ).fetchall()
            profiles.append(compute_full_academic_profile(s, marks))

    total = len(profiles)
    avg_cgpa = round(sum(p["cgpa"] for p in profiles) / total, 2) if total else 0.0
    clear_rate = round((sum(1 for p in profiles if p["total_backlogs"] == 0) / total) * 100, 1) if total else 0.0

    # Year-wise count for dashboard chart
    year_counts = [
        sum(1 for p in profiles if p["current_year"] == 1),
        sum(1 for p in profiles if p["current_year"] == 2),
        sum(1 for p in profiles if p["current_year"] == 3),
        sum(1 for p in profiles if p["current_year"] == 4),
    ]

    return render_template(
        "dashboard.html",
        profiles=profiles,
        search=search,
        dept=dept,
        year=year,
        year_counts=year_counts,
        stats={"total": total, "avg_cgpa": avg_cgpa, "clear_rate": clear_rate},
    )


@app.route("/add", methods=["GET", "POST"])
@login_required
def add_marks():
    """Creates a new student OR appends/updates a semester's marks for an existing student."""
    if request.method == "POST":
        roll_no = request.form["roll_no"].strip().upper()
        name = request.form["name"].strip()
        department = request.form["department"].strip()
        batch_year = request.form["batch_year"].strip()
        semester = int(request.form["semester"])
        derived_year = (semester + 1) // 2

        codes = request.form.getlist("subject_code[]")
        names = request.form.getlist("subject_name[]")
        internals = request.form.getlist("internal[]")
        externals = request.form.getlist("external[]")
        credits = request.form.getlist("credits[]")

        try:
            with get_db_connection() as conn:
                existing = conn.execute("SELECT student_id FROM students WHERE roll_no = ?", (roll_no,)).fetchone()
                if existing:
                    student_id = existing["student_id"]
                    conn.execute(
                        "UPDATE students SET current_year = MAX(current_year, ?) WHERE student_id = ?",
                        (derived_year, student_id),
                    )
                else:
                    cursor = conn.execute(
                        "INSERT INTO students (roll_no, name, department, batch_year, current_year) VALUES (?, ?, ?, ?, ?)",
                        (roll_no, name, department, batch_year, derived_year),
                    )
                    student_id = cursor.lastrowid

                for i in range(len(codes)):
                    if codes[i].strip() and names[i].strip():
                        conn.execute(
                            """
                            INSERT OR REPLACE INTO marks
                            (student_id, semester, subject_code, subject_name, internal_marks, external_marks, credits)
                            VALUES (?, ?, ?, ?, ?, ?, ?)
                            """,
                            (
                                student_id,
                                semester,
                                codes[i].strip().upper(),
                                names[i].strip(),
                                float(internals[i]),
                                float(externals[i]),
                                int(credits[i]),
                            ),
                        )
            flash(f"Semester {semester} marks saved for {roll_no}.", "success")
            return redirect(url_for("dashboard"))
        except sqlite3.Error as e:
            flash(f"Database error: {e}", "danger")

    return render_template("add_student.html")


@app.route("/transcript/<roll_no>")
def transcript(roll_no):
    """Cumulative Multi-Year Transcript (Semesters 1 to 8) with SGPA & CGPA."""
    with get_db_connection() as conn:
        student = conn.execute("SELECT * FROM students WHERE roll_no = ?", (roll_no.upper(),)).fetchone()
        if not student:
            flash("Student roll number not found.", "danger")
            return redirect(url_for("login"))

        marks = conn.execute(
            "SELECT * FROM marks WHERE student_id = ? ORDER BY semester ASC, subject_code ASC",
            (student["student_id"],),
        ).fetchall()

    profile = compute_full_academic_profile(student, marks)
    sem_labels = [f"Sem {s['semester']}" for s in profile["semesters"]]
    sem_sgpas = [s["sgpa"] for s in profile["semesters"]]

    return render_template(
        "transcript.html",
        profile=profile,
        sem_labels=sem_labels,
        sem_sgpas=sem_sgpas,
    )


@app.route("/delete/<int:student_id>", methods=["POST"])
@login_required
def delete_student(student_id):
    with get_db_connection() as conn:
        conn.execute("DELETE FROM students WHERE student_id = ?", (student_id,))
    flash("Student and all semester records removed.", "info")
    return redirect(url_for("dashboard"))


@app.route("/export/csv")
@login_required
def export_csv():
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Roll No", "Name", "Department", "Batch", "Current Year", "Semesters Completed", "Total Credits", "Cumulative CGPA", "Status"])

    with get_db_connection() as conn:
        students = conn.execute("SELECT * FROM students ORDER BY current_year ASC, roll_no ASC").fetchall()
        for s in students:
            marks = conn.execute("SELECT * FROM marks WHERE student_id = ? ORDER BY semester ASC", (s["student_id"],)).fetchall()
            res = compute_full_academic_profile(s, marks)
            writer.writerow([
                res["roll_no"],
                res["name"],
                res["department"],
                res["batch_year"],
                f"Year {res['current_year']}",
                len(res["semesters"]),
                res["total_credits"],
                res["cgpa"],
                res["overall_status"],
            ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment;filename=all_years_academic_records.csv"},
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True)