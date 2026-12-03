"""Database initialization and helper functions for StudentConnect."""
import sqlite3
import os
from datetime import datetime
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.environ.get(
    "DATABASE_PATH",
    os.path.join(BASE_DIR, "database.db")
)


def get_db():
    """Return a database connection with row factory."""
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all tables and seed sample data."""
    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            college TEXT NOT NULL,
            department TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            is_banned INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (post_id) REFERENCES posts(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(post_id, user_id),
            FOREIGN KEY (post_id) REFERENCES posts(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS timetable (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            subject TEXT NOT NULL,
            day TEXT NOT NULL,
            start_time TEXT NOT NULL,
            end_time TEXT NOT NULL,
            room TEXT,
            faculty TEXT,
            color TEXT DEFAULT '#a8c8ff',
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS study_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            subject TEXT NOT NULL,
            description TEXT,
            meeting_time TEXT,
            whatsapp_link TEXT,
            creator_id INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (creator_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS group_members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id INTEGER NOT NULL,
            user_id INTEGER NOT NULL,
            member_name TEXT,
            member_phone TEXT,
            member_department TEXT,
            joined_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(group_id, user_id),
            FOREIGN KEY (group_id) REFERENCES study_groups(id),
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            file_path TEXT,
            link TEXT,
            resource_type TEXT DEFAULT 'notes',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS lost_found (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item_name TEXT NOT NULL,
            description TEXT,
            location TEXT,
            contact TEXT,
            status TEXT NOT NULL CHECK(status IN ('Lost', 'Found')),
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            event_date TEXT NOT NULL,
            venue TEXT,
            poster_path TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            admin_id INTEGER,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (admin_id) REFERENCES admins(id)
        );

        CREATE TABLE IF NOT EXISTS cgpa_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            semester TEXT,
            sgpa REAL NOT NULL,
            credits INTEGER NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        );

        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reporter_id INTEGER,
            post_id INTEGER,
            reason TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (reporter_id) REFERENCES users(id),
            FOREIGN KEY (post_id) REFERENCES posts(id)
        );
    """)

    # Seed default admin
    admin = cur.execute(
        "SELECT id FROM admins WHERE username = ? OR email = ?",
        ("admin", "admin@studentconnect.edu"),
    ).fetchone()
    if not admin:
        cur.execute(
            "INSERT INTO admins (username, email, password_hash) VALUES (?, ?, ?)",
            ("admin", "admin@studentconnect.edu", generate_password_hash("admin123")),
        )

    # Seed sample student
    user = cur.execute("SELECT id FROM users WHERE email = ?", ("demo@college.edu",)).fetchone()
    if not user:
        cur.execute(
            """INSERT INTO users (name, email, college, department, password_hash)
               VALUES (?, ?, ?, ?, ?)""",
            ("Demo Student", "demo@college.edu", "Tech University", "Computer Science",
             generate_password_hash("demo123")),
        )
        user_id = cur.lastrowid

        # Sample posts
        posts = [
            ("Exam tips for finals", "Start revising early and form study groups. Good luck everyone!"),
            ("Best cafeteria food?", "The pasta station on Tuesday is underrated. Change my mind."),
            ("Library hours extended", "Heard the library is open till midnight during exam week."),
        ]
        for title, content in posts:
            cur.execute(
                "INSERT INTO posts (user_id, title, content) VALUES (?, ?, ?)",
                (user_id, title, content),
            )

        # Sample timetable
        timetable_data = [
            ("Data Structures", "Monday", "09:00", "10:00", "Room 301", "Dr. Smith", "#b8d4ff"),
            ("Database Systems", "Monday", "11:00", "12:00", "Lab 2", "Prof. Lee", "#d4b8ff"),
            ("Web Development", "Wednesday", "14:00", "15:30", "Room 205", "Dr. Patel", "#ffb8e8"),
            ("Algorithms", "Friday", "10:00", "11:30", "Room 401", "Prof. Chen", "#b8ffe8"),
        ]
        for row in timetable_data:
            cur.execute(
                """INSERT INTO timetable (user_id, subject, day, start_time, end_time, room, faculty, color)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (user_id, *row),
            )

        # Sample study group
        cur.execute(
            """INSERT INTO study_groups (name, subject, description, meeting_time, creator_id)
               VALUES (?, ?, ?, ?, ?)""",
            ("DSA Warriors", "Data Structures", "Weekly problem solving sessions", "Saturday 4 PM", user_id),
        )
        gid = cur.lastrowid
        cur.execute("INSERT INTO group_members (group_id, user_id) VALUES (?, ?)", (gid, user_id))

        # Sample events
        events = [
            ("Tech Fest 2026", "Annual technology festival with hackathons and workshops.",
             "2026-06-15", "Main Auditorium", None),
            ("Cultural Night", "Music, dance, and food from around the world.",
             "2026-05-25", "Open Air Theatre", None),
        ]
        for name, desc, edate, venue, poster in events:
            cur.execute(
                "INSERT INTO events (name, description, event_date, venue, poster_path) VALUES (?, ?, ?, ?, ?)",
                (name, desc, edate, venue, poster),
            )

        # Sample announcement
        cur.execute(
            "INSERT INTO announcements (admin_id, title, content) VALUES (1, ?, ?)",
            ("Welcome to !",
             "Your one-stop platform for community, study groups, and campus life. Explore all features from your dashboard."),
        )

        # Sample lost & found
        cur.execute(
            """INSERT INTO lost_found (user_id, item_name, description, location, contact, status)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (user_id, "Blue Backpack", "Nike backpack with laptop sleeve", "Library 2nd floor", "demo@college.edu", "Lost"),
        )

    migrate_db(conn)
    conn.commit()
    conn.close()


def migrate_db(conn=None):
    """Add columns introduced after initial release (safe for existing databases)."""
    close_after = False
    if conn is None:
        conn = get_db()
        close_after = True
    cur = conn.cursor()
    group_cols = {row[1] for row in cur.execute("PRAGMA table_info(study_groups)").fetchall()}
    member_cols = {row[1] for row in cur.execute("PRAGMA table_info(group_members)").fetchall()}
    if "whatsapp_link" not in group_cols:
        cur.execute("ALTER TABLE study_groups ADD COLUMN whatsapp_link TEXT")
    if "member_name" not in member_cols:
        cur.execute("ALTER TABLE group_members ADD COLUMN member_name TEXT")
    if "member_phone" not in member_cols:
        cur.execute("ALTER TABLE group_members ADD COLUMN member_phone TEXT")
    if "member_department" not in member_cols:
        cur.execute("ALTER TABLE group_members ADD COLUMN member_department TEXT")
    if close_after:
        conn.commit()
        conn.close()


def dict_from_row(row):
    """Convert sqlite3.Row to dict."""
    if row is None:
        return None
    return dict(row)
