#!/usr/bin/env python3
"""
SAKALA Community Wealth Fund - Treasury Monitor
=================================================
Reads on-chain balances for the Safe wallet and all split recipient
wallets, then displays a clean summary table.

Monitors:
  - Safe multisig USDC + ETH balance
  - Each split recipient's USDC + ETH balance
  - Total inflows, distributions, and current holdings

Usage:
  # Terminal table (default)
  python treasury_monitor.py

  # JSON output (for transparency dashboard)
  python treasury_monitor.py --json

  # Output to file
  python treasury_monitor.py --json > treasury_status.json

  # Watch mode (refresh every N seconds)
  python treasury_monitor.py --watch 30

Prerequisites:
  - SAKALA_SPLIT_ADDRESS and SAKALA_SAFE_ADDRESS env vars set
  - pip install -r requirements.txt
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Optional

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from config import (
    ACTIVE_CHAIN,
    DEPLOYED_SAFE_ADDRESS,
    DEPLOYED_SPLIT_ADDRESS,
    ERC20_ABI,
    SPLIT_RECIPIENTS,
)


@dataclass
class WalletBalance:
    """Balance snapshot for a single wallet."""
    label: str
    address: str
    usdc_balance: float       # Human-readable (6 decimals for USDC)
    usdc_raw: int             # Raw wei/smallest unit
    eth_balance: float        # ETH balance
    eth_raw: int
    percent_allocation: float  # Expected split percentage (0 for Safe)


@dataclass
class TreasurySnapshot:
    """Complete treasury state at a point in time."""
    timestamp: str
    chain: str
    chain_id: int
    safe_address: str
    split_address: str
    safe_balance: WalletBalance
    recipients: list[WalletBalance]
    total_usdc_in_recipients: float
    total_usdc_all: float
    total_eth_all: float


def connect() -> Web3:
    """Connect to Base chain."""
    w3 = Web3(Web3.HTTPProvider(ACTIVE_CHAIN.rpc_url))
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
    if not w3.is_connected():
        print("[ERROR] Cannot connect to RPC. Check your internet and RPC URL.")
        sys.exit(1)
    return w3


def get_usdc_balance(w3: Web3, address: str) -> tuple[float, int]:
    """
    Get USDC balance for an address.
    Returns (human_readable, raw) tuple.
    """
    usdc = w3.eth.contract(
        address=Web3.to_checksum_address(ACTIVE_CHAIN.usdc_address),
        abi=ERC20_ABI,
    )
    try:
        raw = usdc.functions.balanceOf(Web3.to_checksum_address(address)).call()
        decimals = usdc.functions.decimals().call()
        human = raw / (10 ** decimals)
        return human, raw
    except Exception as e:
        # Contract might not exist on testnet, return 0
        return 0.0, 0


def get_eth_balance(w3: Web3, address: str) -> tuple[float, int]:
    """Get ETH balance for an address."""
    try:
        raw = w3.eth.get_balance(Web3.to_checksum_address(address))
        human = float(w3.from_wei(raw, "ether"))
        return human, raw
    except Exception:
        return 0.0, 0


def get_wallet_balance(
    w3: Web3, label: str, address: str, percent: float = 0.0
) -> WalletBalance:
    """Get full balance snapshot for a wallet."""
    usdc_human, usdc_raw = get_usdc_balance(w3, address)
    eth_human, eth_raw = get_eth_balance(w3, address)
    return WalletBalance(
        label=label,
        address=address,
        usdc_balance=usdc_human,
        usdc_raw=usdc_raw,
        eth_balance=eth_human,
        eth_raw=eth_raw,
        percent_allocation=percent,
    )


def take_snapshot(w3: Web3) -> TreasurySnapshot:
    """Take a complete treasury snapshot."""
    now = datetime.now(timezone.utc).isoformat()

    # Safe balance
    safe_addr = DEPLOYED_SAFE_ADDRESS or "0x0000000000000000000000000000000000000000"
    safe_bal = get_wallet_balance(w3, "Safe Multisig (3/5)", safe_addr)

    # Recipient balances
    recipients: list[WalletBalance] = []
    for r in SPLIT_RECIPIENTS:
        bal = get_wallet_balance(w3, r.label, r.address, r.percent)
        recipients.append(bal)

    total_usdc_recipients = sum(r.usdc_balance for r in recipients)
    total_usdc = safe_bal.usdc_balance + total_usdc_recipients
    total_eth = safe_bal.eth_balance + sum(r.eth_balance for r in recipients)

    return TreasurySnapshot(
        timestamp=now,
        chain=ACTIVE_CHAIN.name,
        chain_id=ACTIVE_CHAIN.chain_id,
        safe_address=safe_addr,
        split_address=DEPLOYED_SPLIT_ADDRESS or "NOT DEPLOYED",
        safe_balance=safe_bal,
        recipients=recipients,
        total_usdc_in_recipients=total_usdc_recipients,
        total_usdc_all=total_usdc,
        total_eth_all=total_eth,
    )


def print_table(snapshot: TreasurySnapshot) -> None:
    """Print a clean terminal table."""
    print()
    print("=" * 78)
    print("  SAKALA COMMUNITY WEALTH FUND - TREASURY STATUS")
    print("=" * 78)
    print(f"  Timestamp:  {snapshot.timestamp}")
    print(f"  Chain:      {snapshot.chain} ({snapshot.chain_id})")
    print(f"  Safe:       {snapshot.safe_address}")
    print(f"  Split:      {snapshot.split_address}")
    print("-" * 78)

    # Safe balance
    s = snapshot.safe_balance
    print(f"\n  {'SAFE MULTISIG (INCOMING FUNDS)':^74}")
    print(f"  {'':->74}")
    print(f"  USDC:  ${s.usdc_balance:>14,.2f}")
    print(f"  ETH:    {s.eth_balance:>14,.6f}")

    # Split recipients
    print(f"\n  {'SPLIT RECIPIENTS':^74}")
    print(f"  {'':->74}")
    print(f"  {'Recipient':<28s} {'Alloc':>6s} {'USDC':>14s} {'ETH':>14s}")
    print(f"  {'':-<28s} {'':-<6s} {'':-<14s} {'':-<14s}")

    for r in snapshot.recipients:
        alloc_str = f"{r.percent_allocation:.0f}%"
        print(
            f"  {r.label:<28s} {alloc_str:>6s} "
            f"${r.usdc_balance:>13,.2f} {r.eth_balance:>14,.6f}"
        )

    print(f"  {'':-<28s} {'':-<6s} {'':-<14s} {'':-<14s}")
    print(
        f"  {'TOTAL (Recipients)':<28s} {'100%':>6s} "
        f"${snapshot.total_usdc_in_recipients:>13,.2f} "
        f"{sum(r.eth_balance for r in snapshot.recipients):>14,.6f}"
    )

    # Grand total
    print(f"\n  {'GRAND TOTAL (All Wallets)':^74}")
    print(f"  {'':->74}")
    print(f"  USDC:  ${snapshot.total_usdc_all:>14,.2f}")
    print(f"  ETH:    {snapshot.total_eth_all:>14,.6f}")
    print()

    # Warnings
    warnings = []
    if "PLACEHOLDER" in snapshot.safe_address:
        warnings.append("Safe address is a placeholder - deploy Safe first")
    if snapshot.split_address == "NOT DEPLOYED":
        warnings.append("Split contract not deployed yet")
    for r in snapshot.recipients:
        if "PLACEHOLDER" in r.address:
            warnings.append(f"{r.label} address is a placeholder")

    if warnings:
        print("  WARNINGS:")
        for w in warnings:
            print(f"    - {w}")
        print()

    print("=" * 78)


def to_json(snapshot: TreasurySnapshot) -> str:
    """Convert snapshot to JSON for the transparency dashboard."""
    # Convert dataclass to dict
    data = {
        "metadata": {
            "timestamp": snapshot.timestamp,
            "chain": snapshot.chain,
            "chain_id": snapshot.chain_id,
            "safe_address": snapshot.safe_address,
            "split_address": snapshot.split_address,
            "generator": "SAKALA Treasury Monitor v1.0",
        },
        "safe": {
            "label": snapshot.safe_balance.label,
            "address": snapshot.safe_balance.address,
            "usdc": snapshot.safe_balance.usdc_balance,
            "eth": snapshot.safe_balance.eth_balance,
        },
        "recipients": [
            {
                "label": r.label,
                "address": r.address,
                "allocation_percent": r.percent_allocation,
                "usdc": r.usdc_balance,
                "eth": r.eth_balance,
            }
            for r in snapshot.recipients
        ],
        "totals": {
            "usdc_in_recipients": snapshot.total_usdc_in_recipients,
            "usdc_all": snapshot.total_usdc_all,
            "eth_all": snapshot.total_eth_all,
        },
    }
    return json.dumps(data, indent=2)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Monitor SAKALA Community Wealth Fund treasury balances"
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Output JSON instead of table (for dashboard integration)",
    )
    parser.add_argument(
        "--watch",
        type=int,
        default=0,
        metavar="SECONDS",
        help="Refresh every N seconds (0 = single read)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="",
        help="Write JSON to file (implies --json)",
    )
    args = parser.parse_args()

    w3 = connect()

    if args.watch > 0:
        print(f"Watching treasury every {args.watch} seconds. Ctrl+C to stop.\n")
        try:
            while True:
                snapshot = take_snapshot(w3)
                if args.json or args.output:
                    json_str = to_json(snapshot)
                    if args.output:
                        with open(args.output, "w") as f:
                            f.write(json_str)
                        print(f"[{snapshot.timestamp}] Written to {args.output}")
                    else:
                        print(json_str)
                else:
                    # Clear screen for watch mode
                    print("\033[2J\033[H", end="")
                    print_table(snapshot)
                time.sleep(args.watch)
        except KeyboardInterrupt:
            print("\nStopped.")
    else:
        snapshot = take_snapshot(w3)
        if args.json or args.output:
            json_str = to_json(snapshot)
            if args.output:
                with open(args.output, "w") as f:
                    f.write(json_str)
                print(f"Written to {args.output}")
            else:
                print(json_str)
        else:
            print_table(snapshot)


if __name__ == "__main__":
    main()
