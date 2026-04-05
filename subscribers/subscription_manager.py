"""
subscription_manager.py — SAKALA Harvest Box backend subscription management

SQLite-backed subscriber database with CRUD operations, auto-assignment
of youth sponsors, micro-equity tracking, and quarterly box manifests.

Usage:
    python subscription_manager.py init                          # Create/reset database
    python subscription_manager.py add --name "..." --email "..."  # Add subscriber
    python subscription_manager.py lookup --email "..."          # Lookup by email
    python subscription_manager.py cancel --email "..."          # Cancel subscription
    python subscription_manager.py manifest --quarter 2026-Q2    # Generate box manifest
    python subscription_manager.py impact --email "..."          # Impact report
    python subscription_manager.py stats                         # Overall statistics
    python subscription_manager.py seed                          # Seed with sample data
"""

import argparse
import json
import random
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Optional

DB_PATH = Path(__file__).parent / "sakala_subscribers.db"
QUARTERLY_PRICE_USD = 90.00
MICRO_EQUITY_RATE = 0.05  # 5% of subscription goes to member micro-equity

# ── Products that can appear in harvest boxes ───────────────────────────

BOX_PRODUCTS: list[dict[str, str]] = [
    {"name": "Moringa Leaf Powder",    "weight": "200g",  "origin": "SAKALA HQ, Cité Soleil"},
    {"name": "Moringa Seed Oil",       "weight": "100ml", "origin": "Quartier-Morin, Nord"},
    {"name": "Moringa Tea Blend",      "weight": "50g",   "origin": "SONJE AYITI, Limonade"},
    {"name": "Scotch Bonnet Hot Sauce","weight": "150ml", "origin": "Bonamy, Grande Rivière du Nord"},
    {"name": "Haitian Cinnamon Sticks","weight": "30g",   "origin": "Grand Bassin, Centre"},
    {"name": "Raw Cacao Nibs",         "weight": "150g",  "origin": "Pestel, Grand'Anse"},
    {"name": "Vetiver Essential Oil",  "weight": "15ml",  "origin": "OZONE, Plaine du Nord"},
    {"name": "Haitian Coffee (ground)","weight": "250g",  "origin": "Fedanoir, Milot"},
    {"name": "Konparèt Herb Bundle",   "weight": "25g",   "origin": "Bois de Lance, Limonade"},
    {"name": "Aloe Vera Gel",          "weight": "100ml", "origin": "Sarthe, Cité Soleil"},
    {"name": "Dried Mango Slices",     "weight": "100g",  "origin": "Quartier-Morin, Nord"},
    {"name": "Moringa Capsules",       "weight": "60ct",  "origin": "SAKALA HQ, Cité Soleil"},
]


def get_db(db_path: Path = DB_PATH) -> sqlite3.Connection:
    """Get a database connection with row factory."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(db_path: Path = DB_PATH) -> None:
    """Create all tables."""
    conn = get_db(db_path)
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS subscribers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT,
            address TEXT,
            city TEXT,
            state TEXT,
            zip TEXT,
            payment_method TEXT DEFAULT 'pending',
            stripe_customer_id TEXT,
            franchise_site INTEGER,
            youth_sponsor_id INTEGER,
            start_date TEXT NOT NULL,
            status TEXT DEFAULT 'active' CHECK(status IN ('active','paused','cancelled')),
            total_contributed REAL DEFAULT 0.0,
            micro_equity REAL DEFAULT 0.0,
            created_at TEXT DEFAULT (datetime('now')),
            updated_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (youth_sponsor_id) REFERENCES youth_sponsors(id)
        );

        CREATE TABLE IF NOT EXISTS boxes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subscriber_id INTEGER NOT NULL,
            quarter TEXT NOT NULL,
            ship_date TEXT,
            tracking TEXT,
            contents TEXT,  -- JSON array of products
            status TEXT DEFAULT 'pending' CHECK(status IN ('pending','packed','shipped','delivered')),
            created_at TEXT DEFAULT (datetime('now')),
            FOREIGN KEY (subscriber_id) REFERENCES subscribers(id)
        );

        CREATE TABLE IF NOT EXISTS youth_sponsors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            age INTEGER,
            site_id INTEGER,
            site_name TEXT,
            photo_path TEXT,
            crop_specialty TEXT,
            start_date TEXT,
            subscriber_count INTEGER DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_subscribers_email ON subscribers(email);
        CREATE INDEX IF NOT EXISTS idx_subscribers_status ON subscribers(status);
        CREATE INDEX IF NOT EXISTS idx_boxes_subscriber ON boxes(subscriber_id);
        CREATE INDEX IF NOT EXISTS idx_boxes_quarter ON boxes(quarter);
        CREATE INDEX IF NOT EXISTS idx_youth_site ON youth_sponsors(site_id);
    """)
    conn.commit()
    conn.close()
    print(f"Database initialized: {db_path}")


def seed_youth_sponsors(db_path: Path = DB_PATH) -> None:
    """Populate youth_sponsors table from franchise_data."""
    data_path = Path(__file__).parent / "youth.json"
    if not data_path.exists():
        print("youth.json not found. Run: python franchise_data.py --export youth")
        return

    with open(data_path, encoding="utf-8") as f:
        youth = json.load(f)

    conn = get_db(db_path)

    # Only seed active-site youth (site_id 0-9)
    active_youth = [y for y in youth if y["site_id"] <= 9]

    conn.execute("DELETE FROM youth_sponsors")
    for y in active_youth:
        conn.execute("""
            INSERT INTO youth_sponsors (id, name, age, site_id, site_name,
                                        photo_path, crop_specialty, start_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            y["youth_id"], y["name"], y["age"], y["site_id"], y["site_name"],
            f"photos/youth_{y['youth_id']:04d}.jpg",  # placeholder
            y["crop_specialty"], y["start_date"],
        ))

    conn.commit()
    count = conn.execute("SELECT COUNT(*) FROM youth_sponsors").fetchone()[0]
    conn.close()
    print(f"Seeded {count} youth sponsors (active sites only)")


def auto_assign_youth(conn: sqlite3.Connection, franchise_site: Optional[int] = None) -> Optional[int]:
    """
    Auto-assign a youth sponsor to a new subscriber.
    Picks the youth with fewest current subscribers at the given site
    (or any site if none specified).
    """
    if franchise_site is not None:
        row = conn.execute("""
            SELECT id FROM youth_sponsors
            WHERE site_id = ?
            ORDER BY subscriber_count ASC, RANDOM()
            LIMIT 1
        """, (franchise_site,)).fetchone()
    else:
        row = conn.execute("""
            SELECT id FROM youth_sponsors
            ORDER BY subscriber_count ASC, RANDOM()
            LIMIT 1
        """).fetchone()

    if row:
        youth_id = row["id"]
        conn.execute(
            "UPDATE youth_sponsors SET subscriber_count = subscriber_count + 1 WHERE id = ?",
            (youth_id,)
        )
        return youth_id
    return None


def add_subscriber(
    name: str,
    email: str,
    phone: str = "",
    address: str = "",
    city: str = "",
    state: str = "",
    zip_code: str = "",
    franchise_site: Optional[int] = None,
    db_path: Path = DB_PATH,
) -> dict[str, Any]:
    """Create a new subscriber. Auto-assigns youth sponsor."""
    conn = get_db(db_path)

    # Check duplicate
    existing = conn.execute("SELECT id FROM subscribers WHERE email = ?", (email,)).fetchone()
    if existing:
        conn.close()
        raise ValueError(f"Subscriber already exists with email: {email}")

    # Auto-assign site if not specified (round-robin across active sites)
    if franchise_site is None:
        row = conn.execute("""
            SELECT franchise_site, COUNT(*) as cnt FROM subscribers
            WHERE status = 'active'
            GROUP BY franchise_site
            ORDER BY cnt ASC
            LIMIT 1
        """).fetchone()
        franchise_site = row["franchise_site"] if row else 0

    youth_id = auto_assign_youth(conn, franchise_site)

    conn.execute("""
        INSERT INTO subscribers (name, email, phone, address, city, state, zip,
                                  franchise_site, youth_sponsor_id, start_date,
                                  total_contributed, micro_equity)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        name, email, phone, address, city, state, zip_code,
        franchise_site, youth_id, date.today().isoformat(),
        QUARTERLY_PRICE_USD, QUARTERLY_PRICE_USD * MICRO_EQUITY_RATE,
    ))
    conn.commit()

    sub = conn.execute("SELECT * FROM subscribers WHERE email = ?", (email,)).fetchone()
    youth = None
    if youth_id:
        youth = conn.execute("SELECT * FROM youth_sponsors WHERE id = ?", (youth_id,)).fetchone()

    conn.close()

    result = dict(sub)
    if youth:
        result["youth_sponsor_name"] = youth["name"]
        result["youth_sponsor_crop"] = youth["crop_specialty"]
        result["youth_sponsor_site"] = youth["site_name"]

    print(f"\nSubscriber created: {name} <{email}>")
    print(f"  Franchise site: {franchise_site}")
    if youth:
        print(f"  Youth sponsor:  {youth['name']} ({youth['crop_specialty']})")
    print(f"  Micro-equity:   ${QUARTERLY_PRICE_USD * MICRO_EQUITY_RATE:.2f}")
    print(f"  Status:         active")

    return result


def lookup_subscriber(email: str, db_path: Path = DB_PATH) -> Optional[dict[str, Any]]:
    """Look up subscriber by email."""
    conn = get_db(db_path)
    sub = conn.execute("SELECT * FROM subscribers WHERE email = ?", (email,)).fetchone()

    if not sub:
        conn.close()
        print(f"No subscriber found with email: {email}")
        return None

    result = dict(sub)

    # Get youth sponsor info
    if sub["youth_sponsor_id"]:
        youth = conn.execute(
            "SELECT * FROM youth_sponsors WHERE id = ?",
            (sub["youth_sponsor_id"],)
        ).fetchone()
        if youth:
            result["youth_sponsor_name"] = youth["name"]
            result["youth_sponsor_crop"] = youth["crop_specialty"]
            result["youth_sponsor_site"] = youth["site_name"]
            result["youth_sponsor_age"] = youth["age"]

    # Get box history
    boxes = conn.execute(
        "SELECT * FROM boxes WHERE subscriber_id = ? ORDER BY quarter DESC",
        (sub["id"],)
    ).fetchall()
    result["boxes"] = [dict(b) for b in boxes]
    result["quarters_active"] = len(set(b["quarter"] for b in boxes)) if boxes else 1

    conn.close()

    print(f"\n{'=' * 50}")
    print(f"  SUBSCRIBER: {sub['name']}")
    print(f"{'=' * 50}")
    print(f"  Email:           {sub['email']}")
    print(f"  Status:          {sub['status']}")
    print(f"  Since:           {sub['start_date']}")
    print(f"  Total paid:      ${sub['total_contributed']:.2f}")
    print(f"  Micro-equity:    ${sub['micro_equity']:.2f}")
    print(f"  Franchise site:  {sub['franchise_site']}")
    if "youth_sponsor_name" in result:
        print(f"  Youth sponsor:   {result['youth_sponsor_name']} (age {result.get('youth_sponsor_age', '?')})")
        print(f"    Specialty:     {result['youth_sponsor_crop']}")
        print(f"    Site:          {result['youth_sponsor_site']}")
    print(f"  Boxes received:  {len(boxes)}")

    return result


def cancel_subscriber(email: str, db_path: Path = DB_PATH) -> bool:
    """Cancel a subscription."""
    conn = get_db(db_path)
    result = conn.execute(
        "UPDATE subscribers SET status = 'cancelled', updated_at = datetime('now') WHERE email = ? AND status = 'active'",
        (email,)
    )
    conn.commit()
    conn.close()

    if result.rowcount > 0:
        print(f"Subscription cancelled: {email}")
        return True
    else:
        print(f"No active subscription found for: {email}")
        return False


def record_payment(email: str, amount: float = QUARTERLY_PRICE_USD, db_path: Path = DB_PATH) -> None:
    """Record a quarterly payment and update micro-equity."""
    conn = get_db(db_path)
    conn.execute("""
        UPDATE subscribers
        SET total_contributed = total_contributed + ?,
            micro_equity = micro_equity + ?,
            updated_at = datetime('now')
        WHERE email = ? AND status = 'active'
    """, (amount, amount * MICRO_EQUITY_RATE, email))
    conn.commit()
    conn.close()


def generate_box_contents() -> list[dict[str, str]]:
    """Select 5-7 products for a harvest box."""
    count = random.randint(5, 7)
    # Always include moringa powder (flagship)
    selected = [BOX_PRODUCTS[0]]
    remaining = BOX_PRODUCTS[1:]
    selected.extend(random.sample(remaining, min(count - 1, len(remaining))))
    return selected


def generate_manifest(quarter: str, db_path: Path = DB_PATH) -> list[dict[str, Any]]:
    """Generate quarterly box manifest for all active subscribers."""
    conn = get_db(db_path)
    subscribers = conn.execute(
        "SELECT * FROM subscribers WHERE status = 'active'"
    ).fetchall()

    if not subscribers:
        print("No active subscribers.")
        conn.close()
        return []

    # Calculate ship date (15th of quarter's first month)
    year = int(quarter.split("-")[0])
    q = int(quarter.split("-Q")[1])
    month = {1: 1, 2: 4, 3: 7, 4: 10}[q]
    ship_date = date(year, month, 15).isoformat()

    manifests = []
    for sub in subscribers:
        contents = generate_box_contents()

        conn.execute("""
            INSERT INTO boxes (subscriber_id, quarter, ship_date, contents, status)
            VALUES (?, ?, ?, ?, 'pending')
        """, (sub["id"], quarter, ship_date, json.dumps(contents)))

        manifests.append({
            "subscriber_id": sub["id"],
            "name": sub["name"],
            "email": sub["email"],
            "address": f"{sub['address']}, {sub['city']}, {sub['state']} {sub['zip']}",
            "ship_date": ship_date,
            "contents": contents,
        })

    conn.commit()
    conn.close()

    print(f"\nManifest generated for {quarter}: {len(manifests)} boxes")
    for m in manifests[:5]:  # show first 5
        print(f"  {m['name']} -- {len(m['contents'])} items -> {m['address']}")
    if len(manifests) > 5:
        print(f"  ... and {len(manifests) - 5} more")

    # Export manifest
    manifest_path = Path(__file__).parent / f"manifest_{quarter}.json"
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifests, f, indent=2, ensure_ascii=False)
    print(f"  Exported: {manifest_path}")

    return manifests


def impact_report(email: str, db_path: Path = DB_PATH) -> Optional[dict[str, Any]]:
    """Generate impact report for a subscriber."""
    sub_data = lookup_subscriber(email, db_path)
    if not sub_data:
        return None

    conn = get_db(db_path)
    boxes = conn.execute(
        "SELECT * FROM boxes WHERE subscriber_id = ? ORDER BY quarter",
        (sub_data["id"],)
    ).fetchall()
    conn.close()

    # Aggregate products received
    all_products: dict[str, int] = {}
    for box in boxes:
        if box["contents"]:
            contents = json.loads(box["contents"])
            for item in contents:
                name = item["name"]
                all_products[name] = all_products.get(name, 0) + 1

    total = sub_data["total_contributed"]

    print(f"\n{'=' * 50}")
    print(f"  IMPACT REPORT: {sub_data['name']}")
    print(f"{'=' * 50}")
    print(f"  Total invested:          ${total:.2f}")
    print(f"  Your micro-equity:       ${sub_data['micro_equity']:.2f}")
    print(f"  Quarters active:         {len(set(b['quarter'] for b in boxes)) if boxes else 1}")
    print(f"  Boxes received:          {len(boxes)}")
    print(f"\n  WHERE YOUR MONEY WENT:")
    print(f"    Youth wages (70%):     ${total * 0.70:.2f}")
    print(f"    Cooperative fund (15%): ${total * 0.15:.2f}")
    print(f"    Box fulfillment (15%): ${total * 0.15:.2f}")
    print(f"    Your equity (5%):      ${total * 0.05:.2f}")

    if all_products:
        print(f"\n  PRODUCTS RECEIVED:")
        for product, count in sorted(all_products.items(), key=lambda x: -x[1]):
            print(f"    {product}: {count}x")

    return {
        "subscriber": sub_data,
        "boxes": [dict(b) for b in boxes],
        "products": all_products,
        "impact_breakdown": {
            "youth_wages": round(total * 0.70, 2),
            "cooperative_fund": round(total * 0.15, 2),
            "box_fulfillment": round(total * 0.15, 2),
            "micro_equity": round(total * 0.05, 2),
        },
    }


def show_stats(db_path: Path = DB_PATH) -> None:
    """Show overall subscription statistics."""
    conn = get_db(db_path)

    total = conn.execute("SELECT COUNT(*) FROM subscribers").fetchone()[0]
    active = conn.execute("SELECT COUNT(*) FROM subscribers WHERE status='active'").fetchone()[0]
    cancelled = conn.execute("SELECT COUNT(*) FROM subscribers WHERE status='cancelled'").fetchone()[0]
    revenue = conn.execute("SELECT COALESCE(SUM(total_contributed), 0) FROM subscribers").fetchone()[0]
    equity = conn.execute("SELECT COALESCE(SUM(micro_equity), 0) FROM subscribers").fetchone()[0]
    boxes = conn.execute("SELECT COUNT(*) FROM boxes").fetchone()[0]
    youth = conn.execute("SELECT COUNT(*) FROM youth_sponsors").fetchone()[0]

    # Site distribution
    site_dist = conn.execute("""
        SELECT franchise_site, COUNT(*) as cnt
        FROM subscribers WHERE status='active'
        GROUP BY franchise_site ORDER BY cnt DESC
    """).fetchall()

    conn.close()

    print(f"\n{'=' * 50}")
    print(f"  SAKALA HARVEST BOX — STATISTICS")
    print(f"{'=' * 50}")
    print(f"  Total subscribers:   {total}")
    print(f"  Active:              {active}")
    print(f"  Cancelled:           {cancelled}")
    print(f"  Total revenue:       ${revenue:,.2f}")
    print(f"  Total micro-equity:  ${equity:,.2f}")
    print(f"  Boxes shipped:       {boxes}")
    print(f"  Youth sponsors:      {youth}")

    if site_dist:
        print(f"\n  SUBSCRIBERS BY SITE:")
        for row in site_dist:
            print(f"    Site {row['franchise_site']}: {row['cnt']} subscribers")


def seed_sample_data(db_path: Path = DB_PATH) -> None:
    """Seed database with sample subscribers for testing."""
    # First ensure youth sponsors exist
    seed_youth_sponsors(db_path)

    # Sample diaspora subscribers
    sample_subscribers = [
        ("Marie-Claire Théodore", "mclaire.theodore@gmail.com", "786-555-0101",
         "1247 NW 54th St", "Miami", "FL", "33142"),
        ("Jean-Robert Fils-Aimé", "jrfilsaime@yahoo.com", "718-555-0202",
         "892 Flatbush Ave Apt 3B", "Brooklyn", "NY", "11226"),
        ("Fabiola Desrosiers", "fab.desrosiers@outlook.com", "617-555-0303",
         "45 Blue Hill Ave", "Boston", "MA", "02119"),
        ("Stanley Augustin", "s.augustin@gmail.com", "954-555-0404",
         "3301 N University Dr", "Sunrise", "FL", "33351"),
        ("Guerline Saint-Fleur", "g.saintfleur@icloud.com", "301-555-0505",
         "8820 Piney Branch Rd", "Silver Spring", "MD", "20903"),
        ("Ricardo Jean-Baptiste", "rjb.haiti@gmail.com", "407-555-0606",
         "1205 S Semoran Blvd", "Orlando", "FL", "32807"),
        ("Natacha Prophète", "nprophete@gmail.com", "973-555-0707",
         "221 South Orange Ave", "Newark", "NJ", "07103"),
        ("Woodley Louissaint", "w.louissaint@hotmail.com", "770-555-0808",
         "2450 Wesley Chapel Rd", "Decatur", "GA", "30034"),
        ("Islande Clervaux", "i.clervaux@gmail.com", "561-555-0909",
         "4120 N Haverhill Rd", "West Palm Beach", "FL", "33417"),
        ("Darius Thermidor", "dthermidor@gmail.com", "514-555-1010",
         "4375 Rue Saint-Denis", "Montréal", "QC", "H2J 2L2"),
    ]

    for name, email, phone, addr, city, state, zipcode in sample_subscribers:
        try:
            add_subscriber(name, email, phone, addr, city, state, zipcode, db_path=db_path)
        except ValueError:
            print(f"  (skipped duplicate: {email})")

    print(f"\nSeeded {len(sample_subscribers)} sample subscribers")


def main() -> None:
    parser = argparse.ArgumentParser(description="SAKALA Harvest Box — Subscription Manager")
    subparsers = parser.add_subparsers(dest="command", help="Command to run")

    # init
    subparsers.add_parser("init", help="Initialize database")

    # seed
    subparsers.add_parser("seed", help="Seed sample data")

    # add
    add_p = subparsers.add_parser("add", help="Add subscriber")
    add_p.add_argument("--name", required=True)
    add_p.add_argument("--email", required=True)
    add_p.add_argument("--phone", default="")
    add_p.add_argument("--address", default="")
    add_p.add_argument("--city", default="")
    add_p.add_argument("--state", default="")
    add_p.add_argument("--zip", default="")
    add_p.add_argument("--site", type=int, default=None, help="Franchise site ID")

    # lookup
    lookup_p = subparsers.add_parser("lookup", help="Lookup subscriber by email")
    lookup_p.add_argument("--email", required=True)

    # cancel
    cancel_p = subparsers.add_parser("cancel", help="Cancel subscription")
    cancel_p.add_argument("--email", required=True)

    # manifest
    manifest_p = subparsers.add_parser("manifest", help="Generate quarterly manifest")
    manifest_p.add_argument("--quarter", required=True, help="e.g. 2026-Q2")

    # impact
    impact_p = subparsers.add_parser("impact", help="Generate impact report")
    impact_p.add_argument("--email", required=True)

    # stats
    subparsers.add_parser("stats", help="Show statistics")

    args = parser.parse_args()

    if args.command == "init":
        init_db()
    elif args.command == "seed":
        init_db()
        seed_sample_data()
    elif args.command == "add":
        add_subscriber(
            args.name, args.email, args.phone,
            args.address, args.city, args.state, args.zip,
            franchise_site=args.site,
        )
    elif args.command == "lookup":
        lookup_subscriber(args.email)
    elif args.command == "cancel":
        cancel_subscriber(args.email)
    elif args.command == "manifest":
        generate_manifest(args.quarter)
    elif args.command == "impact":
        impact_report(args.email)
    elif args.command == "stats":
        show_stats()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
