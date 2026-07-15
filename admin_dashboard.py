# admin_dashboard.py
import base64
import json
import os
import sqlite3
import secrets

import face_recognition
import numpy as np
from flask import (
    Flask, render_template, send_file, redirect, url_for, request,
    session, flash, jsonify
)
from datetime import datetime
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

# -----------------------
# Configurations
# -----------------------
DB_PATH = "security_db.sqlite"
STATIC_UNKNOWN_DIR = os.path.join("static", "unknown_faces")

app = Flask(__name__)

# Secure Secret Key (env or random)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(32))

# Cookie security
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SECURE=True,  # HTTPS only (production)
    SESSION_COOKIE_SAMESITE="Lax"
)

os.makedirs(STATIC_UNKNOWN_DIR, exist_ok=True)

# Admin credentials (stored securely)
ADMIN_USERNAME = "admin"
# Pre-hash password once (store in DB ideally)
ADMIN_PASSWORD_HASH = generate_password_hash("admin123")


# -----------------------
# DB Connection
# -----------------------
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


# -----------------------
# Decorator: Login Required
# -----------------------
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("admin_logged_in"):
            flash("Please login first.", "warning")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


# -----------------------
# Routes
# -----------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        if username == ADMIN_USERNAME and check_password_hash(ADMIN_PASSWORD_HASH, password):
            session["admin_logged_in"] = True
            flash("Login successful!", "success")
            return redirect(url_for("index"))
        else:
            flash("Invalid username or password", "danger")
            return redirect(url_for("login"))
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.pop("admin_logged_in", None)
    flash("Logged out successfully.", "info")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def index():
    conn = get_db_connection()
    c = conn.cursor()

    # Filters
    search_query = request.args.get('search', '').strip()
    user_type = request.args.get('type', 'all')

    # Count
    c.execute("SELECT COUNT(DISTINCT name) FROM users")
    unique_users = c.fetchone()[0]

    c.execute("SELECT COUNT(*) FROM users")
    total_samples = c.fetchone()[0]

    # Query
    query = """
        SELECT id, name, age, roll_no, info, photo_path
        FROM users
        WHERE id IN (
            SELECT MIN(id) FROM users GROUP BY roll_no
        )
    """
    params = []

    if search_query:
        query += " AND (name LIKE ? OR roll_no LIKE ?)"
        search_term = f"%{search_query}%"
        params.extend([search_term, search_term])

    if user_type != 'all':
        query += " AND info LIKE ?"
        params.append(f"%{user_type}%")

    query += " ORDER BY name"
    c.execute(query, params)
    users = c.fetchall()

    conn.close()
    return render_template(
        "index.html",
        unique_users=unique_users,
        total_samples=total_samples,
        users=users,
        search_query=search_query,
        current_type=user_type
    )



@app.route("/logs")
@login_required
def logs():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("""
        SELECT id, name, image_path, timestamp
        FROM access_log
        WHERE name = 'Unknown'
        ORDER BY timestamp DESC
        LIMIT 200
    """)

    # Process timestamps
    formatted_logs = []
    for row in c.fetchall():
        log = dict(row)
        try:
            # Parse the original timestamp (assuming format: YYYYMMDD_HHMMSS)
            dt = datetime.strptime(log['timestamp'], "%Y%m%d_%H%M%S")
            # Create formatted versions (platform-independent)
            time_str = dt.strftime("%I:%M:%S %p").lstrip("0").replace(" 0", " ")  # 8:22:34 PM
            date_str = dt.strftime("%A, %B %d, %Y")  # Sunday, August 17, 2025
            log['time'] = time_str
            log['date'] = date_str
        except ValueError:
            log['time'] = "Unknown time"
            log['date'] = "Unknown date"
        formatted_logs.append(log)

    conn.close()

    # Current time in the same format (platform-independent)
    now_dt = datetime.now()
    current_time = now_dt.strftime("%I:%M:%S %p").lstrip("0").replace(" 0", " ")
    current_date = now_dt.strftime("%A, %B %d, %Y")
    now_formatted = f"{current_time} {current_date}"

    return render_template("logs.html", logs=formatted_logs, now=now_formatted)


@app.route("/delete_unknown/<int:log_id>")
@login_required
def delete_unknown(log_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT image_path FROM access_log WHERE id = ?", (log_id,))
    row = c.fetchone()
    if row:
        image_path = row[0]
        if image_path:
            fullpath = os.path.abspath(os.path.join("static", image_path))
            if fullpath.startswith(os.path.abspath("static")):  # Safe check
                try:
                    if os.path.exists(fullpath):
                        os.remove(fullpath)
                except Exception:
                    pass
        c.execute("DELETE FROM access_log WHERE id = ?", (log_id,))
        conn.commit()
    conn.close()
    return redirect(url_for("logs"))



@app.route("/delete_user", methods=["POST"])
@login_required
def delete_user():
    user_id = request.form.get("user_id")
    if not user_id:
        flash("User ID is required", "error")
        return redirect(url_for("index"))

    conn = get_db_connection()
    try:
        # ဒီ user ရဲ့ photo path ကို ရှာမယ်
        c = conn.cursor()
        c.execute("SELECT photo_path FROM users WHERE id = ? OR roll_no = ?", (user_id, user_id))
        user = c.fetchone()

        if user:
            # Photo ဖိုင်ကို delete လုပ်မယ်
            if user['photo_path']:
                photo_path = os.path.join("static", user['photo_path'])
                if os.path.exists(photo_path):
                    os.remove(photo_path)

            # Database ကနေ delete လုပ်မယ်
            c.execute("DELETE FROM users WHERE id = ? OR roll_no = ?", (user_id, user_id))
            conn.commit()
            flash(f"User {user_id} has been deleted successfully", "success")
        else:
            flash("User not found", "error")

    except Exception as e:
        conn.rollback()
        flash(f"Error deleting user: {str(e)}", "error")
    finally:
        conn.close()

    return redirect(url_for("index"))


@app.route("/update_user/<user_id>", methods=["GET", "POST"])
@login_required
def update_user(user_id):
    conn = get_db_connection()

    if request.method == "POST":
        name = request.form.get("name")
        age = request.form.get("age")
        info = request.form.get("info")

        try:
            c = conn.cursor()
            c.execute("""
                UPDATE users 
                SET name = ?, age = ?, info = ?
                WHERE id = ? OR roll_no = ?
            """, (name, age, info, user_id, user_id))
            conn.commit()
            flash("User updated successfully", "success")
            return redirect(url_for("index"))
        except Exception as e:
            conn.rollback()
            flash(f"Error updating user: {str(e)}", "error")
        finally:
            conn.close()

    # GET request အတွက် user information ကို ပြမယ်
    c = conn.cursor()
    c.execute("SELECT * FROM users WHERE id = ? OR roll_no = ?", (user_id, user_id))
    user = c.fetchone()
    conn.close()

    if not user:
        flash("User not found", "error")
        return redirect(url_for("index"))

    return render_template("update_user.html", user=user)


# -----------------------
# PDF Export
# -----------------------
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch
from reportlab.lib import colors


@app.route("/export_unknown_pdf")
@login_required
def export_unknown_pdf():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT id, name, image_path, timestamp FROM access_log WHERE name='Unknown' ORDER BY id")
    rows = c.fetchall()
    conn.close()

    if not rows:
        return "No unknown logs to export."

    pdf_filename = f"unknown_logs_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    c_pdf = canvas.Canvas(pdf_filename, pagesize=letter)
    width, height = letter
    margin = 0.75 * inch

    # Title
    c_pdf.setFont("Helvetica-Bold", 18)
    c_pdf.drawCentredString(width / 2, height - margin, "Unknown Face Logs")
    c_pdf.setStrokeColor(colors.black)
    c_pdf.line(margin, height - margin - 5, width - margin, height - margin - 5)

    y = height - margin - 40

    for row in rows:
        if y < margin + 100:
            c_pdf.showPage()
            y = height - margin - 40
            c_pdf.setFont("Helvetica-Bold", 18)
            c_pdf.drawCentredString(width / 2, height - margin, "Unknown Face Logs")
            c_pdf.line(margin, height - margin - 5, width - margin, height - margin - 5)
            y -= 40

        c_pdf.setFont("Helvetica", 12)
        c_pdf.drawString(margin + 100, y, f"Time: {row['timestamp']}")
        y -= 18

        image_path = row["image_path"]
        if image_path:
            full_image_path = os.path.abspath(os.path.join("static", image_path))
            if full_image_path.startswith(os.path.abspath("static")) and os.path.exists(full_image_path):
                try:
                    c_pdf.drawImage(full_image_path, margin, y - 1.2*inch, width=1.5*inch, height=1.5*inch, preserveAspectRatio=True, mask='auto')
                except Exception:
                    c_pdf.setFont("Helvetica-Oblique", 10)
                    c_pdf.drawString(margin, y, f"[Error loading image: {image_path}]")
            else:
                c_pdf.setFont("Helvetica-Oblique", 10)
                c_pdf.drawString(margin, y, "[Image not found]")
            y -= 1.7*inch
        else:
            c_pdf.setFont("Helvetica-Oblique", 10)
            c_pdf.drawString(margin, y, "[No image available]")
            y -= 0.5*inch

        c_pdf.setStrokeColor(colors.grey)
        c_pdf.setLineWidth(0.5)
        c_pdf.line(margin, y, width - margin, y)
        y -= 15

    c_pdf.save()
    return send_file(pdf_filename, as_attachment=True)


# -----------------------
# Run
# -----------------------
if __name__ == "__main__":
    app.run(debug=True)  # ❌ Production မှာ debug=False
