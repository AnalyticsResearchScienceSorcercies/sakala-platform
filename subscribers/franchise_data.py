"""
franchise_data.py — SAKALA Harvest Box franchise data generator

Generates realistic sample data for 25 sites across 7 departments
with 310 youth workers and Haitian names.

Ground truth: 10 active sites (160 youth), 15 inactive/reactivating (150 youth).
Data from Daniel Tillias, April 2, 2026.

Usage:
    python franchise_data.py                    # Print summary
    python franchise_data.py --export sites     # Export sites JSON
    python franchise_data.py --export youth     # Export youth JSON
    python franchise_data.py --export all       # Export everything
"""

import json
import random
import sys
from pathlib import Path
from typing import Any

# ── Real site data from Dan (April 2, 2026) ────────────────────────────

ACTIVE_SITES: list[dict[str, Any]] = [
    {"name": "SAKALA HQ",           "commune": "Cité Soleil",             "department": "Ouest",      "youth_count": 25, "status": "active", "maturity": 5},
    {"name": "Sarthe",              "commune": "Cité Soleil",             "department": "Ouest",      "youth_count": 10, "status": "active", "maturity": 3},
    {"name": "SONJE AYITI",         "commune": "Limonade",               "department": "Nord-Est",   "youth_count": 30, "status": "active", "maturity": 4},
    {"name": "Bois de Lance",       "commune": "Limonade",               "department": "Nord-Est",   "youth_count": 10, "status": "active", "maturity": 3},
    {"name": "Grand Bassin",        "commune": "Grand Bassin",           "department": "Centre",     "youth_count": 15, "status": "active", "maturity": 4},
    {"name": "Quartier-Morin",      "commune": "Quartier-Morin",         "department": "Nord",       "youth_count": 20, "status": "active", "maturity": 4},
    {"name": "Fedanoir",            "commune": "Milot",                  "department": "Nord",       "youth_count": 10, "status": "active", "maturity": 3},
    {"name": "Bonamy",              "commune": "Grande Rivière du Nord",  "department": "Nord",       "youth_count": 20, "status": "active", "maturity": 4},
    {"name": "OZONE",               "commune": "Plaine du Nord",          "department": "Nord",       "youth_count": 10, "status": "active", "maturity": 3},
    {"name": "Pestel",              "commune": "Pestel",                 "department": "Grand'Anse", "youth_count": 10, "status": "active", "maturity": 2},
]

INACTIVE_SITES: list[dict[str, Any]] = [
    {"name": "Lafond",              "commune": "Jacmel",                 "department": "Sud-Est",    "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Marigot",             "commune": "Marigot",                "department": "Sud-Est",    "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Miragoâne",           "commune": "Miragoâne",              "department": "Nippes",     "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Anse-à-Veau",        "commune": "Anse-à-Veau",            "department": "Nippes",     "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Petit-Goâve",        "commune": "Petit-Goâve",            "department": "Ouest",      "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Léogâne",            "commune": "Léogâne",                "department": "Ouest",      "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Croix-des-Bouquets", "commune": "Croix-des-Bouquets",     "department": "Ouest",      "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Cabaret",             "commune": "Cabaret",                "department": "Ouest",      "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Gros-Morne",         "commune": "Gros-Morne",             "department": "Artibonite", "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Saint-Marc",          "commune": "Saint-Marc",             "department": "Artibonite", "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Gonaïves",           "commune": "Gonaïves",               "department": "Artibonite", "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Jérémie",            "commune": "Jérémie",                "department": "Grand'Anse", "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Port-de-Paix",       "commune": "Port-de-Paix",           "department": "Nord-Ouest", "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Hinche",              "commune": "Hinche",                 "department": "Centre",     "youth_count": 10, "status": "inactive", "maturity": 1},
    {"name": "Fort-Liberté",       "commune": "Fort-Liberté",           "department": "Nord-Est",   "youth_count": 10, "status": "inactive", "maturity": 1},
]

# ── Haitian names ───────────────────────────────────────────────────────

FIRST_NAMES_M: list[str] = [
    "Jean", "Pierre", "Jacques", "Emmanuel", "Samuel", "Woodley", "Dieulimène",
    "Frantz", "Ricardo", "Stanley", "Mackenson", "Widelson", "Roody", "Kervens",
    "Willy", "Darius", "Jude", "Réginald", "Luckner", "Edmond", "Nahoum",
    "Rodney", "Stéphane", "Darline", "Jhon", "Evens", "Joël", "Maxo",
    "Watson", "Wilson", "David", "Josué", "Patrick", "Carlo", "Herby",
    "Ralph", "Gaëtan", "Wilner", "Loudger", "Roodly", "Peterson", "Steevenson",
    "Moise", "Robenson", "Wandy", "Loubentz", "Kerline", "Michelet", "Duckens",
    "Fedner",
]

FIRST_NAMES_F: list[str] = [
    "Marie", "Rose", "Esther", "Fabiola", "Guerline", "Mirlande", "Natacha",
    "Islande", "Daphné", "Widline", "Lovelie", "Judeline", "Kétia", "Lovely",
    "Martine", "Gaëlle", "Sophonie", "Nephtalie", "Bernadette", "Clémence",
    "Myriam", "Ruth", "Phara", "Sabine", "Jocelyne", "Nadège", "Stéphanie",
    "Vanessa", "Cassandra", "Rosemonde", "Claudette", "Yolande", "Gisèle",
    "Pascale", "Chrystelle", "Anouchka", "Carline", "Dieumitha", "Widelène",
    "Béatrice",
]

LAST_NAMES: list[str] = [
    "Jean-Baptiste", "Pierre", "Joseph", "Louis", "Charles", "Fils-Aimé",
    "Saint-Fleur", "Étienne", "François", "Sylvain", "Noël", "Desrosiers",
    "Thermidor", "Toussaint", "Louissaint", "Prophète", "Innocent", "Romulus",
    "Clervaux", "Beauvais", "Dimanche", "Fleuridor", "Augustin", "Alcindor",
    "Saint-Juste", "Jean-Pierre", "Exantus", "Mérisier", "Cajuste", "Dorvil",
    "Germain", "Bien-Aimé", "Durosier", "Barthélemy", "Luxama", "Vilcéus",
    "Jean-Louis", "Jeanty", "Théodore", "Alexandre",
]

ROLES: list[str] = [
    "moringa_cultivator", "moringa_cultivator", "moringa_cultivator",  # weighted
    "nursery_manager", "harvest_processor", "packaging_specialist",
    "compost_technician", "irrigation_tech", "quality_inspector",
    "logistics_coordinator", "apprentice",
]

CROP_SPECIALTIES: list[str] = [
    "Moringa oleifera", "Moringa oleifera", "Moringa oleifera",  # weighted
    "Cassia (cinnamon)", "Piment bouk (Scotch bonnet)",
    "Mango (Francique)", "Cacao", "Vetiver", "Café (Blue Mountain variety)",
    "Sisal", "Aloe vera", "Konparèt herbs",
]


def generate_sites() -> list[dict[str, Any]]:
    """Generate all 25 franchise sites with IDs and revenue estimates."""
    sites = []
    for i, raw in enumerate(ACTIVE_SITES + INACTIVE_SITES):
        # Revenue scales with maturity (1-5) and youth count
        # Active sites generate real revenue; inactive produce minimal
        base_revenue_per_youth = 8_000 if raw["status"] == "active" else 500
        maturity_multiplier = raw["maturity"] / 5.0
        quarterly_revenue = int(
            raw["youth_count"] * base_revenue_per_youth * maturity_multiplier
            * random.uniform(0.85, 1.15)
        )

        sites.append({
            "site_id": i,
            "name": raw["name"],
            "commune": raw["commune"],
            "department": raw["department"],
            "youth_count": raw["youth_count"],
            "status": raw["status"],
            "maturity_level": raw["maturity"],
            "quarterly_revenue_htg": quarterly_revenue,
            "moringa_producing": raw["status"] == "active" and raw["maturity"] >= 2,
        })
    return sites


def generate_youth(sites: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Generate 310 youth workers distributed across sites."""
    random.seed(42)  # reproducible
    youth = []
    youth_id = 0

    for site in sites:
        for _ in range(site["youth_count"]):
            is_female = random.random() < 0.45
            first = random.choice(FIRST_NAMES_F if is_female else FIRST_NAMES_M)
            last = random.choice(LAST_NAMES)
            age = random.randint(16, 24)
            role = random.choice(ROLES)

            # Hours worked: active sites have real hours, inactive minimal
            if site["status"] == "active":
                hours = random.randint(80, 200)  # per quarter
            else:
                hours = random.randint(0, 20)

            # Generate a placeholder wallet address (Mannitoks-style)
            wallet = f"MNT-{random.randint(100000, 999999):06d}"

            youth.append({
                "youth_id": youth_id,
                "name": f"{first} {last}",
                "age": age,
                "sex": "F" if is_female else "M",
                "site_id": site["site_id"],
                "site_name": site["name"],
                "role": role,
                "crop_specialty": random.choice(CROP_SPECIALTIES),
                "hours_worked": hours,
                "wallet_address": wallet,
                "start_date": f"202{random.randint(3, 5)}-{random.randint(1, 12):02d}-01",
            })
            youth_id += 1

    return youth


def print_summary(sites: list[dict[str, Any]], youth: list[dict[str, Any]]) -> None:
    """Print a human-readable summary."""
    print("=" * 70)
    print("SAKALA HARVEST BOX — FRANCHISE DATA SUMMARY")
    print("=" * 70)

    active = [s for s in sites if s["status"] == "active"]
    inactive = [s for s in sites if s["status"] == "inactive"]

    print(f"\nTotal sites:    {len(sites)}")
    print(f"  Active:       {len(active)} ({sum(s['youth_count'] for s in active)} youth)")
    print(f"  Inactive:     {len(inactive)} ({sum(s['youth_count'] for s in inactive)} youth)")
    print(f"Total youth:    {len(youth)}")

    departments = sorted(set(s["department"] for s in sites))
    print(f"Departments:    {len(departments)} — {', '.join(departments)}")

    total_rev = sum(s["quarterly_revenue_htg"] for s in active)
    print(f"\nQuarterly revenue (active): {total_rev:,} HTG (~${total_rev // 135:,} USD)")

    print(f"\n{'ID':>3}  {'Site':<25} {'Dept':<12} {'Youth':>5} {'Status':<8} {'Rev (HTG)':>12}")
    print("-" * 70)
    for s in sites:
        print(f"{s['site_id']:>3}  {s['name']:<25} {s['department']:<12} "
              f"{s['youth_count']:>5} {s['status']:<8} {s['quarterly_revenue_htg']:>12,}")


def export_json(data: Any, filename: str) -> None:
    """Export data to JSON file."""
    out_path = Path(__file__).parent / filename
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Exported: {out_path}")


def main() -> None:
    sites = generate_sites()
    youth = generate_youth(sites)

    if "--export" in sys.argv:
        idx = sys.argv.index("--export")
        target = sys.argv[idx + 1] if idx + 1 < len(sys.argv) else "all"

        if target in ("sites", "all"):
            export_json(sites, "sites.json")
        if target in ("youth", "all"):
            export_json(youth, "youth.json")
        if target == "all":
            export_json({"sites": sites, "youth": youth}, "franchise_data.json")
    else:
        print_summary(sites, youth)


if __name__ == "__main__":
    main()
