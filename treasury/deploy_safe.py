#!/usr/bin/env python3
"""
SAKALA Community Wealth Fund - Deploy Safe (Gnosis) Multisig
=============================================================
Deploys a Safe v1.3.0 multisig wallet on Base chain.

Configuration: 3-of-5 threshold
  - Wesley Bertil (Founder)
  - Daniel Tillias (Co-Lead)
  - Board Member 1, 2, 3

The Safe becomes the controller/owner of the 0xSplits contract,
meaning split configuration changes require 3-of-5 approval.

Flow:
  1. Connect to Base
  2. Encode Safe setup() call with owners and threshold
  3. Deploy via GnosisSafeProxyFactory.createProxyWithNonce()
  4. Verify the deployed Safe's owners and threshold

Usage:
  # Testnet (default)
  python deploy_safe.py

  # Dry run
  python deploy_safe.py --dry-run

  # Custom salt nonce (for deterministic addresses)
  python deploy_safe.py --salt 12345

Prerequisites:
  - SAKALA_DEPLOYER_KEY env var set
  - All 5 owner addresses set in config.py
  - pip install -r requirements.txt
"""

from __future__ import annotations

import argparse
import sys
import time

from eth_abi import encode
from eth_account import Account
from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from config import (
    ACTIVE_CHAIN,
    DEPLOYER_PRIVATE_KEY,
    SAFE_OWNERS,
    SAFE_THRESHOLD,
)


# ---------------------------------------------------------------------------
# Safe v1.3.0 ABIs (minimal)
# ---------------------------------------------------------------------------

# GnosisSafeProxyFactory - createProxyWithNonce
PROXY_FACTORY_ABI = [
    {
        "inputs": [
            {"name": "_singleton", "type": "address"},
            {"name": "initializer", "type": "bytes"},
            {"name": "saltNonce", "type": "uint256"},
        ],
        "name": "createProxyWithNonce",
        "outputs": [{"name": "proxy", "type": "address"}],
        "stateMutability": "nonpayable",
        "type": "function",
    },
]

# GnosisSafe singleton - setup function
SAFE_ABI = [
    {
        "inputs": [
            {"name": "_owners", "type": "address[]"},
            {"name": "_threshold", "type": "uint256"},
            {"name": "to", "type": "address"},
            {"name": "data", "type": "bytes"},
            {"name": "fallbackHandler", "type": "address"},
            {"name": "paymentToken", "type": "address"},
            {"name": "payment", "type": "uint256"},
            {"name": "paymentReceiver", "type": "address"},
        ],
        "name": "setup",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "getOwners",
        "outputs": [{"name": "", "type": "address[]"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "getThreshold",
        "outputs": [{"name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
]


def validate_owners() -> list[str]:
    """Validate owner addresses and return checksummed list."""
    placeholders = [o for o in SAFE_OWNERS if "PLACEHOLDER" in o["address"]]
    if placeholders:
        print("\n[ERROR] The following owner addresses are still placeholders:")
        for o in placeholders:
            print(f"  - {o['label']}: {o['address']}")
        print("\nReplace them in config.py before deploying.")
        sys.exit(1)

    addresses = []
    for o in SAFE_OWNERS:
        if not Web3.is_address(o["address"]):
            print(f"\n[ERROR] Invalid address for {o['label']}: {o['address']}")
            sys.exit(1)
        addresses.append(Web3.to_checksum_address(o["address"]))

    # Check for duplicates
    if len(set(addresses)) != len(addresses):
        print("\n[ERROR] Duplicate owner addresses detected.")
        sys.exit(1)

    # Check threshold is valid
    if SAFE_THRESHOLD < 1 or SAFE_THRESHOLD > len(addresses):
        print(f"\n[ERROR] Invalid threshold: {SAFE_THRESHOLD} for {len(addresses)} owners")
        sys.exit(1)

    return addresses


def encode_setup_call(owners: list[str], w3: Web3) -> bytes:
    """
    Encode the Safe setup() initializer call.

    The setup function is called on the proxy immediately after deployment
    to configure owners, threshold, and optional modules.
    """
    safe_contract = w3.eth.contract(
        address=Web3.to_checksum_address(ACTIVE_CHAIN.safe_singleton),
        abi=SAFE_ABI,
    )

    # Encode the setup call
    # Parameters:
    #   _owners:         list of owner addresses
    #   _threshold:      number of required confirmations
    #   to:              address(0) - no delegate call on setup
    #   data:            empty bytes - no delegate call data
    #   fallbackHandler: compatibility fallback handler
    #   paymentToken:    address(0) - no payment for deployment
    #   payment:         0 - no payment
    #   paymentReceiver: address(0) - no receiver
    setup_data = safe_contract.encode_abi(
        "setup",
        args=[
            owners,
            SAFE_THRESHOLD,
            "0x0000000000000000000000000000000000000000",  # to
            b"",                                            # data
            Web3.to_checksum_address(ACTIVE_CHAIN.safe_fallback_handler),
            "0x0000000000000000000000000000000000000000",  # paymentToken
            0,                                              # payment
            "0x0000000000000000000000000000000000000000",  # paymentReceiver
        ],
    )

    return bytes.fromhex(setup_data[2:])  # Remove 0x prefix


def connect_to_chain() -> Web3:
    """Connect to Base chain."""
    print(f"\nConnecting to {ACTIVE_CHAIN.name}...")
    w3 = Web3(Web3.HTTPProvider(ACTIVE_CHAIN.rpc_url))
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


def deploy_safe(dry_run: bool = False, salt_nonce: int = 0) -> None:
    """Deploy a Safe multisig wallet."""
    print("=" * 60)
    print("SAKALA Community Wealth Fund - Safe Multisig Deployment")
    print("=" * 60)

    # Validate
    owners = validate_owners()
    print(f"\nSafe configuration: {SAFE_THRESHOLD}-of-{len(owners)}")
    for i, (owner, info) in enumerate(zip(owners, SAFE_OWNERS)):
        print(f"  Owner {i+1}: {info['label']:<35s}  {owner}")

    # Connect
    w3 = connect_to_chain()

    # Load deployer
    if not DEPLOYER_PRIVATE_KEY:
        print("\n[ERROR] SAKALA_DEPLOYER_KEY env var not set.")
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

    # Encode setup initializer
    print("\nEncoding Safe setup...")
    initializer = encode_setup_call(owners, w3)
    print(f"  Initializer: {len(initializer)} bytes")

    # Use timestamp-based salt nonce if not specified (unique deployment)
    if salt_nonce == 0:
        salt_nonce = int(time.time())
    print(f"  Salt nonce: {salt_nonce}")

    # Get factory contract
    factory = w3.eth.contract(
        address=Web3.to_checksum_address(ACTIVE_CHAIN.safe_proxy_factory),
        abi=PROXY_FACTORY_ABI,
    )

    if dry_run:
        print("\n[DRY RUN] Would deploy Safe with:")
        print(f"  Singleton:  {ACTIVE_CHAIN.safe_singleton}")
        print(f"  Factory:    {ACTIVE_CHAIN.safe_proxy_factory}")
        print(f"  Threshold:  {SAFE_THRESHOLD}-of-{len(owners)}")
        print(f"  Owners:     {owners}")
        print(f"  Salt:       {salt_nonce}")
        print("\nNo transaction sent.")
        return

    # Build transaction
    print("\nBuilding transaction...")
    nonce = w3.eth.get_transaction_count(deployer)

    tx = factory.functions.createProxyWithNonce(
        Web3.to_checksum_address(ACTIVE_CHAIN.safe_singleton),
        initializer,
        salt_nonce,
    ).build_transaction({
        "from": deployer,
        "nonce": nonce,
        "chainId": ACTIVE_CHAIN.chain_id,
        "gas": 500_000,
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
        # Parse Safe proxy address from ProxyCreation event
        safe_address = None
        for log in receipt["logs"]:
            if log["address"].lower() == ACTIVE_CHAIN.safe_proxy_factory.lower():
                # ProxyCreation event: topic[0] = sig, data contains proxy address
                if log["data"] and len(log["data"]) >= 66:
                    # The proxy address is in the first 32 bytes of data
                    safe_address = Web3.to_checksum_address(
                        "0x" + log["data"].hex()[24:64]
                        if isinstance(log["data"], bytes)
                        else "0x" + log["data"][26:66]
                    )
                    break

        # Fallback: check logs topics
        if not safe_address:
            for log in receipt["logs"]:
                if len(log["topics"]) >= 1:
                    # ProxyCreation indexed proxy address
                    pass

        print("\n" + "=" * 60)
        print("DEPLOYMENT SUCCESSFUL")
        print("=" * 60)
        print(f"  TX Hash:       {tx_hash.hex()}")
        print(f"  Block:         {receipt['blockNumber']:,}")
        print(f"  Gas Used:      {receipt['gasUsed']:,}")

        if safe_address:
            print(f"  Safe Address:  {safe_address}")
            print(f"  Explorer:      {ACTIVE_CHAIN.explorer_url}/address/{safe_address}")

            # Verify the deployment
            print("\nVerifying deployment...")
            safe_contract = w3.eth.contract(address=safe_address, abi=SAFE_ABI)
            try:
                deployed_owners = safe_contract.functions.getOwners().call()
                deployed_threshold = safe_contract.functions.getThreshold().call()
                print(f"  Threshold:     {deployed_threshold}-of-{len(deployed_owners)}")
                print(f"  Owners:        {deployed_owners}")
                if deployed_threshold == SAFE_THRESHOLD and len(deployed_owners) == len(owners):
                    print("  Verification:  PASSED")
                else:
                    print("  Verification:  WARNING - mismatch detected")
            except Exception as e:
                print(f"  Verification:  Could not verify ({e})")
        else:
            print("  Safe Address:  Check explorer for created contract address")

        print()
        print("NEXT STEPS:")
        print("  1. Save the Safe address")
        print("  2. Set SAKALA_SAFE_ADDRESS env var to the Safe address")
        print("  3. Run deploy_split.py to create the 0xSplits contract")
        print("  4. Import Safe into https://app.safe.global")
        if safe_address:
            print(f"  5. Safe URL: https://app.safe.global/home?safe=base:{safe_address}")
    else:
        print("\n[ERROR] Transaction REVERTED.")
        print(f"  TX Hash: {tx_hash.hex()}")
        print(f"  Check: {ACTIVE_CHAIN.explorer_url}/tx/{tx_hash.hex()}")
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Deploy SAKALA Community Wealth Fund Safe multisig on Base"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate deployment without sending transaction",
    )
    parser.add_argument(
        "--salt",
        type=int,
        default=0,
        help="Salt nonce for deterministic address (default: timestamp)",
    )
    args = parser.parse_args()
    deploy_safe(dry_run=args.dry_run, salt_nonce=args.salt)


if __name__ == "__main__":
    main()
