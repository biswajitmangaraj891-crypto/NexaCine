import os
import sqlite3
from functools import wraps
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session, flash, g
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "replace-this-with-a-long-random-secret")
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(app.instance_path, "nexacine.db"))
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

SERVICES = [
    {"name": "Cinematic Reels", "desc": "Cinematic reels that capture emotions and tell your story."},
    {"name": "Event Coverage", "desc": "Professional coverage for your special events and memorable moments."},
    {"name": "Product Photography", "desc": "High-quality product photography that highlights every detail."},
    {"name": "Brand Promotion", "desc": "Promote your brand with creative content that stands out."},
    {"name": "Social Media Content", "desc": "Engaging content designed to grow your social media presence."},
    {"name": "Video Editing", "desc": "Professional video editing to bring your vision to life."},
    {"name": "Instant Reels", "desc": "Quick-turnaround reels for real-time sharing and engagement."},
    {"name": "Reels for Weddings", "desc": "Beautiful wedding reels that preserve your big day forever."},
    {"name": "Birthdays, Parties & Events", "desc": "Fun and vibrant content for birthdays, parties and celebrations."},
]

PACKAGES = [
    {"name":"Basic", "price":"₹2,000", "price_num":2000, "desc":"1 cinematic reel (30–60 sec), shoot + professional edit, color grading and HD delivery.", "extra":"Extra shooting time: ₹500/hour"},
    {"name":"Standard", "price":"₹3,500", "price_num":3500, "desc":"2 cinematic reels, 15 edited photos, shoot + edit, color grading and HD/4K delivery.", "extra":"Extra shooting time: ₹500/hour"},
    {"name":"Premium", "price":"₹5,500", "price_num":5500, "desc":"3 cinematic reels, 30 edited photos, 1–2 minute highlight video and HD/4K delivery.", "extra":"Extra shooting time: ₹700/hour"},
    {"name":"Wedding", "price":"₹8,999", "price_num":8999, "desc":"Full mobile coverage, 5 cinematic reels, 50 edited photos and 3–5 minute highlight film.", "extra":"Extra shooting time: ₹1,000/hour"},
    {"name":"Car Delivery", "price":"₹2,500", "price_num":2500, "desc":"1 cinematic reel, professional shoot + edit, creative camera angles and HD delivery.", "extra":"Travel charges paid by client"},
    {"name":"Business & Brand", "price":"₹4,999", "price_num":4999, "desc":"3 promotional reels, product/store shoot, professional editing and logo/text animation.", "extra":"Travel charges paid by client"},
]
EDITING = [
    {"name":"Basic Reel Edit", "price":"₹500"},
    {"name":"Cinematic Reel Edit", "price":"₹1,000"},
    {"name":"Premium Commercial Edit", "price":"₹2,000+"},
]

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db

@app.teardown_appcontext
def close_db(_error):
    conn = g.pop("db", None)
    if conn:
        conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT,
        password_hash TEXT NOT NULL,
        is_admin INTEGER NOT NULL DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS bookings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT NOT NULL,
        service TEXT NOT NULL,
        package TEXT,
        event_date TEXT,
        event_location TEXT,
        details TEXT,
        status TEXT NOT NULL DEFAULT 'New',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS enquiries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        phone TEXT,
        message TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """)
    admin_email = os.environ.get("ADMIN_EMAIL", "biswajitmangaraj891@gmail.com")
    admin_password = os.environ.get("ADMIN_PASSWORD", "ChangeMe123!")
    existing = conn.execute("SELECT id FROM users WHERE email=?", (admin_email,)).fetchone()
    if not existing:
        conn.execute(
            "INSERT INTO users (name,email,phone,password_hash,is_admin) VALUES (?,?,?,?,1)",
            ("NEXA.CINE Admin", admin_email, "", generate_password_hash(admin_password))
        )
    conn.commit()
    conn.close()

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "info")
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("is_admin"):
            flash("Admin access required.", "error")
            return redirect(url_for("admin_login"))
        return fn(*args, **kwargs)
    return wrapper

@app.context_processor
def inject_globals():
    return {"current_user": session.get("user_name"), "is_admin": session.get("is_admin", False)}

@app.route("/")
def home():
    return render_template("index.html", services=SERVICES[:6], packages=PACKAGES[:4])

@app.route("/services")
def services():
    return render_template("services.html", services=SERVICES, packages=PACKAGES, editing=EDITING)

@app.route("/portfolio")
def portfolio():
    return render_template("portfolio.html")

@app.route("/about")
def about():
    return render_template("about.html")

@app.route("/book", methods=["GET", "POST"])
@login_required
def book():
    if request.method == "POST":
        fields = {k: request.form.get(k, "").strip() for k in
                  ["service", "package", "event_date", "event_location", "details"]}
        if not fields["service"]:
            flash("Please select a service.", "error")
        else:
            user = get_db().execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()
            get_db().execute("""INSERT INTO bookings
                (user_id,name,email,phone,service,package,event_date,event_location,details)
                VALUES (?,?,?,?,?,?,?,?,?)""",
                (user["id"], user["name"], user["email"], user["phone"] or "",
                 fields["service"], fields["package"], fields["event_date"],
                 fields["event_location"], fields["details"]))
            get_db().commit()
            flash("Your booking request has been submitted. Our team will contact you to confirm availability and the advance payment.", "success")
            return redirect(url_for("my_bookings"))
    return render_template("book.html", services=SERVICES, packages=PACKAGES, today=date.today().isoformat())

@app.route("/my-bookings")
@login_required
def my_bookings():
    rows = get_db().execute("SELECT * FROM bookings WHERE user_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
    return render_template("my_bookings.html", bookings=rows)

@app.route("/contact", methods=["GET", "POST"])
def contact():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        message = request.form.get("message", "").strip()
        if not name or not email or not message:
            flash("Please fill in your name, email and message.", "error")
        else:
            get_db().execute("INSERT INTO enquiries (name,email,phone,message) VALUES (?,?,?,?)",
                             (name,email,phone,message))
            get_db().commit()
            flash("Thanks! Your enquiry has been sent.", "success")
            return redirect(url_for("contact"))
    return render_template("contact.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name and email, and use a password with at least 8 characters.", "error")
        else:
            try:
                cur = get_db().execute("INSERT INTO users (name,email,phone,password_hash) VALUES (?,?,?,?)",
                    (name,email,phone,generate_password_hash(password)))
                get_db().commit()
                session.update(user_id=cur.lastrowid, user_name=name, is_admin=False)
                flash("Your account is ready. Welcome to NEXA.CINE!", "success")
                return redirect(url_for("book"))
            except sqlite3.IntegrityError:
                flash("That email already has an account. Please log in.", "error")
    return render_template("auth.html", mode="register")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.update(user_id=user["id"], user_name=user["name"], is_admin=bool(user["is_admin"]))
            flash("Welcome back!", "success")
            next_url = request.args.get("next")
            return redirect(next_url if next_url and next_url.startswith("/") else url_for("admin" if user["is_admin"] else "home"))
        flash("Email or password is incorrect.", "error")
    return render_template("auth.html", mode="login")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=? AND is_admin=1", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.update(user_id=user["id"], user_name=user["name"], is_admin=True)
            return redirect(url_for("admin"))
        flash("Admin credentials are incorrect.", "error")
    return render_template("admin_login.html")

@app.route("/admin")
@admin_required
def admin():
    bookings = get_db().execute("SELECT * FROM bookings ORDER BY id DESC").fetchall()
    enquiries = get_db().execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
    customers = get_db().execute("SELECT id,name,email,phone,created_at FROM users WHERE is_admin=0 ORDER BY id DESC").fetchall()
    counts = {
        "bookings": get_db().execute("SELECT COUNT(*) FROM bookings").fetchone()[0],
        "new": get_db().execute("SELECT COUNT(*) FROM bookings WHERE status='New'").fetchone()[0],
        "customers": len(customers),
        "enquiries": len(enquiries),
    }
    return render_template("admin.html", bookings=bookings, enquiries=enquiries, customers=customers, counts=counts)

@app.route("/admin/booking/<int:booking_id>/status", methods=["POST"])
@admin_required
def booking_status(booking_id):
    status = request.form.get("status", "New")
    if status not in ["New", "Contacted", "Confirmed", "Completed", "Cancelled"]:
        status = "New"
    get_db().execute("UPDATE bookings SET status=? WHERE id=?", (status, booking_id))
    get_db().commit()
    flash("Booking status updated.", "success")
    return redirect(url_for("admin") + "#bookings")

with app.app_context():
    init_db()

if __name__ == "__main__":
    app.run(debug=True)
