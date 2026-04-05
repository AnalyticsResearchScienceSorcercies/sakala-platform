"""
SAKALA Hub — Main Flask Application
Member enrollment, library management, merchant registry.
Designed for offline laptop deployment at Site 0 (Cite Soleil).

Run:  python app.py
Open: http://localhost:5000
"""

import os
import base64
import hashlib
import random
import string
from datetime import datetime, timedelta

from flask import (
    Flask, render_template, request, redirect, url_for,
    jsonify, flash, send_from_directory
)

from models import get_db, init_db

app = Flask(__name__)
app.secret_key = os.urandom(24)

PHOTO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "photos")
os.makedirs(PHOTO_DIR, exist_ok=True)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def generate_sakala_id():
    """
    Generate a unique SAKALA ID: SAK-XXXXX-XXXX
    Last 4 digits are a checksum derived from the first 5.
    """
    chars = string.digits
    base = "".join(random.choices(chars, k=5))
    # Checksum: sum of digit values mod 10000, zero-padded
    checksum = sum(int(c) * (i + 1) for i, c in enumerate(base)) * 137
    check_str = f"{checksum % 10000:04d}"
    return f"SAK-{base}-{check_str}"


def verify_sakala_id(sakala_id):
    """Verify the checksum of a SAKALA ID."""
    try:
        parts = sakala_id.split("-")
        if len(parts) != 3 or parts[0] != "SAK":
            return False
        base = parts[1]
        check_str = parts[2]
        checksum = sum(int(c) * (i + 1) for i, c in enumerate(base)) * 137
        return f"{checksum % 10000:04d}" == check_str
    except (ValueError, IndexError):
        return False


def save_photo(data_url, sakala_id):
    """Save a base64 webcam photo to disk. Returns relative path."""
    if not data_url or "base64," not in data_url:
        return None
    header, encoded = data_url.split("base64,", 1)
    img_bytes = base64.b64decode(encoded)
    filename = f"{sakala_id}.jpg"
    filepath = os.path.join(PHOTO_DIR, filename)
    with open(filepath, "wb") as f:
        f.write(img_bytes)
    return f"photos/{filename}"


# ---------------------------------------------------------------------------
# Routes — Dashboard
# ---------------------------------------------------------------------------

@app.route("/")
def dashboard():
    """Dashboard home with stats and recent activity."""
    db = get_db()
    stats = {
        "total_members": db.execute("SELECT COUNT(*) FROM members").fetchone()[0],
        "active_cards": db.execute(
            "SELECT COUNT(*) FROM members WHERE card_status='active'"
        ).fetchone()[0],
        "total_books": db.execute("SELECT COUNT(*) FROM books").fetchone()[0],
        "books_out": db.execute(
            "SELECT COUNT(*) FROM books WHERE status='checked_out'"
        ).fetchone()[0],
        "merchants": db.execute("SELECT COUNT(*) FROM merchants").fetchone()[0],
        "transactions": db.execute("SELECT COUNT(*) FROM transactions").fetchone()[0],
    }
    # Recent activity: last 10 checkouts
    recent = db.execute("""
        SELECT c.checkout_date, m.first_name, m.last_name, b.title, c.return_date
        FROM checkouts c
        JOIN members m ON c.member_id = m.id
        JOIN books b ON c.book_id = b.id
        ORDER BY c.id DESC LIMIT 10
    """).fetchall()
    db.close()
    return render_template("dashboard.html", stats=stats, recent=recent)


# ---------------------------------------------------------------------------
# Routes — Enrollment
# ---------------------------------------------------------------------------

@app.route("/enroll", methods=["GET"])
def enroll_form():
    """Show member enrollment form."""
    return render_template("enroll.html")


@app.route("/enroll", methods=["POST"])
def enroll_process():
    """Process new member enrollment."""
    first_name = request.form.get("first_name", "").strip()
    last_name = request.form.get("last_name", "").strip()
    dob = request.form.get("dob", "").strip()
    address = request.form.get("address", "").strip()
    phone = request.form.get("phone", "").strip()
    photo_data = request.form.get("photo_data", "")
    fingerprint_hash = request.form.get("fingerprint_hash", "")

    if not first_name or not last_name:
        flash("First name and last name are required.", "error")
        return redirect(url_for("enroll_form"))

    # Generate unique ID (retry if collision)
    db = get_db()
    for _ in range(100):
        sakala_id = generate_sakala_id()
        exists = db.execute(
            "SELECT 1 FROM members WHERE sakala_id=?", (sakala_id,)
        ).fetchone()
        if not exists:
            break

    photo_path = save_photo(photo_data, sakala_id)
    now = datetime.now().isoformat()

    db.execute("""
        INSERT INTO members
            (sakala_id, first_name, last_name, dob, address, phone,
             photo_path, fingerprint_hash, card_status, enrolled_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
    """, (sakala_id, first_name, last_name, dob, address, phone,
          photo_path, fingerprint_hash or None, now))
    db.commit()

    member = db.execute(
        "SELECT * FROM members WHERE sakala_id=?", (sakala_id,)
    ).fetchone()
    db.close()

    flash(f"Member {first_name} {last_name} enrolled successfully!", "success")
    return render_template("card_print.html", member=member)


# ---------------------------------------------------------------------------
# Routes — Member Profile
# ---------------------------------------------------------------------------

@app.route("/member/<sakala_id>")
def member_profile(sakala_id):
    """View member profile and checkout history."""
    db = get_db()
    member = db.execute(
        "SELECT * FROM members WHERE sakala_id=?", (sakala_id,)
    ).fetchone()
    if not member:
        flash("Member not found.", "error")
        db.close()
        return redirect(url_for("dashboard"))

    checkouts = db.execute("""
        SELECT c.*, b.title, b.author
        FROM checkouts c
        JOIN books b ON c.book_id = b.id
        WHERE c.member_id = ?
        ORDER BY c.checkout_date DESC
    """, (member["id"],)).fetchall()
    db.close()
    return render_template("member.html", member=member, checkouts=checkouts)


@app.route("/members")
def members_list():
    """List all members with search."""
    q = request.args.get("q", "").strip()
    db = get_db()
    if q:
        members = db.execute("""
            SELECT * FROM members
            WHERE first_name LIKE ? OR last_name LIKE ? OR sakala_id LIKE ?
            ORDER BY enrolled_date DESC
        """, (f"%{q}%", f"%{q}%", f"%{q}%")).fetchall()
    else:
        members = db.execute(
            "SELECT * FROM members ORDER BY enrolled_date DESC"
        ).fetchall()
    db.close()
    return render_template("members_list.html", members=members, query=q)


# ---------------------------------------------------------------------------
# Routes — Library
# ---------------------------------------------------------------------------

@app.route("/library")
def library():
    """Library catalog with search and filter."""
    q = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "")
    lang_filter = request.args.get("lang", "")

    db = get_db()
    query = "SELECT * FROM books WHERE 1=1"
    params = []

    if q:
        query += " AND (title LIKE ? OR author LIKE ?)"
        params.extend([f"%{q}%", f"%{q}%"])
    if status_filter:
        query += " AND status=?"
        params.append(status_filter)
    if lang_filter:
        query += " AND language=?"
        params.append(lang_filter)

    query += " ORDER BY title"
    books = db.execute(query, params).fetchall()
    db.close()
    return render_template("library.html", books=books, query=q,
                           status_filter=status_filter, lang_filter=lang_filter)


@app.route("/library/add", methods=["GET"])
def library_add_form():
    """Show add-book form."""
    return render_template("library_add.html")


@app.route("/library/add", methods=["POST"])
def library_add():
    """Add a new book to the catalog."""
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    isbn = request.form.get("isbn", "").strip()
    language = request.form.get("language", "KR")
    category = request.form.get("category", "reference")

    if not title or not author:
        flash("Title and author are required.", "error")
        return redirect(url_for("library_add_form"))

    db = get_db()
    db.execute("""
        INSERT INTO books (title, author, isbn, language, category, status, added_date)
        VALUES (?, ?, ?, ?, ?, 'available', ?)
    """, (title, author, isbn or None, language, category, datetime.now().isoformat()))
    db.commit()
    db.close()

    flash(f"Book '{title}' added to library.", "success")
    return redirect(url_for("library"))


@app.route("/library/checkout", methods=["POST"])
def library_checkout():
    """Check out a book to a member."""
    member_id_str = request.form.get("member_id", "").strip()
    book_id = request.form.get("book_id", "")

    db = get_db()

    # Accept SAKALA ID or numeric ID
    member = db.execute(
        "SELECT * FROM members WHERE sakala_id=? OR id=?",
        (member_id_str, member_id_str)
    ).fetchone()
    if not member:
        flash("Member not found. Check the SAKALA ID.", "error")
        db.close()
        return redirect(url_for("library"))

    book = db.execute("SELECT * FROM books WHERE id=?", (book_id,)).fetchone()
    if not book:
        flash("Book not found.", "error")
        db.close()
        return redirect(url_for("library"))
    if book["status"] != "available":
        flash("Book is already checked out.", "error")
        db.close()
        return redirect(url_for("library"))

    now = datetime.now()
    due = now + timedelta(days=14)  # 2-week loan period

    db.execute("""
        INSERT INTO checkouts (member_id, book_id, checkout_date, due_date)
        VALUES (?, ?, ?, ?)
    """, (member["id"], book["id"], now.isoformat(), due.isoformat()))
    db.execute("UPDATE books SET status='checked_out' WHERE id=?", (book["id"],))
    db.commit()
    db.close()

    flash(f"'{book['title']}' checked out to {member['first_name']} {member['last_name']}. Due: {due.strftime('%B %d, %Y')}.", "success")
    return redirect(url_for("library"))


@app.route("/library/return", methods=["POST"])
def library_return():
    """Return a checked-out book."""
    member_id_str = request.form.get("member_id", "").strip()
    book_id = request.form.get("book_id", "")

    db = get_db()
    member = db.execute(
        "SELECT * FROM members WHERE sakala_id=? OR id=?",
        (member_id_str, member_id_str)
    ).fetchone()
    if not member:
        flash("Member not found.", "error")
        db.close()
        return redirect(url_for("library"))

    checkout = db.execute("""
        SELECT * FROM checkouts
        WHERE member_id=? AND book_id=? AND return_date IS NULL
    """, (member["id"], book_id)).fetchone()
    if not checkout:
        flash("No active checkout found for this book and member.", "error")
        db.close()
        return redirect(url_for("library"))

    now = datetime.now().isoformat()
    db.execute("UPDATE checkouts SET return_date=? WHERE id=?", (now, checkout["id"]))
    db.execute("UPDATE books SET status='available' WHERE id=?", (book_id,))
    db.commit()
    db.close()

    flash("Book returned successfully.", "success")
    return redirect(url_for("library"))


# ---------------------------------------------------------------------------
# Routes — Merchants
# ---------------------------------------------------------------------------

@app.route("/merchants")
def merchants():
    """List all registered merchants."""
    db = get_db()
    merchants = db.execute(
        "SELECT * FROM merchants ORDER BY registered_date DESC"
    ).fetchall()
    db.close()
    return render_template("merchants.html", merchants=merchants)


@app.route("/merchants/register", methods=["GET"])
def merchant_register_form():
    """Show merchant registration form."""
    return render_template("merchant_register.html")


@app.route("/merchants/register", methods=["POST"])
def merchant_register():
    """Register a new merchant."""
    business_name = request.form.get("business_name", "").strip()
    owner_name = request.form.get("owner_name", "").strip()
    address = request.form.get("address", "").strip()
    phone = request.form.get("phone", "").strip()
    category = request.form.get("category", "other")

    if not business_name or not owner_name:
        flash("Business name and owner name are required.", "error")
        return redirect(url_for("merchant_register_form"))

    db = get_db()
    db.execute("""
        INSERT INTO merchants
            (business_name, owner_name, address, phone, category, registered_date, status)
        VALUES (?, ?, ?, ?, ?, ?, 'pending')
    """, (business_name, owner_name, address, phone, category,
          datetime.now().isoformat()))
    db.commit()
    db.close()

    flash(f"Merchant '{business_name}' registered. Pending approval.", "success")
    return redirect(url_for("merchants"))


# ---------------------------------------------------------------------------
# Routes — API (JSON endpoints)
# ---------------------------------------------------------------------------

@app.route("/api/stats")
def api_stats():
    """JSON stats for transparency dashboard."""
    db = get_db()
    stats = {
        "total_members": db.execute("SELECT COUNT(*) FROM members").fetchone()[0],
        "active_cards": db.execute(
            "SELECT COUNT(*) FROM members WHERE card_status='active'"
        ).fetchone()[0],
        "total_books": db.execute("SELECT COUNT(*) FROM books").fetchone()[0],
        "books_checked_out": db.execute(
            "SELECT COUNT(*) FROM books WHERE status='checked_out'"
        ).fetchone()[0],
        "total_merchants": db.execute("SELECT COUNT(*) FROM merchants").fetchone()[0],
        "active_merchants": db.execute(
            "SELECT COUNT(*) FROM merchants WHERE status='active'"
        ).fetchone()[0],
        "total_transactions": db.execute(
            "SELECT COUNT(*) FROM transactions"
        ).fetchone()[0],
        "timestamp": datetime.now().isoformat(),
    }
    db.close()
    return jsonify(stats)


@app.route("/api/member/<sakala_id>")
def api_member(sakala_id):
    """JSON member data for card verification / NFC tap."""
    db = get_db()
    member = db.execute(
        "SELECT * FROM members WHERE sakala_id=?", (sakala_id,)
    ).fetchone()
    if not member:
        return jsonify({"error": "Member not found"}), 404

    data = {
        "sakala_id": member["sakala_id"],
        "first_name": member["first_name"],
        "last_name": member["last_name"],
        "card_status": member["card_status"],
        "enrolled_date": member["enrolled_date"],
        "verified": verify_sakala_id(member["sakala_id"]),
    }
    db.close()
    return jsonify(data)


# ---------------------------------------------------------------------------
# Static file serving for photos
# ---------------------------------------------------------------------------

@app.route("/photos/<filename>")
def serve_photo(filename):
    """Serve member photos."""
    return send_from_directory(PHOTO_DIR, filename)


# ---------------------------------------------------------------------------
# Initialize and run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    init_db()
    print("[SAKALA Hub] Starting on http://localhost:5000")
    print("[SAKALA Hub] Press Ctrl+C to stop.")
    app.run(host="0.0.0.0", port=5000, debug=True)
