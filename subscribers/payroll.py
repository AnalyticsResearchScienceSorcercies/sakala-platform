"""
payroll.py — SAKALA Harvest Box franchise payroll calculator

Reads franchise + youth data, calculates pay per youth based on
revenue share model, and generates payout batches.

Pay model:
  - 70% of site quarterly revenue goes to franchise operations
  - Ops share split among youth pro-rata by hours worked
  - Minimum floor: 2,500 HTG/month = 7,500 HTG/quarter

Usage:
    python payroll.py --site 0 --period 2026-Q2
    python payroll.py --all --period 2026-Q2
    python payroll.py --all --period 2026-Q2 --export csv
    python payroll.py --all --period 2026-Q2 --export json --output payroll_Q2.json
"""

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

try:
    from tabulate import tabulate
    HAS_TABULATE = True
except ImportError:
    HAS_TABULATE = False

# ── Constants ───────────────────────────────────────────────────────────

FRANCHISE_OPS_SHARE = 0.70       # 70% of revenue to franchise operations
SAKALA_COOP_SHARE = 0.15         # 15% to cooperative fund (micro-equity)
HARVEST_BOX_SHARE = 0.15         # 15% to harvest box fulfillment
MIN_QUARTERLY_PAY_HTG = 7_500    # 2,500 HTG/month * 3
HTG_PER_USD = 135                # approximate exchange rate


def load_data(data_dir: Path) -> tuple[list[dict], list[dict]]:
    """Load sites and youth from JSON files. Generate if missing."""
    sites_path = data_dir / "sites.json"
    youth_path = data_dir / "youth.json"

    if not sites_path.exists() or not youth_path.exists():
        print("Data files not found. Generating from franchise_data.py...")
        from franchise_data import generate_sites, generate_youth, export_json
        sites = generate_sites()
        youth = generate_youth(sites)
        export_json(sites, "sites.json")
        export_json(youth, "youth.json")
    else:
        with open(sites_path, encoding="utf-8") as f:
            sites = json.load(f)
        with open(youth_path, encoding="utf-8") as f:
            youth = json.load(f)

    return sites, youth


def calculate_payroll(
    site: dict[str, Any],
    site_youth: list[dict[str, Any]],
    period: str,
) -> list[dict[str, Any]]:
    """
    Calculate pay for each youth at a site.

    Returns list of payout records.
    """
    revenue = site["quarterly_revenue_htg"]
    ops_pool = revenue * FRANCHISE_OPS_SHARE
    coop_pool = revenue * SAKALA_COOP_SHARE

    total_hours = sum(y["hours_worked"] for y in site_youth)
    if total_hours == 0:
        total_hours = 1  # avoid division by zero for inactive sites

    payouts: list[dict[str, Any]] = []

    for y in site_youth:
        # Pro-rata by hours
        if y["hours_worked"] > 0:
            raw_pay = ops_pool * (y["hours_worked"] / total_hours)
        else:
            raw_pay = 0.0

        # Apply minimum floor (only if they worked at all)
        if y["hours_worked"] > 0:
            pay_htg = max(raw_pay, MIN_QUARTERLY_PAY_HTG)
        else:
            pay_htg = 0.0

        # Micro-equity accrual: equal share of coop pool
        active_youth = sum(1 for yy in site_youth if yy["hours_worked"] > 0)
        micro_equity = coop_pool / active_youth if active_youth > 0 else 0.0

        payouts.append({
            "period": period,
            "site_id": site["site_id"],
            "site_name": site["name"],
            "department": site["department"],
            "youth_id": y["youth_id"],
            "name": y["name"],
            "role": y["role"],
            "hours_worked": y["hours_worked"],
            "total_site_hours": total_hours,
            "site_revenue_htg": revenue,
            "ops_pool_htg": round(ops_pool, 2),
            "raw_pay_htg": round(raw_pay, 2),
            "pay_htg": round(pay_htg, 2),
            "pay_usd": round(pay_htg / HTG_PER_USD, 2),
            "micro_equity_htg": round(micro_equity, 2),
            "wallet_address": y["wallet_address"],
            "floor_applied": pay_htg > raw_pay and y["hours_worked"] > 0,
        })

    return payouts


def print_payroll(payouts: list[dict[str, Any]], site_name: str) -> None:
    """Pretty-print payroll table to terminal."""
    if not payouts:
        print(f"  No payouts for {site_name}")
        return

    active = [p for p in payouts if p["pay_htg"] > 0]
    if not active:
        print(f"  {site_name}: No active youth this period")
        return

    period = active[0]["period"]
    revenue = active[0]["site_revenue_htg"]
    ops_pool = active[0]["ops_pool_htg"]

    print(f"\n{'=' * 80}")
    print(f"  SAKALA PAYROLL — {site_name.upper()} — {period}")
    print(f"  Revenue: {revenue:,.0f} HTG | Ops Pool (70%): {ops_pool:,.0f} HTG")
    print(f"{'=' * 80}")

    rows = []
    for p in active:
        rows.append([
            p["youth_id"],
            p["name"],
            p["role"],
            p["hours_worked"],
            f"{p['pay_htg']:,.0f}",
            f"${p['pay_usd']:.2f}",
            f"{p['micro_equity_htg']:,.0f}",
            p["wallet_address"],
            "*" if p["floor_applied"] else "",
        ])

    headers = ["ID", "Name", "Role", "Hours", "Pay (HTG)", "Pay (USD)",
               "Equity (HTG)", "Wallet", "Floor"]

    if HAS_TABULATE:
        print(tabulate(rows, headers=headers, tablefmt="simple"))
    else:
        # Fallback: manual formatting
        fmt = "{:<5} {:<25} {:<22} {:>5} {:>12} {:>10} {:>12} {:<14} {:<5}"
        print(fmt.format(*headers))
        print("-" * 115)
        for r in rows:
            print(fmt.format(*r))

    total_pay = sum(p["pay_htg"] for p in active)
    total_equity = sum(p["micro_equity_htg"] for p in active)
    print(f"\n  Total payout: {total_pay:,.0f} HTG (${total_pay / HTG_PER_USD:,.2f} USD)")
    print(f"  Total equity accrued: {total_equity:,.0f} HTG")
    if any(p["floor_applied"] for p in active):
        print(f"  * = minimum floor applied (7,500 HTG/quarter)")


def export_csv(payouts: list[dict[str, Any]], output_path: Path) -> None:
    """Export payroll to CSV."""
    if not payouts:
        print("No payouts to export.")
        return

    fieldnames = [
        "period", "site_id", "site_name", "department", "youth_id", "name",
        "role", "hours_worked", "pay_htg", "pay_usd", "micro_equity_htg",
        "wallet_address", "floor_applied",
    ]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(payouts)

    print(f"\nExported CSV: {output_path} ({len(payouts)} records)")


def export_json_batch(payouts: list[dict[str, Any]], output_path: Path) -> None:
    """Export payroll as JSON batch (Mannitoks API format)."""
    if not payouts:
        print("No payouts to export.")
        return

    # Mannitoks batch payout format
    batch = {
        "batch_id": f"SAKALA-{payouts[0]['period']}-{len(payouts):03d}",
        "period": payouts[0]["period"],
        "total_htg": sum(p["pay_htg"] for p in payouts if p["pay_htg"] > 0),
        "total_usd": sum(p["pay_usd"] for p in payouts if p["pay_usd"] > 0),
        "payout_count": sum(1 for p in payouts if p["pay_htg"] > 0),
        "payouts": [
            {
                "wallet": p["wallet_address"],
                "amount_htg": p["pay_htg"],
                "amount_usd": p["pay_usd"],
                "reference": f"SAKALA-{p['period']}-Y{p['youth_id']:04d}",
                "name": p["name"],
                "site": p["site_name"],
            }
            for p in payouts if p["pay_htg"] > 0
        ],
    }

    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(batch, f, indent=2, ensure_ascii=False)

    print(f"\nExported JSON batch: {output_path}")
    print(f"  Payouts: {batch['payout_count']}")
    print(f"  Total:   {batch['total_htg']:,.0f} HTG (${batch['total_usd']:,.2f} USD)")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="SAKALA Harvest Box — Franchise Payroll Calculator"
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--site", type=int, help="Calculate payroll for a specific site ID")
    group.add_argument("--all", action="store_true", help="Calculate payroll for all active sites")

    parser.add_argument("--period", required=True, help="Period label, e.g. 2026-Q2")
    parser.add_argument("--export", choices=["csv", "json"], help="Export format")
    parser.add_argument("--output", type=str, help="Output file path (default: auto-named)")
    parser.add_argument("--include-inactive", action="store_true",
                        help="Include inactive sites in --all calculation")

    args = parser.parse_args()

    data_dir = Path(__file__).parent
    sites, youth = load_data(data_dir)

    # Filter sites
    if args.all:
        if args.include_inactive:
            target_sites = sites
        else:
            target_sites = [s for s in sites if s["status"] == "active"]
    else:
        target_sites = [s for s in sites if s["site_id"] == args.site]
        if not target_sites:
            print(f"Error: Site ID {args.site} not found.")
            sys.exit(1)

    # Calculate payroll for each site
    all_payouts: list[dict[str, Any]] = []
    for site in target_sites:
        site_youth = [y for y in youth if y["site_id"] == site["site_id"]]
        payouts = calculate_payroll(site, site_youth, args.period)
        all_payouts.extend(payouts)

        if not args.export:
            print_payroll(payouts, site["name"])

    # Summary
    active_payouts = [p for p in all_payouts if p["pay_htg"] > 0]
    if not args.export and len(target_sites) > 1:
        print(f"\n{'=' * 80}")
        print(f"  GRAND TOTAL — {args.period}")
        print(f"{'=' * 80}")
        total_pay = sum(p["pay_htg"] for p in active_payouts)
        total_equity = sum(p["micro_equity_htg"] for p in active_payouts)
        print(f"  Sites:        {len(target_sites)}")
        print(f"  Youth paid:   {len(active_payouts)}")
        print(f"  Total payout: {total_pay:,.0f} HTG (${total_pay / HTG_PER_USD:,.2f} USD)")
        print(f"  Total equity: {total_equity:,.0f} HTG")
        floors = sum(1 for p in active_payouts if p["floor_applied"])
        if floors:
            print(f"  Floor applied: {floors} youth")

    # Export
    if args.export:
        if args.output:
            out_path = Path(args.output)
        else:
            out_path = data_dir / f"payroll_{args.period}.{args.export}"

        if args.export == "csv":
            export_csv(all_payouts, out_path)
        elif args.export == "json":
            export_json_batch(all_payouts, out_path)


if __name__ == "__main__":
    main()
