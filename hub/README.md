# SAKALA Hub - Site 0 Management System

Member enrollment, library management, and merchant registry for SAKALA cooperative operations. Designed to run offline on a laptop at Site 0 (Cite Soleil).

## Setup

```bash
cd sakala_hub
pip install -r requirements.txt
python seed_library.py   # Seeds 50 books into the library
python app.py            # Starts the server
```

Open **http://localhost:5000** in your browser.

## Features

- **Member Enrollment** - Register members with photo capture (webcam), generate SAKALA ID cards with QR codes
- **Library Management** - Book catalog, checkout/return tracking, 2-week loan periods, search and filter by language/status
- **Merchant Registry** - Register local businesses, generate payment QR codes, track NFC reader assignments
- **Dashboard** - Real-time stats, recent activity feed
- **API Endpoints** - JSON stats (`/api/stats`) and member verification (`/api/member/<id>`) for NFC card taps
- **Card Printing** - Print-ready member cards (CR80 format) with QR codes

## SAKALA ID Format

`SAK-XXXXX-XXXX` where the last 4 digits are a checksum of the first 5, enabling offline verification.

## Offline Operation

Everything runs locally. No CDN dependencies. No internet required. The SQLite database (`sakala.db`) stores all data. Back it up regularly.

## File Structure

```
sakala_hub/
  app.py              - Flask application (all routes)
  models.py           - Database schema and init
  seed_library.py     - Seed 50 books into library
  generate_qr.py      - Generate merchant QR code PNGs
  requirements.txt    - Python dependencies
  sakala.db           - SQLite database (auto-created)
  photos/             - Member photos
  templates/          - HTML templates (Jinja2)
  static/
    style.css         - SAKALA brand stylesheet
    enrollment.js     - Webcam capture logic
    qr.min.js         - QR code generator (bundled)
    qr_codes/         - Generated merchant QR images
```

## Generating Merchant QR Codes

```bash
python generate_qr.py 1        # Single merchant
python generate_qr.py --all    # All merchants
```

QR codes are saved as PNGs in `static/qr_codes/` for printing.
