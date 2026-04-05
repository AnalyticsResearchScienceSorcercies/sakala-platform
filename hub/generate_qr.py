"""
SAKALA Hub — Merchant QR Code Generator
Generates printable QR code images for merchant payment endpoints.

Usage:
    python generate_qr.py <merchant_id>
    python generate_qr.py --all
"""

import sys
import os
import qrcode
from models import get_db

QR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "qr_codes")
os.makedirs(QR_DIR, exist_ok=True)

# Base URL for the Mannitoks payment endpoint (placeholder)
PAYMENT_BASE_URL = "http://localhost:5000/api/pay"


def generate_merchant_qr(merchant_id):
    """Generate a QR code for a single merchant."""
    db = get_db()
    merchant = db.execute(
        "SELECT * FROM merchants WHERE id=?", (merchant_id,)
    ).fetchone()

    if not merchant:
        print(f"[ERROR] Merchant #{merchant_id} not found.")
        db.close()
        return None

    # QR data: JSON payload with merchant info and payment endpoint
    qr_data = (
        f'{{"merchant_id": {merchant["id"]}, '
        f'"business": "{merchant["business_name"]}", '
        f'"endpoint": "{PAYMENT_BASE_URL}/{merchant["id"]}"}}'
    )

    # Generate QR image
    qr = qrcode.QRCode(
        version=2,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(qr_data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#1a2332", back_color="white")

    filename = f"merchant_{merchant_id}.png"
    filepath = os.path.join(QR_DIR, filename)
    img.save(filepath)

    # Update merchant record with QR path
    db.execute(
        "UPDATE merchants SET qr_code=? WHERE id=?",
        (f"static/qr_codes/{filename}", merchant_id)
    )
    db.commit()
    db.close()

    print(f"[OK] QR code saved: {filepath}")
    print(f"     Business: {merchant['business_name']}")
    return filepath


def generate_all():
    """Generate QR codes for all merchants."""
    db = get_db()
    merchants = db.execute("SELECT id, business_name FROM merchants").fetchall()
    db.close()

    if not merchants:
        print("[INFO] No merchants registered yet.")
        return

    print(f"[INFO] Generating QR codes for {len(merchants)} merchants...")
    for m in merchants:
        generate_merchant_qr(m["id"])
    print("[DONE]")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python generate_qr.py <merchant_id>")
        print("       python generate_qr.py --all")
        sys.exit(1)

    arg = sys.argv[1]
    if arg == "--all":
        generate_all()
    else:
        try:
            generate_merchant_qr(int(arg))
        except ValueError:
            print(f"[ERROR] Invalid merchant ID: {arg}")
            sys.exit(1)
