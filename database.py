import sqlite3
from werkzeug.security import generate_password_hash

DB_NAME = "edutrack_4year.db"


def get_db_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    with get_db_connection() as conn:
        # Table 1: Users (Authentication & Roles)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'faculty'))
            )
        """)

        # Table 2: Students (Tracks Year 1 to Year 4)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                student_id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                department TEXT NOT NULL,
                batch_year TEXT NOT NULL,
                current_year INTEGER NOT NULL CHECK(current_year BETWEEN 1 AND 4)
            )
        """)

        # Table 3: Marks (Normalized 1-to-Many across Semesters 1 to 8)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS marks (
                mark_id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL,
                semester INTEGER NOT NULL CHECK(semester BETWEEN 1 AND 8),
                subject_code TEXT NOT NULL,
                subject_name TEXT NOT NULL,
                internal_marks REAL NOT NULL CHECK(internal_marks BETWEEN 0 AND 30),
                external_marks REAL NOT NULL CHECK(external_marks BETWEEN 0 AND 70),
                credits INTEGER NOT NULL CHECK(credits BETWEEN 1 AND 5),
                UNIQUE(student_id, semester, subject_code),
                FOREIGN KEY (student_id) REFERENCES students(student_id) ON DELETE CASCADE
            )
        """)

        # Seed Default Faculty Account
        if not conn.execute("SELECT 1 FROM users WHERE username = 'faculty'").fetchone():
            conn.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                ("faculty", generate_password_hash("admin123"), "faculty"),
            )

        # Seed Sample Multi-Year Students
        if not conn.execute("SELECT 1 FROM students").fetchone():
            # Student 1: 2nd Year CSE (Sem 1, 2, 3)
            c1 = conn.execute(
                """
                INSERT INTO students (roll_no, name, department, batch_year, current_year)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("24CSE101", "Aarav Chatterjee", "CSE", "2024-2028", 2),
            )
            s1 = c1.lastrowid

            # Student 2: 4th Year ECE (Sem 1, 2, 3, 4, 5, 6, 7)
            c2 = conn.execute(
                """
                INSERT INTO students (roll_no, name, department, batch_year, current_year)
                VALUES (?, ?, ?, ?, ?)
                """,
                ("22ECE045", "Ananya Sen", "ECE", "2022-2026", 4),
            )
            s2 = c2.lastrowid

            sample_marks = [
                # Aarav - Sem 1
                (s1, 1, "MA101", "Engineering Mathematics I", 25, 58, 4),
                (s1, 1, "PH101", "Engineering Physics", 24, 52, 4),
                (s1, 1, "CS101", "Programming for Problem Solving", 28, 63, 4),
                # Aarav - Sem 2
                (s1, 2, "MA201", "Engineering Mathematics II", 26, 60, 4),
                (s1, 2, "CH201", "Engineering Chemistry", 23, 55, 4),
                (s1, 2, "EE201", "Basic Electrical Engineering", 25, 57, 4),
                # Aarav - Sem 3
                (s1, 3, "CS301", "Data Structures & Algorithms", 27, 62, 4),
                (s1, 3, "CS302", "Database Management Systems", 28, 65, 4),
                (s1, 3, "MA301", "Discrete Mathematics", 24, 56, 4),
                # Ananya - Sem 1 to Sem 7 highlights
                (s2, 1, "MA101", "Engineering Mathematics I", 27, 61, 4),
                (s2, 2, "EC201", "Electronic Devices", 26, 59, 4),
                (s2, 3, "EC301", "Signals & Systems", 25, 56, 4),
                (s2, 4, "EC401", "Analog Communication", 28, 62, 4),
                (s2, 5, "EC501", "Digital Signal Processing", 27, 60, 4),
                (s2, 6, "EC601", "VLSI Design", 29, 64, 4),
                (s2, 7, "EC701", "Embedded Systems", 28, 63, 4),
            ]
            conn.executemany(
                """
                INSERT INTO marks (student_id, semester, subject_code, subject_name, internal_marks, external_marks, credits)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                sample_marks,
            )