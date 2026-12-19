#!/usr/bin/env python3
"""
Polymarket Wallet Auditor (Open-Source Single-Wallet CLI)
---------------------------------------------------------
Checks any Polymarket wallet (0x...) for hidden unrealized losses in open /
unredeemed positions, selective realization bias, and single-trade lottery luck.

Uses only the public Polymarket Data API v2 (no API key required).
Objective on-chain data only. Not financial advice (NFA).
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

DATA_API = "https://data-api.polymarket.com"
UNREALIZED_CAP = 0.25  # Flag if abs(open unrealized loss) > 25% of realized PnL


def make_session() -> requests.Session:
    s = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
    )
    adapter = HTTPAdapter(max_retries=retry)
    s.mount("https://", adapter)
    s.headers.update({"User-Agent": "PolymarketWalletAuditor/1.0"})
    return s


def fetch_positions(
    session: requests.Session,
    wallet: str,
    status: Optional[str],
    max_pages: int = 2,
    page_size: int = 50,
) -> List[dict]:
    items: List[dict] = []
    cursor: Optional[str] = None
    for _ in range(max_pages):
        params = {"user": wallet, "limit": str(page_size)}
        if status:
            params["status"] = status
            # Chronological DESC avoids API default REALIZED_PNL DESC survivorship bias
            params["sortBy"] = "TIMESTAMP"
            params["sortDirection"] = "DESC"
        if cursor:
            params["cursor"] = cursor
        resp = session.get(f"{DATA_API}/v2/positions", params=params, timeout=15)
        resp.raise_for_status()
        body = resp.json()
        batch = body.get("data", [])
        if not batch:
            break
        items.extend(batch)
        pag = body.get("pagination") or {}
        if not pag.get("has_more") or not pag.get("next_cursor"):
            break
        cursor = pag["next_cursor"]
    return items


def audit_wallet(wallet: str) -> dict:
    wallet = wallet.strip().lower()
    if not wallet.startswith("0x") or len(wallet) != 42:
        raise ValueError("Wallet must be a 42-character 0x... Ethereum/Polygon address.")

    session = make_session()
    closed = fetch_positions(session, wallet, status="CLOSED", max_pages=2, page_size=50)
    opens = fetch_positions(session, wallet, status=None, max_pages=1, page_size=50)

    open_unrealized = 0.0
    open_cnt = 0
    for p in opens:
        csize = float(p.get("current_size") or 0.0)
        upnl = float(p.get("unrealized_pnl") or 0.0)
        if csize > 0.0001 or abs(upnl) > 1.0:
            open_cnt += 1
            open_unrealized += upnl

    wins, losses = [], []
    for p in closed:
        rpnl = float(p.get("realized_pnl") or 0.0)
        if rpnl > 0.5:
            wins.append(rpnl)
        elif rpnl < -0.5:
            losses.append(rpnl)

    effective = len(wins) + len(losses)
    win_rate = (len(wins) / effective * 100.0) if effective > 0 else 0.0
    sum_win = sum(wins)
    sum_loss = abs(sum(losses))
    realized_pnl = sum_win - sum_loss
    profit_factor = (sum_win / sum_loss) if sum_loss > 1.0 else (99.0 if sum_win > 0 else 0.0)
    top1_share = (max(wins) / sum_win * 100.0) if sum_win > 0 else 100.0
    net_audited_pnl = realized_pnl + min(0.0, open_unrealized)

    flags: List[str] = []
    if effective < 15:
        flags.append(f"Low closed sample ({effective} < 15)")
    if win_rate < 65.0:
        flags.append(f"Closed win rate below 65% ({win_rate:.1f}%)")
    if profit_factor < 1.8:
        flags.append(f"Profit factor below 1.8 ({profit_factor:.2f})")
    if top1_share > 55.0:
        flags.append(f"Single-trade profit concentration ({top1_share:.1f}% > 55%)")
    if net_audited_pnl <= 0:
        flags.append(f"Net-negative after open unrealized losses (${net_audited_pnl:,.0f})")
    elif open_unrealized < 0 and realized_pnl > 0 and abs(open_unrealized) > realized_pnl * UNREALIZED_CAP:
        drag_pct = abs(open_unrealized) / realized_pnl * 100.0
        flags.append(f"Heavy hidden open loss (${open_unrealized:,.0f}, {drag_pct:.0f}% of realized PnL)")

    if any("open" in f.lower() or "net-negative" in f.lower() for f in flags):
        verdict = "HIDDEN-LOSS TRAP (FAIL)"
    elif not flags:
        verdict = "CLEAN SMART MONEY (PASS)"
    else:
        verdict = "WATCH / MARGINAL"

    return {
        "wallet": wallet,
        "verdict": verdict,
        "closed_sampled": len(closed),
        "effective_trades": effective,
        "win_rate_pct": round(win_rate, 2),
        "profit_factor": round(profit_factor, 2),
        "top1_profit_share_pct": round(top1_share, 2),
        "realized_pnl_usd": round(realized_pnl, 2),
        "open_positions_cnt": open_cnt,
        "open_unrealized_pnl_usd": round(open_unrealized, 2),
        "net_audited_pnl_usd": round(net_audited_pnl, 2),
        "flags": flags,
    }


def print_report(res: dict) -> None:
    print("=" * 64)
    print(f" Polymarket Wallet Audit : {res['wallet']}")
    print("=" * 64)
    print(f" Verdict                 : {res['verdict']}")
    print(f" Recent Closed Sampled   : {res['closed_sampled']} (effective: {res['effective_trades']})")
    print(f" Closed Win Rate         : {res['win_rate_pct']:.1f}%")
    print(f" Profit Factor           : {res['profit_factor']:.2f}")
    print(f" Top-1 Trade Share       : {res['top1_profit_share_pct']:.1f}%")
    print("-" * 64)
    print(f" Realized PnL (sampled)  : ${res['realized_pnl_usd']:+,.2f}")
    print(f" Open Positions ({res['open_positions_cnt']:>2})      : ${res['open_unrealized_pnl_usd']:+,.2f} (unrealized)")
    print(f" Net Audited PnL         : ${res['net_audited_pnl_usd']:+,.2f}")
    print("-" * 64)
    if res["flags"]:
        print(" Risk Flags:")
        for f in res["flags"]:
            print(f"   [!] {f}")
    else:
        print(" Risk Flags              : None (passed all strict filters)")
    print("=" * 64)
    print(" Free 24/7 automated leaderboard audit & funding radar:")
    print("   Telegram : https://t.me/smartmoney_arb_radar")
    print("   X        : https://x.com/SmartMoneyArb")


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit a Polymarket wallet for hidden unrealized losses.")
    parser.add_argument("wallet", help="Polygon wallet address (0x...)")
    parser.add_argument("--json", action="store_true", help="Output raw JSON instead of formatted report")
    args = parser.parse_args()

    try:
        res = audit_wallet(args.wallet)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        sys.exit(1)

    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print_report(res)


if __name__ == "__main__":
    main()
