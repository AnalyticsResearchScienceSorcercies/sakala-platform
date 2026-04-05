#!/usr/bin/env python3
"""
SAKALA Community Wealth Fund - Deploy 0xSplits Configuration
=============================================================
Deploys a PullSplit on Base chain via the 0xSplits v2 PullSplitsFactory.

PullSplit means recipients pull (withdraw) their share on-demand rather than
having funds pushed automatically. This is gas-efficient and standard for
treasury splits.

Flow:
  1. Connect to Base (testnet or mainnet depending on config.DEPLOY_TO_MAINNET)
  2. Call PullSplitsFactory.createSplit() with the 5-way allocation
  3. The Safe multisig is set as the controller (can update split later)
  4. Print deployed split address and explorer link

Usage:
  # Testnet (default)
  python deploy_split.py

  # Mainnet (set flag in config.py first)
  python deploy_split.py

  # Dry run (simulate without sending tx)
  python deploy_split.py --dry-run

Prerequisites:
  - SAKALA_DEPLOYER_KEY env var set (private key with ETH on Base for gas)
  - SAKALA_SAFE_ADDRESS env var set (deploy Safe first via deploy_safe.py)
  - pip install -r requirements.txt
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Tuple

from eth_account import Account
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from config import (
    ACTIVE_CHAIN,
    DEPLOYED_SAFE_ADDRESS,
    DEPLOYER_PRIVATE_KEY,
    SPLIT_RECIPIENTS,
)


# ---------------------------------------------------------------------------
# 0xSplits v2 PullSplitsFactory ABI (minimal - just createSplit)
# Reference: https://github.com/0xSplits/splits-contracts-monorepo
# ---------------------------------------------------------------------------
PULL_SPLITS_FACTORY_ABI = [
    {
        "inputs": [
            {
                "components": [
                    {"name": "recipients", "type": "address[]"},
                    {"name": "allocations", "type": "uint256[]"},
                    {"name": "totalAllocation", "type": "uint256"},
                    {"name": "distributionIncentive", "type": "uint16"},
                ],
                "name": "splitParams",
                "type": "tuple",
            },
            {"name": "owner", "type": "address"},
            {"name": "creator", "type": "address"},
        ],
        "name": "createSplit",
        "outputs": [{"name": "split", "type": "address"}],
        "stateMutability": "nonpayable",
        "type": "function",
    },
]


def validate_addresses() -> Tuple[List[str], List[int]]:
    """
    Validate and sort split recipients by address (0xSplits requires
    recipients sorted in ascending order by address).

    Returns:
        Tuple of (sorted_addresses, sorted_allocations)
    """
    # Check for placeholder addresses
    placeholders = [r for r in SPLIT_RECIPIENTS if "PLACEHOLDER" in r.address]
    if placeholders:
        print("\n[ERROR] The following recipient addresses are still placeholders:")
        for r in placeholders:
            print(f"  - {r.label}: {r.address}")
        print("\nReplace them in config.py before deploying.")
        sys.exit(1)

    # Validate checksum addresses
    for r in SPLIT_RECIPIENTS:
        if not Web3.is_address(r.address):
            print(f"\n[ERROR] Invalid address for {r.label}: {r.address}")
            sys.exit(1)

    # 0xSplits requires recipients sorted ascending by address
    sorted_recipients = sorted(SPLIT_RECIPIENTS, key=lambda r: r.address.lower())
    addresses = [Web3.to_checksum_address(r.address) for r in sorted_recipients]
    allocations = [r.allocation for r in sorted_recipients]

    print("\nSplit configuration (sorted by address for 0xSplits):")
    for r in sorted_recipients:
        print(f"  {r.percent:5.1f}%  {r.label:<25s}  {r.address}")
    print(f"  Total allocation units: {sum(allocations):,} (must be 1,000,000)")

    return addresses, allocations


def get_controller_address() -> str:
    """Get the Safe multisig address that will control the split."""
    controller = DEPLOYED_SAFE_ADDRESS
    if not controller or "PLACEHOLDER" in controller:
        print("\n[WARNING] No Safe address configured.")
        print("  Set SAKALA_SAFE_ADDRESS env var or deploy Safe first.")
        print("  Using deployer address as temporary controller.")
        return ""  # Will be set to deployer below
    if not Web3.is_address(controller):
        print(f"\n[ERROR] Invalid Safe address: {controller}")
        sys.exit(1)
    return Web3.to_checksum_address(controller)


def connect_to_chain() -> Web3:
    """Connect to Base chain and verify connection."""
    print(f"\nConnecting to {ACTIVE_CHAIN.name}...")
    print(f"  RPC: {ACTIVE_CHAIN.rpc_url}")
    print(f"  Chain ID: {ACTIVE_CHAIN.chain_id}")

    w3 = Web3(Web3.HTTPProvider(ACTIVE_CHAIN.rpc_url))
    # Base is a PoA chain (Optimism stack), needs this middleware
    w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

    if not w3.is_connected():
        print("[ERROR] Cannot connect to RPC endpoint.")
        sys.exit(1)

    chain_id = w3.eth.chain_id
    if chain_id != ACTIVE_CHAIN.chain_id:
        print(f"[ERROR] Chain ID mismatch: expected {ACTIVE_CHAIN.chain_id}, got {chain_id}")
        sys.exit(1)

    print(f"  Connected. Latest block: {w3.eth.block_number:,}")
    return w3


def deploy_split(dry_run: bool = False) -> None:
    """Deploy the 0xSplits PullSplit contract."""
    print("=" * 60)
    print("SAKALA Community Wealth Fund - 0xSplits Deployment")
    print("=" * 60)

    # Validate config
    addresses, allocations = validate_addresses()

    # Connect
    w3 = connect_to_chain()

    # Load deployer account
    if not DEPLOYER_PRIVATE_KEY:
        print("\n[ERROR] SAKALA_DEPLOYER_KEY env var not set.")
        print("  Export your deployer private key (with ETH for gas):")
        print("  export SAKALA_DEPLOYER_KEY=0x...")
        sys.exit(1)

    account = Account.from_key(DEPLOYER_PRIVATE_KEY)
    deployer = account.address
    balance = w3.eth.get_balance(deployer)
    balance_eth = w3.from_wei(balance, "ether")
    print(f"\nDeployer: {deployer}")
    print(f"Balance:  {balance_eth:.6f} ETH")

    if balance == 0:
        print("[ERROR] Deployer has zero ETH. Fund it for gas.")
        sys.exit(1)

    # Controller (Safe multisig or deployer as fallback)
    controller = get_controller_address()
    if not controller:
        controller = deployer
    print(f"Controller (split owner): {controller}")

    # Build the split parameters
    # distributionIncentive: percentage (in basis points) given to whoever
    # calls distribute(). 0 = no incentive, anyone can trigger for free.
    # We set 0 because the Safe signers will trigger distributions.
    distribution_incentive = 0

    split_params = (
        addresses,           # recipients (sorted ascending)
        allocations,         # allocations (matching order)
        1_000_000,           # totalAllocation
        distribution_incentive,
    )

    # Get factory contract
    factory = w3.eth.contract(
        address=Web3.to_checksum_address(ACTIVE_CHAIN.splits_factory),
        abi=PULL_SPLITS_FACTORY_ABI,
    )

    print(f"\nFactory: {ACTIVE_CHAIN.splits_factory}")
    print(f"Distribution incentive: {distribution_incentive} bps")

    if dry_run:
        print("\n[DRY RUN] Would deploy split with:")
        print(f"  Recipients:  {json.dumps(addresses, indent=2)}")
        print(f"  Allocations: {allocations}")
        print(f"  Controller:  {controller}")
        print("\nNo transaction sent.")
        return

    # Build transaction
    print("\nBuilding transaction...")
    nonce = w3.eth.get_transaction_count(deployer)

    tx = factory.functions.createSplit(
        split_params,
        controller,   # owner - can update the split
        deployer,     # creator - informational
    ).build_transaction({
        "from": deployer,
        "nonce": nonce,
        "chainId": ACTIVE_CHAIN.chain_id,
        "gas": 500_000,  # Generous estimate; actual ~200-300K
        "maxFeePerGas": w3.eth.gas_price * 2,
        "maxPriorityFeePerGas": w3.to_wei(0.001, "gwei"),
    })

    # Sign and send
    print("Signing transaction...")
    signed = account.sign_transaction(tx)

    print("Sending transaction...")
    tx_hash = w3.eth.send_raw_transaction(signed.raw_transaction)
    print(f"  TX hash: {tx_hash.hex()}")
    print(f"  Explorer: {ACTIVE_CHAIN.explorer_url}/tx/{tx_hash.hex()}")

    # Wait for receipt
    print("\nWaiting for confirmation...")
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

    if receipt["status"] == 1:
        # Parse the split address from logs
        # The factory emits a CreateSplit event with the new split address
        # For simplicity, we check the contract creation in logs
        split_address = None
        for log in receipt["logs"]:
            # The first topic of CreateSplit event
            # We look for the newly created contract address in the logs
            if len(log["topics"]) > 0:
                # The split address is typically in the event data
                # For PullSplitsFactory, the return value is the split address
                pass

        # Alternative: call the function statically to predict the address,
        # or parse from receipt logs. The simplest approach for v2:
        # The created split address is often the first internal transaction.
        # We'll read it from the transaction receipt's logs.
        if receipt["logs"]:
            # The CreateSplit event includes the split address
            # Topic 0 = event signature, the split address is in the data
            # For robustness, we try to decode it:
            for log in receipt["logs"]:
                if log["address"].lower() == ACTIVE_CHAIN.splits_factory.lower():
                    # The split address is typically the first indexed param
                    if len(log["topics"]) >= 2:
                        split_address = Web3.to_checksum_address(
                            "0x" + log["topics"][1].hex()[-40:]
                        )
                        break

        print("\n" + "=" * 60)
        print("DEPLOYMENT SUCCESSFUL")
        print("=" * 60)
        print(f"  TX Hash:       {tx_hash.hex()}")
        print(f"  Block:         {receipt['blockNumber']:,}")
        print(f"  Gas Used:      {receipt['gasUsed']:,}")
        if split_address:
            print(f"  Split Address: {split_address}")
            print(f"  Explorer:      {ACTIVE_CHAIN.explorer_url}/address/{split_address}")
        else:
            print("  Split Address: Check explorer for created contract address")
            print(f"  TX Explorer:   {ACTIVE_CHAIN.explorer_url}/tx/{tx_hash.hex()}")
        print(f"  Controller:    {controller}")
        print()
        print("NEXT STEPS:")
        print("  1. Save the split address")
        print("  2. Set SAKALA_SPLIT_ADDRESS env var to the split address")
        print("  3. Send USDC to the split address to begin auto-splitting")
        print("  4. Recipients can withdraw via 0xSplits UI or contract call")
        print(f"  5. View on 0xSplits: https://app.splits.org/accounts/{split_address or '...'}")
    else:
        print("\n[ERROR] Transaction REVERTED.")
        print(f"  TX Hash: {tx_hash.hex()}")
        print(f"  Check: {ACTIVE_CHAIN.explorer_url}/tx/{tx_hash.hex()}")
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deploy SAKALA Community Wealth Fund 0xSplits on Base"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate deployment without sending transaction",
    )
    args = parser.parse_args()
    deploy_split(dry_run=args.dry_run)


if __name__ == "__main__":
    main()
