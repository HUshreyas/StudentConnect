"""
StudentConnect - Student community and productivity platform.
Main Flask application with all routes.
"""
import os
import re
from datetime import datetime
from functools import wraps

from flask import (
    Flask, render_template, request, redirect, url_for,
    session, flash, g, send_from_directory, abort
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from database import get_db, init_db, migrate_db, DATABASE_PATH
from auth_helpers import student_required, admin_required

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "studentconnect-dev-secret-change-in-production")
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024  # 16MB

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "gif", "doc", "docx"}
SUBJECT_COLORS = ["#b8d4ff", "#d4b8ff", "#ffb8e8", "#b8ffe8", "#ffe8b8", "#e8b8ff"]
DAYS_ORDER = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.before_request
def load_user():
    g.user = None
    g.admin = None
    if session.get("user_id"):
        conn = get_db()
        g.user = conn.execute(
            "SELECT * FROM users WHERE id = ? AND is_banned = 0", (session["user_id"],)
        ).fetchone()
        conn.close()
        if not g.user and "user_id" in session:
            session.clear()
    if session.get("admin_id"):
        conn = get_db()
        g.admin = conn.execute("SELECT * FROM admins WHERE id = ?", (session["admin_id"],)).fetchone()
        conn.close()


# ─── Public routes ───────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        college = request.form.get("college", "").strip()
        department = request.form.get("department", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        errors = []
        if not name or len(name) < 2:
            errors.append("Name must be at least 2 characters.")
        if not re.match(r"^[\w\.-]+@[\w\.-]+\.\w+$", email):
            errors.append("Enter a valid email address.")
        if not college:
            errors.append("College is required.")
        if not department:
            errors.append("Department is required.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters.")
        if password != confirm:
            errors.append("Passwords do not match.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_template("register.html")

        conn = get_db()
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash("Email already registered.", "danger")
            conn.close()
            return render_template("register.html")

        conn.execute(
            """INSERT INTO users (name, email, college, department, password_hash)
               VALUES (?, ?, ?, ?, ?)""",
            (name, email, college, department, generate_password_hash(password)),
        )
        conn.commit()
        conn.close()
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            if user["is_banned"]:
                flash("Your account has been banned. Contact admin.", "danger")
                return render_template("login.html")
            session.clear()
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = "student"
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_id"):
        return redirect(url_for("admin_dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        admin = conn.execute("SELECT * FROM admins WHERE email = ?", (email,)).fetchone()
        conn.close()
        if admin and check_password_hash(admin["password_hash"], password):
            session.clear()
            session["admin_id"] = admin["id"]
            session["admin_name"] = admin["username"]
            session["role"] = "admin"
            flash("Admin login successful.", "success")
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin credentials.", "danger")
    return render_template("admin_login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ─── Student dashboard ───────────────────────────────────────────────────────

@app.route("/dashboard")
@student_required
def dashboard():
    conn = get_db()
    uid = session["user_id"]
    stats = {
        "posts": conn.execute("SELECT COUNT(*) as c FROM posts WHERE user_id = ?", (uid,)).fetchone()["c"],
        "groups": conn.execute(
            "SELECT COUNT(*) as c FROM group_members WHERE user_id = ?", (uid,)
        ).fetchone()["c"],
        "resources": conn.execute(
            "SELECT COUNT(*) as c FROM resources WHERE user_id = ?", (uid,)
        ).fetchone()["c"],
        "classes": conn.execute(
            "SELECT COUNT(*) as c FROM timetable WHERE user_id = ?", (uid,)
        ).fetchone()["c"],
    }
    events = conn.execute(
        "SELECT * FROM events WHERE event_date >= date('now') ORDER BY event_date LIMIT 3"
    ).fetchall()
    timetable = conn.execute(
        "SELECT * FROM timetable WHERE user_id = ? ORDER BY day, start_time LIMIT 5", (uid,)
    ).fetchall()
    recent_posts = conn.execute("""
        SELECT p.*,
               (SELECT COUNT(*) FROM likes WHERE post_id = p.id) as like_count,
               (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comment_count
        FROM posts p ORDER BY p.created_at DESC LIMIT 5
    """).fetchall()
    announcements = conn.execute(
        "SELECT * FROM announcements ORDER BY created_at DESC LIMIT 3"
    ).fetchall()
    conn.close()
    return render_template(
        "dashboard.html", stats=stats, events=events,
        timetable=timetable, recent_posts=recent_posts, announcements=announcements
    )


# ─── Community feed ──────────────────────────────────────────────────────────

@app.route("/feed")
@student_required
def feed():
    search = request.args.get("q", "").strip()
    conn = get_db()
    if search:
        posts = conn.execute("""
            SELECT p.*,
                   (SELECT COUNT(*) FROM likes WHERE post_id = p.id) as like_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comment_count,
                   EXISTS(SELECT 1 FROM likes WHERE post_id = p.id AND user_id = ?) as user_liked
            FROM posts p
            WHERE p.title LIKE ? OR p.content LIKE ?
            ORDER BY p.created_at DESC
        """, (session["user_id"], f"%{search}%", f"%{search}%")).fetchall()
    else:
        posts = conn.execute("""
            SELECT p.*,
                   (SELECT COUNT(*) FROM likes WHERE post_id = p.id) as like_count,
                   (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comment_count,
                   EXISTS(SELECT 1 FROM likes WHERE post_id = p.id AND user_id = ?) as user_liked
            FROM posts p ORDER BY p.created_at DESC
        """, (session["user_id"],)).fetchall()

    trending = conn.execute("""
        SELECT p.*,
               (SELECT COUNT(*) FROM likes WHERE post_id = p.id) as like_count,
               (SELECT COUNT(*) FROM comments WHERE post_id = p.id) as comment_count
        FROM posts p
        ORDER BY like_count DESC, comment_count DESC LIMIT 5
    """).fetchall()
    conn.close()
    return render_template("feed.html", posts=posts, trending=trending, search=search)


@app.route("/feed/create", methods=["POST"])
@student_required
def create_post():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    if not title or not content:
        flash("Title and content are required.", "danger")
        return redirect(url_for("feed"))
    conn = get_db()
    conn.execute(
        "INSERT INTO posts (user_id, title, content) VALUES (?, ?, ?)",
        (session["user_id"], title, content),
    )
    conn.commit()
    conn.close()
    flash("Post created anonymously!", "success")
    return redirect(url_for("feed"))


@app.route("/feed/<int:post_id>")
@student_required
def post_detail(post_id):
    conn = get_db()
    post = conn.execute("""
        SELECT p.*,
               (SELECT COUNT(*) FROM likes WHERE post_id = p.id) as like_count,
               EXISTS(SELECT 1 FROM likes WHERE post_id = p.id AND user_id = ?) as user_liked
        FROM posts p WHERE p.id = ?
    """, (session["user_id"], post_id)).fetchone()
    if not post:
        conn.close()
        abort(404)
    comments = conn.execute(
        "SELECT * FROM comments WHERE post_id = ? ORDER BY created_at", (post_id,)
    ).fetchall()
    conn.close()
    return render_template("post_detail.html", post=post, comments=comments)


@app.route("/feed/<int:post_id>/like", methods=["POST"])
@student_required
def like_post(post_id):
    conn = get_db()
    existing = conn.execute(
        "SELECT id FROM likes WHERE post_id = ? AND user_id = ?",
        (post_id, session["user_id"]),
    ).fetchone()
    if existing:
        conn.execute("DELETE FROM likes WHERE id = ?", (existing["id"],))
    else:
        conn.execute(
            "INSERT INTO likes (post_id, user_id) VALUES (?, ?)",
            (post_id, session["user_id"]),
        )
    conn.commit()
    conn.close()
    return redirect(request.referrer or url_for("feed"))


@app.route("/feed/<int:post_id>/comment", methods=["POST"])
@student_required
def comment_post(post_id):
    content = request.form.get("content", "").strip()
    if content:
        conn = get_db()
        conn.execute(
            "INSERT INTO comments (post_id, user_id, content) VALUES (?, ?, ?)",
            (post_id, session["user_id"], content),
        )
        conn.commit()
        conn.close()
    return redirect(url_for("post_detail", post_id=post_id))


@app.route("/feed/<int:post_id>/delete", methods=["POST"])
@student_required
def delete_post(post_id):
    conn = get_db()
    post = conn.execute("SELECT user_id FROM posts WHERE id = ?", (post_id,)).fetchone()
    if post and post["user_id"] == session["user_id"]:
        conn.execute("DELETE FROM comments WHERE post_id = ?", (post_id,))
        conn.execute("DELETE FROM likes WHERE post_id = ?", (post_id,))
        conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        conn.commit()
        flash("Post deleted.", "info")
    else:
        flash("You can only delete your own posts.", "danger")
    conn.close()
    return redirect(url_for("feed"))


@app.route("/feed/<int:post_id>/report", methods=["POST"])
@student_required
def report_post(post_id):
    reason = request.form.get("reason", "Inappropriate content").strip()
    conn = get_db()
    conn.execute(
        "INSERT INTO reports (reporter_id, post_id, reason) VALUES (?, ?, ?)",
        (session["user_id"], post_id, reason),
    )
    conn.commit()
    conn.close()
    flash("Post reported. Admin will review.", "success")
    return redirect(url_for("feed"))


# ─── Timetable ─────────────────────────────────────────────────────────────────

@app.route("/timetable")
@student_required
def timetable():
    conn = get_db()
    entries = conn.execute(
        "SELECT * FROM timetable WHERE user_id = ? ORDER BY day, start_time",
        (session["user_id"],),
    ).fetchall()
    conn.close()
    by_day = {d: [] for d in DAYS_ORDER}
    for e in entries:
        if e["day"] in by_day:
            by_day[e["day"]].append(e)
    has_classes = len(entries) > 0
    return render_template("timetable.html", by_day=by_day, days=DAYS_ORDER, has_classes=has_classes)


@app.route("/timetable/add", methods=["GET", "POST"])
@student_required
def add_timetable():
    if request.method == "POST":
        subject = request.form.get("subject", "").strip()
        day = request.form.get("day", "")
        start = request.form.get("start_time", "")
        end = request.form.get("end_time", "")
        room = request.form.get("room", "").strip()
        faculty = request.form.get("faculty", "").strip()
        color = request.form.get("color", SUBJECT_COLORS[0])
        if not all([subject, day, start, end]):
            flash("Subject, day, and times are required.", "danger")
        else:
            conn = get_db()
            conn.execute(
                """INSERT INTO timetable (user_id, subject, day, start_time, end_time, room, faculty, color)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (session["user_id"], subject, day, start, end, room, faculty, color),
            )
            conn.commit()
            conn.close()
            flash("Class added to timetable.", "success")
            return redirect(url_for("timetable"))
    return render_template("timetable_form.html", entry=None, days=DAYS_ORDER, colors=SUBJECT_COLORS)


@app.route("/timetable/<int:entry_id>/edit", methods=["GET", "POST"])
@student_required
def edit_timetable(entry_id):
    conn = get_db()
    entry = conn.execute(
        "SELECT * FROM timetable WHERE id = ? AND user_id = ?",
        (entry_id, session["user_id"]),
    ).fetchone()
    if not entry:
        conn.close()
        abort(404)
    if request.method == "POST":
        conn.execute(
            """UPDATE timetable SET subject=?, day=?, start_time=?, end_time=?,
               room=?, faculty=?, color=? WHERE id=? AND user_id=?""",
            (request.form.get("subject"), request.form.get("day"),
             request.form.get("start_time"), request.form.get("end_time"),
             request.form.get("room"), request.form.get("faculty"),
             request.form.get("color"), entry_id, session["user_id"]),
        )
        conn.commit()
        conn.close()
        flash("Timetable updated.", "success")
        return redirect(url_for("timetable"))
    conn.close()
    return render_template("timetable_form.html", entry=entry, days=DAYS_ORDER, colors=SUBJECT_COLORS)


@app.route("/timetable/<int:entry_id>/delete", methods=["POST"])
@student_required
def delete_timetable(entry_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM timetable WHERE id = ? AND user_id = ?",
        (entry_id, session["user_id"]),
    )
    conn.commit()
    conn.close()
    flash("Entry removed.", "info")
    return redirect(url_for("timetable"))


# ─── Study groups ──────────────────────────────────────────────────────────────

def _study_group_members_query():
    return """
        SELECT gm.*, u.email,
               COALESCE(gm.member_name, u.name) AS display_name,
               COALESCE(gm.member_phone, '') AS display_phone,
               COALESCE(gm.member_department, u.department) AS display_department,
               gm.joined_at
        FROM group_members gm
        JOIN users u ON gm.user_id = u.id
        WHERE gm.group_id = ?
        ORDER BY gm.joined_at ASC
    """


@app.route("/study-groups")
@student_required
def study_groups():
    search = request.args.get("q", "").strip()
    uid = session["user_id"]
    conn = get_db()
    base_sql = """
        SELECT g.*, u.name as creator_name,
               (SELECT COUNT(*) FROM group_members WHERE group_id = g.id) as member_count,
               EXISTS(SELECT 1 FROM group_members WHERE group_id = g.id AND user_id = ?) as is_member,
               (g.creator_id = ?) as is_creator
        FROM study_groups g JOIN users u ON g.creator_id = u.id
    """
    if search:
        groups = conn.execute(
            base_sql + " WHERE g.name LIKE ? OR g.subject LIKE ? ORDER BY g.created_at DESC",
            (uid, uid, f"%{search}%", f"%{search}%"),
        ).fetchall()
    else:
        groups = conn.execute(
            base_sql + " ORDER BY g.created_at DESC",
            (uid, uid),
        ).fetchall()
    conn.close()
    return render_template("study_groups.html", groups=groups, search=search)


@app.route("/study-groups/create", methods=["GET", "POST"])
@student_required
def create_study_group():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        subject = request.form.get("subject", "").strip()
        desc = request.form.get("description", "").strip()
        meeting = request.form.get("meeting_time", "").strip()
        whatsapp = request.form.get("whatsapp_link", "").strip()
        if not name or not subject:
            flash("Name and subject are required.", "danger")
        else:
            conn = get_db()
            cur = conn.cursor()
            cur.execute(
                """INSERT INTO study_groups
                   (name, subject, description, meeting_time, whatsapp_link, creator_id)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (name, subject, desc, meeting, whatsapp or None, session["user_id"]),
            )
            gid = cur.lastrowid
            user = g.user
            cur.execute(
                """INSERT INTO group_members
                   (group_id, user_id, member_name, member_phone, member_department)
                   VALUES (?, ?, ?, ?, ?)""",
                (gid, session["user_id"], user["name"], "", user["department"]),
            )
            conn.commit()
            conn.close()
            flash("Study group created!", "success")
            return redirect(url_for("study_groups"))
    return render_template("study_group_form.html")


@app.route("/study-groups/<int:group_id>/join", methods=["GET", "POST"])
@student_required
def join_study_group(group_id):
    conn = get_db()
    group = conn.execute(
        """SELECT g.*, u.name as creator_name
           FROM study_groups g JOIN users u ON g.creator_id = u.id
           WHERE g.id = ?""",
        (group_id,),
    ).fetchone()
    if not group:
        conn.close()
        abort(404)
    exists = conn.execute(
        "SELECT id FROM group_members WHERE group_id = ? AND user_id = ?",
        (group_id, session["user_id"]),
    ).fetchone()
    if exists:
        conn.close()
        flash("You are already in this group.", "info")
        return redirect(url_for("study_groups"))

    user = g.user
    if request.method == "POST":
        member_name = request.form.get("member_name", "").strip()
        member_phone = request.form.get("member_phone", "").strip()
        member_department = request.form.get("member_department", "").strip()
        if not member_name or not member_phone or not member_department:
            flash("Name, phone number, and department are required.", "danger")
            conn.close()
            return render_template(
                "study_group_join.html",
                group=group,
                member_name=member_name or user["name"],
                member_phone=member_phone,
                member_department=member_department or user["department"],
            )
        conn.execute(
            """INSERT INTO group_members
               (group_id, user_id, member_name, member_phone, member_department)
               VALUES (?, ?, ?, ?, ?)""",
            (group_id, session["user_id"], member_name, member_phone, member_department),
        )
        conn.commit()
        conn.close()
        return render_template("study_group_joined.html", group=group)

    conn.close()
    return render_template(
        "study_group_join.html",
        group=group,
        member_name=user["name"],
        member_phone="",
        member_department=user["department"],
    )


@app.route("/study-groups/<int:group_id>/members")
@student_required
def study_group_members(group_id):
    conn = get_db()
    group = conn.execute(
        """SELECT g.*, u.name as creator_name
           FROM study_groups g JOIN users u ON g.creator_id = u.id
           WHERE g.id = ?""",
        (group_id,),
    ).fetchone()
    if not group:
        conn.close()
        abort(404)
    is_creator = group["creator_id"] == session["user_id"]
    if not is_creator:
        conn.close()
        flash("Only the group creator can view member details.", "danger")
        return redirect(url_for("study_groups"))
    members = conn.execute(_study_group_members_query(), (group_id,)).fetchall()
    conn.close()
    return render_template(
        "study_group_members.html", group=group, members=members, is_creator=True
    )


@app.route("/study-groups/<int:group_id>/whatsapp", methods=["GET", "POST"])
@student_required
def edit_study_group_whatsapp(group_id):
    conn = get_db()
    group = conn.execute("SELECT * FROM study_groups WHERE id = ?", (group_id,)).fetchone()
    if not group:
        conn.close()
        abort(404)
    if group["creator_id"] != session["user_id"]:
        conn.close()
        flash("Only the group creator can edit the WhatsApp link.", "danger")
        return redirect(url_for("study_groups"))
    if request.method == "POST":
        whatsapp = request.form.get("whatsapp_link", "").strip()
        conn.execute(
            "UPDATE study_groups SET whatsapp_link = ? WHERE id = ?",
            (whatsapp or None, group_id),
        )
        conn.commit()
        conn.close()
        flash("WhatsApp link updated.", "success")
        return redirect(url_for("study_groups"))
    conn.close()
    return render_template("study_group_edit_whatsapp.html", group=group)


# ─── Resources ─────────────────────────────────────────────────────────────────

@app.route("/resources")
@student_required
def resources():
    search = request.args.get("q", "").strip()
    subject_filter = request.args.get("subject", "").strip()
    conn = get_db()
    query = """
        SELECT r.*, u.name as uploader_name FROM resources r
        JOIN users u ON r.user_id = u.id WHERE 1=1
    """
    params = []
    if search:
        query += " AND (r.title LIKE ? OR r.subject LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if subject_filter:
        query += " AND r.subject LIKE ?"
        params.append(f"%{subject_filter}%")
    query += " ORDER BY r.created_at DESC"
    items = conn.execute(query, params).fetchall()
    conn.close()
    return render_template("resources.html", resources=items, search=search, subject_filter=subject_filter)


@app.route("/resources/upload", methods=["GET", "POST"])
@student_required
def upload_resource():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        link = request.form.get("link", "").strip()
        rtype = request.form.get("resource_type", "notes")
        file_path = None
        f = request.files.get("file")
        if f and f.filename:
            if not allowed_file(f.filename):
                flash("Invalid file type. Allowed: PDF, images, DOC.", "danger")
                return render_template("resource_upload.html")
            filename = secure_filename(f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{f.filename}")
            f.save(os.path.join(UPLOAD_FOLDER, filename))
            file_path = filename
        if not title or not subject:
            flash("Title and subject are required.", "danger")
        elif not file_path and not link:
            flash("Upload a file or provide a link.", "danger")
        else:
            conn = get_db()
            conn.execute(
                """INSERT INTO resources (user_id, title, subject, file_path, link, resource_type)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (session["user_id"], title, subject, file_path, link or None, rtype),
            )
            conn.commit()
            conn.close()
            flash("Resource uploaded!", "success")
            return redirect(url_for("resources"))
    return render_template("resource_upload.html")


@app.route("/resources/download/<path:filename>")
@student_required
def download_resource(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=True)


# ─── Lost & Found ──────────────────────────────────────────────────────────────

@app.route("/lost-found")
@student_required
def lost_found():
    search = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "")
    conn = get_db()
    query = "SELECT * FROM lost_found WHERE 1=1"
    params = []
    if search:
        query += " AND (item_name LIKE ? OR description LIKE ? OR location LIKE ?)"
        params.extend([f"%{search}%"] * 3)
    if status_filter in ("Lost", "Found"):
        query += " AND status = ?"
        params.append(status_filter)
    query += " ORDER BY created_at DESC"
    items = conn.execute(query, params).fetchall()
    conn.close()
    lost_items = [i for i in items if i["status"] == "Lost"]
    found_items = [i for i in items if i["status"] == "Found"]
    return render_template(
        "lost_found.html", lost_items=lost_items, found_items=found_items,
        search=search, status_filter=status_filter
    )


@app.route("/lost-found/add", methods=["GET", "POST"])
@student_required
def add_lost_found():
    if request.method == "POST":
        item = request.form.get("item_name", "").strip()
        desc = request.form.get("description", "").strip()
        loc = request.form.get("location", "").strip()
        contact = request.form.get("contact", "").strip()
        status = request.form.get("status", "Lost")
        if not item:
            flash("Item name is required.", "danger")
        else:
            conn = get_db()
            conn.execute(
                """INSERT INTO lost_found (user_id, item_name, description, location, contact, status)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (session["user_id"], item, desc, loc, contact, status),
            )
            conn.commit()
            conn.close()
            flash("Report submitted!", "success")
            return redirect(url_for("lost_found"))
    return render_template("lost_found_form.html")


# ─── Events ────────────────────────────────────────────────────────────────────

@app.route("/events")
@student_required
def events():
    conn = get_db()
    upcoming = conn.execute(
        "SELECT * FROM events WHERE event_date >= date('now') ORDER BY event_date"
    ).fetchall()
    past = conn.execute(
        "SELECT * FROM events WHERE event_date < date('now') ORDER BY event_date DESC LIMIT 6"
    ).fetchall()
    conn.close()
    return render_template("events.html", upcoming=upcoming, past=past)


# ─── CGPA Calculator ───────────────────────────────────────────────────────────

@app.route("/cgpa", methods=["GET", "POST"])
@student_required
def cgpa_calculator():
    result = None
    if request.method == "POST":
        semesters = request.form.getlist("sgpa")
        credits = request.form.getlist("credits")
        total_credits = 0
        weighted_sum = 0
        for sgpa, cred in zip(semesters, credits):
            try:
                s, c = float(sgpa), int(cred)
                if 0 <= s <= 10 and c > 0:
                    weighted_sum += s * c
                    total_credits += c
            except ValueError:
                continue
        if total_credits > 0:
            result = round(weighted_sum / total_credits, 2)
            conn = get_db()
            conn.execute(
                "INSERT INTO cgpa_records (user_id, semester, sgpa, credits) VALUES (?, ?, ?, ?)",
                (session["user_id"], "calculated", result, total_credits),
            )
            conn.commit()
            conn.close()
        else:
            flash("Enter valid SGPA and credit values.", "danger")
    return render_template("cgpa.html", result=result)


# ─── Admin routes ────────────────────────────────────────────────────────────────

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    conn = get_db()
    stats = {
        "users": conn.execute("SELECT COUNT(*) as c FROM users").fetchone()["c"],
        "posts": conn.execute("SELECT COUNT(*) as c FROM posts").fetchone()["c"],
        "events": conn.execute("SELECT COUNT(*) as c FROM events").fetchone()["c"],
        "resources": conn.execute("SELECT COUNT(*) as c FROM resources").fetchone()["c"],
        "reports": conn.execute("SELECT COUNT(*) as c FROM reports").fetchone()["c"],
        "banned": conn.execute("SELECT COUNT(*) as c FROM users WHERE is_banned=1").fetchone()["c"],
    }
    recent_users = conn.execute(
        "SELECT * FROM users ORDER BY created_at DESC LIMIT 5"
    ).fetchall()
    recent_reports = conn.execute("""
        SELECT r.*, p.title as post_title FROM reports r
        LEFT JOIN posts p ON r.post_id = p.id ORDER BY r.created_at DESC LIMIT 5
    """).fetchall()
    conn.close()
    return render_template(
        "admin_dashboard.html", stats=stats,
        recent_users=recent_users, recent_reports=recent_reports
    )


@app.route("/admin/users")
@admin_required
def admin_users():
    search = request.args.get("q", "").strip()
    conn = get_db()
    if search:
        users = conn.execute(
            "SELECT * FROM users WHERE name LIKE ? OR email LIKE ? ORDER BY created_at DESC",
            (f"%{search}%", f"%{search}%"),
        ).fetchall()
    else:
        users = conn.execute("SELECT * FROM users ORDER BY created_at DESC").fetchall()
    conn.close()
    return render_template("admin_users.html", users=users, search=search)


@app.route("/admin/users/<int:user_id>/ban", methods=["POST"])
@admin_required
def ban_user(user_id):
    conn = get_db()
    conn.execute("UPDATE users SET is_banned = 1 WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    flash("User banned.", "warning")
    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:user_id>/unban", methods=["POST"])
@admin_required
def unban_user(user_id):
    conn = get_db()
    conn.execute("UPDATE users SET is_banned = 0 WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    flash("User unbanned.", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
@admin_required
def delete_user(user_id):
    conn = get_db()
    for table, col in [
        ("group_members", "user_id"), ("timetable", "user_id"),
        ("resources", "user_id"), ("lost_found", "user_id"),
        ("comments", "user_id"), ("likes", "user_id"),
    ]:
        conn.execute(f"DELETE FROM {table} WHERE {col} = ?", (user_id,))
    conn.execute("DELETE FROM posts WHERE user_id = ?", (user_id,))
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    conn.commit()
    conn.close()
    flash("User deleted.", "info")
    return redirect(url_for("admin_users"))


@app.route("/admin/posts")
@admin_required
def admin_posts():
    conn = get_db()
    posts = conn.execute("""
        SELECT p.*, u.email,
               (SELECT COUNT(*) FROM likes WHERE post_id = p.id) as like_count
        FROM posts p JOIN users u ON p.user_id = u.id ORDER BY p.created_at DESC
    """).fetchall()
    conn.close()
    return render_template("admin_posts.html", posts=posts)


@app.route("/admin/posts/<int:post_id>/delete", methods=["POST"])
@admin_required
def admin_delete_post(post_id):
    conn = get_db()
    conn.execute("DELETE FROM comments WHERE post_id = ?", (post_id,))
    conn.execute("DELETE FROM likes WHERE post_id = ?", (post_id,))
    conn.execute("DELETE FROM posts WHERE id = ?", (post_id,))
    conn.commit()
    conn.close()
    flash("Post removed.", "info")
    return redirect(url_for("admin_posts"))


@app.route("/admin/events", methods=["GET", "POST"])
@admin_required
def admin_events():
    conn = get_db()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "add":
            name = request.form.get("name", "").strip()
            desc = request.form.get("description", "").strip()
            edate = request.form.get("event_date", "")
            venue = request.form.get("venue", "").strip()
            poster_path = None
            f = request.files.get("poster")
            if f and f.filename and allowed_file(f.filename):
                poster_path = secure_filename(f"event_{datetime.now().strftime('%Y%m%d%H%M%S')}_{f.filename}")
                f.save(os.path.join(UPLOAD_FOLDER, poster_path))
            if name and edate:
                conn.execute(
                    "INSERT INTO events (name, description, event_date, venue, poster_path) VALUES (?, ?, ?, ?, ?)",
                    (name, desc, edate, venue, poster_path),
                )
                conn.commit()
                flash("Event added.", "success")
        elif action == "delete":
            eid = request.form.get("event_id")
            conn.execute("DELETE FROM events WHERE id = ?", (eid,))
            conn.commit()
            flash("Event deleted.", "info")
    events_list = conn.execute("SELECT * FROM events ORDER BY event_date DESC").fetchall()
    conn.close()
    return render_template("admin_events.html", events=events_list)


@app.route("/admin/resources")
@admin_required
def admin_resources():
    conn = get_db()
    items = conn.execute("""
        SELECT r.*, u.email FROM resources r JOIN users u ON r.user_id = u.id
        ORDER BY r.created_at DESC
    """).fetchall()
    conn.close()
    return render_template("admin_resources.html", resources=items)


@app.route("/admin/resources/<int:rid>/delete", methods=["POST"])
@admin_required
def admin_delete_resource(rid):
    conn = get_db()
    res = conn.execute("SELECT file_path FROM resources WHERE id = ?", (rid,)).fetchone()
    if res and res["file_path"]:
        path = os.path.join(UPLOAD_FOLDER, res["file_path"])
        if os.path.exists(path):
            os.remove(path)
    conn.execute("DELETE FROM resources WHERE id = ?", (rid,))
    conn.commit()
    conn.close()
    flash("Resource removed.", "info")
    return redirect(url_for("admin_resources"))


@app.route("/admin/announcements", methods=["GET", "POST"])
@admin_required
def admin_announcements():
    conn = get_db()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if title and content:
            conn.execute(
                "INSERT INTO announcements (admin_id, title, content) VALUES (?, ?, ?)",
                (session["admin_id"], title, content),
            )
            conn.commit()
            flash("Announcement posted.", "success")
    announcements = conn.execute(
        "SELECT * FROM announcements ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return render_template("admin_announcements.html", announcements=announcements)


@app.route("/admin/reports")
@admin_required
def admin_reports():
    conn = get_db()
    reports = conn.execute("""
        SELECT r.*, p.title as post_title, u.email as reporter_email
        FROM reports r
        LEFT JOIN posts p ON r.post_id = p.id
        LEFT JOIN users u ON r.reporter_id = u.id
        ORDER BY r.created_at DESC
    """).fetchall()
    conn.close()
    return render_template("admin_reports.html", reports=reports)


@app.route("/admin/study-groups")
@admin_required
def admin_study_groups():
    conn = get_db()
    groups = conn.execute("""
        SELECT g.*, u.name as creator_name,
               (SELECT COUNT(*) FROM group_members WHERE group_id = g.id) as member_count
        FROM study_groups g JOIN users u ON g.creator_id = u.id
        ORDER BY g.created_at DESC
    """).fetchall()
    conn.close()
    return render_template("admin_study_groups.html", groups=groups)


@app.route("/admin/study-groups/<int:group_id>/members")
@admin_required
def admin_study_group_members(group_id):
    conn = get_db()
    group = conn.execute(
        """SELECT g.*, u.name as creator_name
           FROM study_groups g JOIN users u ON g.creator_id = u.id
           WHERE g.id = ?""",
        (group_id,),
    ).fetchone()
    if not group:
        conn.close()
        abort(404)
    members = conn.execute(_study_group_members_query(), (group_id,)).fetchall()
    conn.close()
    return render_template(
        "admin_study_group_members.html",
        group=group,
        members=members,
    )


# ─── Error handlers ──────────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", code=404, message="Page not found"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("error.html", code=500, message="Something went wrong"), 500


if __name__ == "__main__":
    init_db()
    migrate_db()
    app.run(
        host="0.0.0.0",
        debug=False,
        port=int(os.environ.get("PORT", 5000))
    )
