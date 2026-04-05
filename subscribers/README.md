# SAKALA Harvest Box — Subscriber Management System

Subscriber portal, franchise payroll calculator, and backend management for the Bwat Rekolt (Harvest Box) cooperative subscription box.

**Ground truth:** 10 active sites, 160 youth, 7 departments. This is operational, not a pilot.

---

## Components

### 1. `subscriber_portal.html` — Frontend (GitHub Pages ready)

Self-contained single-page app. No build tools, no CDN dependencies except Google Fonts. Works on mobile.

**Sections:**
- Hero with live stats (10 sites, 160 youth, 7 departments)
- How It Works (4-step flow)
- The Split visualization (animated bars showing where $90 goes)
- Subscribe form (name, email, address, franchise site selection)
- Dashboard (lookup by email: status, contribution history, youth sponsor, next box contents)

**Data storage:** localStorage (frontend-only demo). Production will connect to `subscription_manager.py` backend via API.

**Deploy:** Drop into any static hosting (GitHub Pages, Netlify, etc.). No build step.

### 2. `payroll.py` — Franchise Payroll Calculator

Calculates youth pay based on franchise revenue share model.

```bash
# Install dependencies
pip install tabulate

# Generate sample data first
python franchise_data.py --export all

# Single site payroll
python payroll.py --site 0 --period 2026-Q2

# All active sites
python payroll.py --all --period 2026-Q2

# Export for manual processing
python payroll.py --all --period 2026-Q2 --export csv

# Export for Mannitoks batch payout API
python payroll.py --all --period 2026-Q2 --export json --output payroll_Q2.json

# Include inactive sites
python payroll.py --all --period 2026-Q2 --include-inactive
```

**Pay model:**
- 70% of site quarterly revenue goes to franchise operations pool
- Pool split pro-rata by hours worked
- Minimum floor: 7,500 HTG/quarter (2,500 HTG/month, ~$18 USD)

**Outputs:**
- Terminal table (pretty-printed with tabulate)
- CSV export (for manual review/processing)
- JSON batch (Mannitoks API format with wallet addresses)

### 3. `franchise_data.py` — Sample Data Generator

Generates realistic data for all 25 sites and 310 youth.

```bash
# Print summary table
python franchise_data.py

# Export to JSON
python franchise_data.py --export sites    # sites.json
python franchise_data.py --export youth    # youth.json
python franchise_data.py --export all      # both + franchise_data.json
```

**Data includes:**
- 10 active sites (from Dan's April 2 operations data)
- 15 inactive/reactivatable sites
- 310 youth with Haitian names, ages 16-24, roles, wallet addresses
- Revenue estimates scaled by site maturity

### 4. `subscription_manager.py` — Backend (SQLite)

Full subscriber lifecycle management.

```bash
# Initialize database
python subscription_manager.py init

# Seed with sample data (10 diaspora subscribers + 160 youth sponsors)
python subscription_manager.py seed

# Add a subscriber
python subscription_manager.py add --name "Marie Joseph" --email "marie@example.com" --site 0

# Look up subscriber
python subscription_manager.py lookup --email "marie@example.com"

# Generate quarterly box manifest
python subscription_manager.py manifest --quarter 2026-Q2

# Impact report
python subscription_manager.py impact --email "marie@example.com"

# Cancel
python subscription_manager.py cancel --email "marie@example.com"

# Overall stats
python subscription_manager.py stats
```

**Database tables:**
- `subscribers` — member records, payment tracking, micro-equity
- `boxes` — quarterly box shipments with contents and tracking
- `youth_sponsors` — youth profiles auto-assigned to subscribers

---

## Architecture

```
subscriber_portal.html  ──(future API)──>  subscription_manager.py
        |                                        |
   localStorage                              SQLite DB
   (demo mode)                           (sakala_subscribers.db)
                                                 |
                                          franchise_data.py
                                           (sites + youth)
                                                 |
                                            payroll.py
                                         (pay calculation)
                                                 |
                                     CSV / JSON batch export
                                                 |
                                      Mannitoks batch payout API
```

### Connecting Portal to Backend (Production)

The portal currently uses localStorage for demo purposes. To connect to the backend:

1. Wrap `subscription_manager.py` in a Flask/FastAPI server
2. Replace localStorage calls with fetch() to API endpoints
3. Add Stripe/Mannitoks webhook for payment confirmation
4. Deploy backend on Railway/Render, frontend on GitHub Pages

### Connecting Payroll to Mannitoks

The JSON export from `payroll.py` is formatted for the Mannitoks batch payout API:

```json
{
    "batch_id": "SAKALA-2026-Q2-160",
    "period": "2026-Q2",
    "total_htg": 1234567,
    "payouts": [
        {
            "wallet": "MNT-123456",
            "amount_htg": 8500,
            "reference": "SAKALA-2026-Q2-Y0001",
            "name": "Emmanuel Joseph",
            "site": "SAKALA HQ"
        }
    ]
}
```

---

## Quick Start

```bash
cd sakala_subscribers/
pip install tabulate

# Generate data
python franchise_data.py --export all

# Initialize subscriber DB with sample data
python subscription_manager.py seed

# Run payroll
python payroll.py --all --period 2026-Q2

# Open portal
# (just open subscriber_portal.html in a browser)
```

---

*SAKALA Cooperative. Extraction-proof by design. Cooperative-owned from Day 1.*
