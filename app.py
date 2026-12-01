import os
import sqlite3
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "development-only-change-this-secret")
DATABASE = os.environ.get("DATABASE_PATH", "opportunity_hub.db")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower()

CATEGORIES = [
    "Jobs", "Learnerships", "Internships", "Bursaries",
    "Funding", "Grants", "Business Opportunities", "Training"
]

def db_conn():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db_conn() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            account_type TEXT NOT NULL DEFAULT 'individual',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            organisation TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            requirements TEXT DEFAULT '',
            application_url TEXT DEFAULT '',
            closing_date TEXT DEFAULT '',
            submitted_by INTEGER,
            approved INTEGER NOT NULL DEFAULT 1,
            is_sample INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY(submitted_by) REFERENCES users(id)
        );
        CREATE TABLE IF NOT EXISTS saved (
            user_id INTEGER NOT NULL,
            opportunity_id INTEGER NOT NULL,
            PRIMARY KEY(user_id, opportunity_id),
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
            FOREIGN KEY(opportunity_id) REFERENCES opportunities(id) ON DELETE CASCADE
        );
        """)
        if db.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0] == 0:
            now = datetime.utcnow().isoformat()
            samples = [
                ("Example: Entry-level administrator", "Jobs", "Sample organisation", "Western Cape",
                 "Demonstration listing only. Replace this with a verified opportunity.",
                 "Check the real employer's requirements before applying.", "", "", 1, 1, now),
                ("Example: Youth skills programme", "Learnerships", "Sample training provider", "All South Africa",
                 "Sample learnership listing for demonstration only.",
                 "Confirm eligibility and application dates with the provider.", "", "", 1, 1, now),
                ("Example: Small business funding", "Funding", "Sample funding organisation", "All South Africa",
                 "Demonstration entry only. No funding is offered through this sample.",
                 "Verify the funder's official application process.", "", "", 1, 1, now)
            ]
            db.executemany("""INSERT INTO opportunities
                (title, category, organisation, location, description, requirements,
                 application_url, closing_date, approved, is_sample, created_at)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""", samples)

@app.before_request
def ensure_database():
    init_db()

def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    with db_conn() as db:
        return db.execute(
            "SELECT id, name, email, account_type FROM users WHERE id=?", (user_id,)
        ).fetchone()

@app.context_processor
def inject_globals():
    return {"categories": CATEGORIES, "current_user": current_user(), "admin_email": ADMIN_EMAIL}

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user or not ADMIN_EMAIL or user["email"].lower() != ADMIN_EMAIL:
            abort(403)
        return view(*args, **kwargs)
    return wrapped

@app.route("/")
def home():
    with db_conn() as db:
        latest = db.execute(
            "SELECT * FROM opportunities WHERE approved=1 ORDER BY created_at DESC LIMIT 6"
        ).fetchall()
        totals = db.execute(
            "SELECT category, COUNT(*) AS total FROM opportunities WHERE approved=1 GROUP BY category"
        ).fetchall()
    return render_template("home.html", latest=latest, totals=totals)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        account_type = request.form.get("account_type", "individual")
        if not name or not email or len(password) < 8:
            flash("Enter your name, email and a password of at least 8 characters.", "danger")
        elif account_type not in ("individual", "business"):
            flash("Choose a valid account type.", "danger")
        else:
            try:
                with db_conn() as db:
                    cur = db.execute("""INSERT INTO users
                        (name, email, password_hash, account_type, created_at)
                        VALUES (?, ?, ?, ?, ?)""",
                        (name, email, generate_password_hash(password), account_type,
                         datetime.utcnow().isoformat()))
                    session.clear()
                    session["user_id"] = cur.lastrowid
                flash("Your account has been created.", "success")
                return redirect(url_for("dashboard"))
            except sqlite3.IntegrityError:
                flash("That email address is already registered.", "danger")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with db_conn() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash("Welcome back.", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("home"))

@app.route("/opportunities")
def opportunities():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    location = request.args.get("location", "").strip()
    sql = "SELECT * FROM opportunities WHERE approved=1"
    params = []
    if search:
        sql += " AND (title LIKE ? OR organisation LIKE ? OR description LIKE ?)"
        params += [f"%{search}%"] * 3
    if category in CATEGORIES:
        sql += " AND category=?"
        params.append(category)
    if location:
        sql += " AND location LIKE ?"
        params.append(f"%{location}%")
    sql += " ORDER BY created_at DESC"
    with db_conn() as db:
        items = db.execute(sql, params).fetchall()
    return render_template("opportunities.html", items=items, q=search,
                           selected_category=category, location=location)

@app.route("/opportunity/<int:opportunity_id>")
def opportunity_detail(opportunity_id):
    with db_conn() as db:
        item = db.execute(
            "SELECT * FROM opportunities WHERE id=? AND approved=1", (opportunity_id,)
        ).fetchone()
    if not item:
        abort(404)
    saved = False
    user = current_user()
    if user:
        with db_conn() as db:
            saved = db.execute(
                "SELECT 1 FROM saved WHERE user_id=? AND opportunity_id=?",
                (user["id"], opportunity_id)
            ).fetchone() is not None
    return render_template("detail.html", item=item, saved=saved)

@app.route("/save/<int:opportunity_id>", methods=["POST"])
@login_required
def toggle_save(opportunity_id):
    user = current_user()
    with db_conn() as db:
        exists = db.execute(
            "SELECT 1 FROM saved WHERE user_id=? AND opportunity_id=?",
            (user["id"], opportunity_id)
        ).fetchone()
        if exists:
            db.execute("DELETE FROM saved WHERE user_id=? AND opportunity_id=?",
                       (user["id"], opportunity_id))
            flash("Opportunity removed from your saved list.", "success")
        else:
            db.execute("INSERT OR IGNORE INTO saved (user_id, opportunity_id) VALUES (?, ?)",
                       (user["id"], opportunity_id))
            flash("Opportunity saved.", "success")
    return redirect(request.referrer or url_for("opportunity_detail", opportunity_id=opportunity_id))

@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    with db_conn() as db:
        saved = db.execute("""SELECT o.* FROM opportunities o
            JOIN saved s ON s.opportunity_id=o.id
            WHERE s.user_id=? ORDER BY o.created_at DESC""", (user["id"],)).fetchall()
        submitted = db.execute("""SELECT * FROM opportunities
            WHERE submitted_by=? ORDER BY created_at DESC""", (user["id"],)).fetchall()
    return render_template("dashboard.html", saved=saved, submitted=submitted)

@app.route("/submit", methods=["GET", "POST"])
@login_required
def submit_opportunity():
    if request.method == "POST":
        data = {key: request.form.get(key, "").strip() for key in
                ("title", "category", "organisation", "location", "description",
                 "requirements", "application_url", "closing_date")}
        if not all(data[k] for k in ("title", "category", "organisation", "location", "description")):
            flash("Please complete all required fields.", "danger")
        elif data["category"] not in CATEGORIES:
            flash("Choose a valid category.", "danger")
        elif data["application_url"] and not data["application_url"].startswith(("https://", "http://")):
            flash("Application link must start with http:// or https://.", "danger")
        else:
            user = current_user()
            with db_conn() as db:
                db.execute("""INSERT INTO opportunities
                    (title, category, organisation, location, description, requirements,
                     application_url, closing_date, submitted_by, approved, is_sample, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?)""",
                    (data["title"], data["category"], data["organisation"], data["location"],
                     data["description"], data["requirements"], data["application_url"],
                     data["closing_date"], user["id"], datetime.utcnow().isoformat()))
            flash("Submitted for review. It will appear publicly after approval.", "success")
            return redirect(url_for("dashboard"))
    return render_template("submit.html")

@app.route("/admin")
@admin_required
def admin():
    with db_conn() as db:
        pending = db.execute(
            "SELECT * FROM opportunities WHERE approved=0 ORDER BY created_at"
        ).fetchall()
    return render_template("admin.html", pending=pending)

@app.route("/admin/approve/<int:opportunity_id>", methods=["POST"])
@admin_required
def approve_opportunity(opportunity_id):
    with db_conn() as db:
        db.execute("UPDATE opportunities SET approved=1 WHERE id=?", (opportunity_id,))
    flash("Opportunity approved.", "success")
    return redirect(url_for("admin"))

@app.route("/admin/reject/<int:opportunity_id>", methods=["POST"])
@admin_required
def reject_opportunity(opportunity_id):
    with db_conn() as db:
        db.execute("DELETE FROM opportunities WHERE id=? AND approved=0", (opportunity_id,))
    flash("Pending submission deleted.", "success")
    return redirect(url_for("admin"))

@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The page or opportunity could not be found."), 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
