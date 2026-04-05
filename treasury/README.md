# SAKALA Community Wealth Fund - On-Chain Treasury

Transparent, immutable auto-split treasury on Base (Coinbase L2).

Every dollar that enters the treasury is automatically split:

| Allocation | Recipient | Purpose |
|------------|-----------|---------|
| **70%** | Franchise Operations | Day-to-day cooperative operations |
| **15%** | Gold Reserve (PAXG) | Long-term value store, community wealth |
| **10%** | Equipment Fund | Hardware, solar panels, infrastructure |
| **3%** | Research (BARSS) | Forensic economics research funding |
| **2%** | Administration | Overhead, legal, compliance |

## Architecture

```
                        USDC / ETH inflow
                              |
                              v
                  +------------------------+
                  |   Safe Multisig (3/5)  |
                  |   Controller wallet    |
                  +------------------------+
                              |
                    (approve + distribute)
                              |
                              v
                  +------------------------+
                  |   0xSplits PullSplit   |
                  |   Auto-allocation      |
                  +------------------------+
                     |    |    |    |    |
                    70%  15%  10%  3%   2%
                     |    |    |    |    |
                     v    v    v    v    v
                   Ops  Gold  Eq  BARSS Admin
```

**Safe (Gnosis) Multisig:** 3-of-5 signatures required for any configuration
change. The 5 signers are Wesley, Daniel, and 3 board members.

**0xSplits PullSplit:** Recipients withdraw their accumulated share on demand.
Gas-efficient... no automatic push on every deposit. The Safe is the controller,
meaning split percentages can only change with 3/5 approval.

## Why Base Chain

- **Low gas fees:** ~$0.001 per transaction (vs $5-50 on Ethereum L1)
- **Coinbase ecosystem:** Native USDC, fiat on/off ramps
- **Ethereum security:** Settles to Ethereum L1
- **0xSplits + Safe both deployed on Base:** Full protocol support

## Setup

### 1. Install dependencies

```bash
cd sakala_treasury
pip install -r requirements.txt
```

### 2. Configure addresses

Edit `config.py`:
- Replace all `0xPLACEHOLDER_*` addresses with real wallet addresses
- Each split recipient needs its own Base wallet
- Each Safe owner needs their own EOA (externally owned account)

### 3. Set environment variables

```bash
# Deployer private key (wallet with ETH on Base for gas)
export SAKALA_DEPLOYER_KEY=0x...

# Optional: custom RPC endpoints
export BASE_SEPOLIA_RPC=https://sepolia.base.org
export BASE_MAINNET_RPC=https://mainnet.base.org
```

### 4. Deploy Safe multisig (first)

```bash
# Testnet (default)
python deploy_safe.py

# Dry run to verify config
python deploy_safe.py --dry-run

# Save the output Safe address, then:
export SAKALA_SAFE_ADDRESS=0x...
```

### 5. Deploy 0xSplits

```bash
# Testnet (default)
python deploy_split.py

# Dry run
python deploy_split.py --dry-run

# Save the output split address:
export SAKALA_SPLIT_ADDRESS=0x...
```

### 6. Monitor treasury

```bash
# One-time snapshot
python treasury_monitor.py

# JSON output for dashboard
python treasury_monitor.py --json

# Live watch (refresh every 30 seconds)
python treasury_monitor.py --watch 30

# Write JSON to file
python treasury_monitor.py --output treasury_status.json
```

## Switching to Mainnet

1. In `config.py`, set `DEPLOY_TO_MAINNET = True`
2. Fund your deployer wallet with ETH on Base mainnet
3. Verify all addresses are correct (mainnet addresses, not testnet)
4. Deploy Safe, then Split (same commands as above)
5. Import the Safe into https://app.safe.global

## Verification

After deployment, verify contracts on BaseScan:
- Safe: `https://basescan.org/address/<SAFE_ADDRESS>`
- Split: `https://app.splits.org/accounts/<SPLIT_ADDRESS>`

The Safe can be imported into the Safe web app:
- `https://app.safe.global/home?safe=base:<SAFE_ADDRESS>`

## How Funds Flow

1. **Deposit:** USDC sent to the Safe wallet address
2. **Approve:** Safe signers (3/5) approve transfer to Split contract
3. **Distribute:** Anyone calls `distribute()` on the Split contract
4. **Withdraw:** Each recipient calls `withdraw()` to claim their share

Steps 2-3 can be batched into a single Safe transaction.

## Security

- **No single point of failure:** 3/5 multisig means no one person can move funds
- **Immutable split logic:** Percentages enforced by smart contract, not trust
- **Transparent:** All transactions visible on BaseScan
- **Controller:** Only the Safe can modify the split configuration
- **Private keys never in code:** All keys via environment variables

## File Index

| File | Purpose |
|------|---------|
| `config.py` | All configuration (addresses, chain params, split %) |
| `deploy_safe.py` | Deploy Safe 3/5 multisig |
| `deploy_split.py` | Deploy 0xSplits PullSplit |
| `treasury_monitor.py` | Read balances, output table or JSON |
| `requirements.txt` | Python dependencies |
