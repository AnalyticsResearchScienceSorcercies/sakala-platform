"""
SAKALA Community Wealth Fund - Treasury Configuration
=====================================================
Central configuration for all treasury deployment and monitoring scripts.

Chain: Base (Coinbase L2 on Ethereum)
Split Protocol: 0xSplits v2
Multisig: Safe (formerly Gnosis Safe)

INSTRUCTIONS:
  1. Replace all placeholder addresses (0xPLACEHOLDER_*) with real addresses
  2. Set DEPLOY_TO_MAINNET = True when ready for production
  3. Set PRIVATE_KEY env var (never hardcode keys)
  4. Fund deployer wallet with ETH on Base for gas
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List


# ---------------------------------------------------------------------------
# Network toggle - flip this ONE flag to switch testnet <-> mainnet
# ---------------------------------------------------------------------------
DEPLOY_TO_MAINNET: bool = False


# ---------------------------------------------------------------------------
# Chain parameters
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ChainConfig:
    name: str
    chain_id: int
    rpc_url: str
    explorer_url: str
    usdc_address: str
    # 0xSplits v2 factory addresses on Base (same on mainnet & sepolia)
    # Ref: https://docs.0xsplits.xyz/core/split#addresses
    splits_factory: str
    # Safe proxy factory + singleton
    safe_proxy_factory: str
    safe_singleton: str
    safe_fallback_handler: str


BASE_MAINNET = ChainConfig(
    name="Base Mainnet",
    chain_id=8453,
    rpc_url=os.getenv("BASE_MAINNET_RPC", "https://mainnet.base.org"),
    explorer_url="https://basescan.org",
    usdc_address="0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",  # USDC on Base
    # 0xSplits v2 - PullSplitsFactory on Base mainnet
    splits_factory="0x80f1B766817D04870f115fEBbcCADF8DBF75E017",
    # Safe v1.3.0 contracts deployed on Base
    safe_proxy_factory="0xa6B71E26C5e0845f74c812102Ca7114b6a896AB2",
    safe_singleton="0xd9Db270c1B5E3Bd161E8c8503c55cEABeE709552",
    safe_fallback_handler="0xf48f2B2d2a534e402487b3ee7C18c33Aec0Fe5e4",
)

BASE_SEPOLIA = ChainConfig(
    name="Base Sepolia (Testnet)",
    chain_id=84532,
    rpc_url=os.getenv("BASE_SEPOLIA_RPC", "https://sepolia.base.org"),
    explorer_url="https://sepolia.basescan.org",
    usdc_address="0x036CbD53842c5426634e7929541eC2318f3dCF7e",  # USDC on Base Sepolia
    # 0xSplits v2 - PullSplitsFactory on Base Sepolia
    splits_factory="0x80f1B766817D04870f115fEBbcCADF8DBF75E017",
    # Safe v1.3.0 on Base Sepolia (same canonical deployment)
    safe_proxy_factory="0xa6B71E26C5e0845f74c812102Ca7114b6a896AB2",
    safe_singleton="0xd9Db270c1B5E3Bd161E8c8503c55cEABeE709552",
    safe_fallback_handler="0xf48f2B2d2a534e402487b3ee7C18c33Aec0Fe5e4",
)

ACTIVE_CHAIN: ChainConfig = BASE_MAINNET if DEPLOY_TO_MAINNET else BASE_SEPOLIA


# ---------------------------------------------------------------------------
# Split configuration - SAKALA Community Wealth Fund allocation
# ---------------------------------------------------------------------------
# Percentages must sum to exactly 100.
# 0xSplits uses "allocation" units out of 1_000_000 (1e6) for precision.

@dataclass
class SplitRecipient:
    label: str
    address: str          # Wallet address (replace placeholders)
    percent: float        # Human-readable percentage
    allocation: int = 0   # Calculated: percent * 10_000 (0xSplits units)

    def __post_init__(self) -> None:
        self.allocation = int(self.percent * 10_000)


SPLIT_RECIPIENTS: List[SplitRecipient] = [
    SplitRecipient(
        label="Franchise Operations",
        address="0xPLACEHOLDER_FRANCHISE_OPS_WALLET",  # TODO: replace
        percent=70.0,
    ),
    SplitRecipient(
        label="Gold Reserve (PAXG)",
        address="0xPLACEHOLDER_GOLD_RESERVE_WALLET",   # TODO: replace
        percent=15.0,
    ),
    SplitRecipient(
        label="Equipment Fund",
        address="0xPLACEHOLDER_EQUIPMENT_FUND_WALLET",  # TODO: replace
        percent=10.0,
    ),
    SplitRecipient(
        label="Research (BARSS)",
        address="0xPLACEHOLDER_BARSS_RESEARCH_WALLET",  # TODO: replace
        percent=3.0,
    ),
    SplitRecipient(
        label="Administration",
        address="0xPLACEHOLDER_ADMIN_WALLET",           # TODO: replace
        percent=2.0,
    ),
]

# Validate percentages sum to 100
_total = sum(r.percent for r in SPLIT_RECIPIENTS)
assert _total == 100.0, f"Split percentages must sum to 100, got {_total}"
_alloc_total = sum(r.allocation for r in SPLIT_RECIPIENTS)
assert _alloc_total == 1_000_000, f"Allocations must sum to 1_000_000, got {_alloc_total}"


# ---------------------------------------------------------------------------
# Safe multisig configuration - 3-of-5
# ---------------------------------------------------------------------------
SAFE_THRESHOLD: int = 3  # Signatures required

SAFE_OWNERS: List[Dict[str, str]] = [
    {"label": "Wesley Bertil (Founder)",       "address": "0xPLACEHOLDER_OWNER_WESLEY"},    # TODO: replace
    {"label": "Daniel Tillias (Co-Lead)",      "address": "0xPLACEHOLDER_OWNER_DANIEL"},    # TODO: replace
    {"label": "Board Member 1",               "address": "0xPLACEHOLDER_OWNER_BOARD_1"},   # TODO: replace
    {"label": "Board Member 2",               "address": "0xPLACEHOLDER_OWNER_BOARD_2"},   # TODO: replace
    {"label": "Board Member 3",               "address": "0xPLACEHOLDER_OWNER_BOARD_3"},   # TODO: replace
]


# ---------------------------------------------------------------------------
# PAXG token address on Base (for gold reserve tracking)
# ---------------------------------------------------------------------------
# Note: PAXG is primarily on Ethereum L1. On Base you would bridge it or
# use a wrapped version. This address is a placeholder until PAXG is
# confirmed on Base or a bridge strategy is chosen.
PAXG_ADDRESS: str = "0xPLACEHOLDER_PAXG_ON_BASE"  # TODO: confirm


# ---------------------------------------------------------------------------
# Deployer wallet
# ---------------------------------------------------------------------------
# NEVER hardcode private keys. Use environment variable.
DEPLOYER_PRIVATE_KEY: str = os.getenv("SAKALA_DEPLOYER_KEY", "")

# After deployment, these get filled in by the deploy scripts:
DEPLOYED_SPLIT_ADDRESS: str = os.getenv("SAKALA_SPLIT_ADDRESS", "")
DEPLOYED_SAFE_ADDRESS: str = os.getenv("SAKALA_SAFE_ADDRESS", "")


# ---------------------------------------------------------------------------
# ERC-20 ABI (minimal, for balance checks and approvals)
# ---------------------------------------------------------------------------
ERC20_ABI = [
    {
        "constant": True,
        "inputs": [{"name": "_owner", "type": "address"}],
        "name": "balanceOf",
        "outputs": [{"name": "balance", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "decimals",
        "outputs": [{"name": "", "type": "uint8"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [],
        "name": "symbol",
        "outputs": [{"name": "", "type": "string"}],
        "type": "function",
    },
    {
        "constant": True,
        "inputs": [
            {"name": "_owner", "type": "address"},
            {"name": "_spender", "type": "address"},
        ],
        "name": "allowance",
        "outputs": [{"name": "", "type": "uint256"}],
        "type": "function",
    },
    {
        "constant": False,
        "inputs": [
            {"name": "_spender", "type": "address"},
            {"name": "_amount", "type": "uint256"},
        ],
        "name": "approve",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function",
    },
    {
        "constant": False,
        "inputs": [
            {"name": "_to", "type": "address"},
            {"name": "_value", "type": "uint256"},
        ],
        "name": "transfer",
        "outputs": [{"name": "", "type": "bool"}],
        "type": "function",
    },
]


def print_config() -> None:
    """Print current configuration summary."""
    print("=" * 60)
    print("SAKALA Community Wealth Fund - Treasury Config")
    print("=" * 60)
    print(f"  Network:    {ACTIVE_CHAIN.name}")
    print(f"  Chain ID:   {ACTIVE_CHAIN.chain_id}")
    print(f"  RPC:        {ACTIVE_CHAIN.rpc_url}")
    print(f"  Explorer:   {ACTIVE_CHAIN.explorer_url}")
    print(f"  USDC:       {ACTIVE_CHAIN.usdc_address}")
    print()
    print("  Split Allocation:")
    for r in SPLIT_RECIPIENTS:
        print(f"    {r.percent:5.1f}%  {r.label:<25s}  {r.address}")
    print()
    print(f"  Safe Threshold: {SAFE_THRESHOLD}-of-{len(SAFE_OWNERS)}")
    for o in SAFE_OWNERS:
        print(f"    {o['label']:<35s}  {o['address']}")
    print()
    if DEPLOYED_SPLIT_ADDRESS:
        print(f"  Deployed Split: {DEPLOYED_SPLIT_ADDRESS}")
    if DEPLOYED_SAFE_ADDRESS:
        print(f"  Deployed Safe:  {DEPLOYED_SAFE_ADDRESS}")
    print("=" * 60)


if __name__ == "__main__":
    print_config()
