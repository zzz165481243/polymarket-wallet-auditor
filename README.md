# Polymarket Wallet Auditor

**Zero-cost Python CLI to audit any Polymarket wallet (`0x...`) for hidden unrealized losses, selective realization bias, and single-trade lottery luck.**

> Why this exists: Sorting the Polymarket leaderboard by PnL or 90%+ closed win rate is a classic trap. Across **223 leaderboard wallets** continuously re-audited over **20 consecutive UTC days**, **104 wallets (46.6%)** carried **$83.0M in combined open/unredeemed unrealized losses** — leaving **59 actually net-negative** once open exposure is counted. Only **26 (11.7%)** passed strict net-PnL checks.

![Polymarket Top 223 Leaderboard Audit - Day 20](assets/polymarket_audit_day20.png)

---

## What It Checks

Uses only the public **Polymarket Data API v2** (no API key required):

1. **Chronological Closed History (`TIMESTAMP DESC`)** — avoids the default `REALIZED_PNL DESC` sort trap that inflates win rates to a fake 100%.
2. **Hidden Open / Unredeemed Losses** — flags any wallet whose open unrealized losses exceed **25% of realized PnL** or flip net audited PnL negative.
3. **Single-Trade Lottery Filter** — flags wallets where the single largest winning position accounts for **> 55%** of total realized profit.
4. **Statistical Sanity** — requires **≥ 15** effective closed trades, **≥ 65%** closed win rate, and **Profit Factor ≥ 1.8**.

---

## Quick Start

```bash
git clone https://github.com/zzz165481243/polymarket-wallet-auditor.git
cd polymarket-wallet-auditor
pip install -r requirements.txt

# Audit any Polymarket wallet address
python audit_wallet.py 0x5628...your_target_wallet...

# Or output JSON for pipelines/bots
python audit_wallet.py 0x5628...your_target_wallet... --json
```

### Example Output

```text
================================================================
 Polymarket Wallet Audit : 0x5628...abbc
================================================================
 Verdict                 : CLEAN SMART MONEY (PASS)
 Recent Closed Sampled   : 100 (effective: 100)
 Closed Win Rate         : 99.0%
 Profit Factor           : 99.00
 Top-1 Trade Share       : 11.4%
----------------------------------------------------------------
 Realized PnL (sampled)  : +$1,757,847.00
 Open Positions (12)     : +$27,374.00 (unrealized)
 Net Audited PnL         : +$1,757,847.00
----------------------------------------------------------------
 Risk Flags              : None (passed all strict filters)
================================================================
```

---

## 20-Day Out-of-Sample Benchmark (223 Leaderboard Wallets)

| Audit Classification | Wallets | Share | Combined Open Unrealized PnL |
| :--- | ---: | ---: | ---: |
| **Verified Smart Money (Tier S + A)** | 26 | 11.7% | -$4.43M |
| **Low Sample / Marginal (Tier B + WATCH)** | 93 | 41.7% | -$9.10M |
| **Hidden-Loss Traps (GAMBLER)** | 104 | 46.6% | **-$82.99M** (59 net-negative) |

---

## Free Automated Feeds & Full Out-of-Sample Dataset

This repository contains the standalone single-wallet CLI checker. If you want automated 24/7 monitoring or historical survivorship-bias-free research data:

- **Free Telegram Radar (6h digests + daily charts):** [t.me/smartmoney_arb_radar](https://t.me/smartmoney_arb_radar)
- **Daily Visual Audit Charts on X:** [@SmartMoneyArb](https://x.com/SmartMoneyArb)
- **Cross-Exchange Perp Arb Fee Rebate (OKX):** [OKX Perps Fee Discount](https://www.okx.com/join/I2WYXAYX)
- **Full Historical SQLite Dataset (30d / 90d):** Includes daily re-audited snapshots of dropped wallets (zero survivorship bias), 7,200+ archived Tier S/A orders, and 480+ hourly live L1 bid/ask funding-basis snapshots across OKX, Bitget & Hyperliquid. Reach out via [@SmartMoneyArb](https://x.com/SmartMoneyArb) or Telegram `@smartmoney_arb_radar` for early access.

---

*Disclaimer: Objective on-chain and market microstructure data only. Nothing in this repository is financial advice (NFA).*
