# SAKALA Platform

Full tech stack for the SAKALA x BARSS Relaunch cooperative franchise system.

## Modules

### `/treasury` — Community Wealth Fund (Blockchain)
- Safe 3-of-5 multisig + 0xSplits auto-split on Base chain
- USDC treasury with immutable 70/15/10/3/2 allocation
- Deploy scripts + real-time monitor
- `pip install -r requirements.txt`

### `/hub` — Site 0 Civic Hub App (Flask)
- Member enrollment with webcam photo capture
- Library management (checkout/return via NFC card)
- Merchant registry + QR code generator
- Runs offline on a laptop in Cité Soleil
- `pip install -r requirements.txt && python seed_library.py && python app.py`

### `/dashboard` — Public Transparency Dashboard
- Live fund flow visualization (dark mode)
- CSS-only donut chart, animated counters
- Subscriber impact tracker
- USAID vs SAKALA Phi comparison
- Zero dependencies. `python -m http.server 8000`

### `/subscribers` — Harvest Box Subscriptions + Payroll
- Subscriber portal (single-page HTML)
- Franchise payroll calculator (310 youth, 25 sites)
- Subscription lifecycle management (SQLite)
- Box manifest generator
- `pip install -r requirements.txt && python franchise_data.py`

## Architecture

```
Diaspora ($90/quarter)
    → Coinbase Commerce (1%)
    → Safe Multisig (3-of-5, free)
    → 0xSplits (auto-split, free)
        ├── 70% Franchise Ops → Mannitoks → Youth NFC Card
        ├── 15% Gold Reserve (PAXG)
        ├── 10% Equipment Fund
        ├── 3% Research (BARSS)
        └── 2% Administration
```

## Key Numbers
- 25 sites, 310 youth, 7 departments
- $3,600 per franchise unit, self-sustaining Month 5
- Phi = 0.002 (vs USAID Phi = 0.987)
- $15,000 builds a cashless economy for Cité Soleil

## Built by
- **BARSS LLC** (Wesley Bertil) — Research + Technology
- **SAKALA** (Daniel Tillias) — Ground Operations
- **Mannitoks** (Chris Chérubin) — Fintech Infrastructure
