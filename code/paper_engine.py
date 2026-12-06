#!/usr/bin/env python3
"""Perps Sentinel — minimal paper engine for Solana perps.

Read-only data in (public price API + public Solana RPC), paper decisions
out (JSON audit record). No keys, no signing, no real orders anywhere in
this file. Decision pattern adapted from our BTC options strategy asset
pack: framework + momentum must agree, hard risk gates, paper-only fills,
statistics from settled positions only.

Usage: python3 paper_engine.py
Writes: paper_positions.json (paper book, next to this file)
Prints: one JSON audit record for this run.
"""

import json
import math
import os
import statistics
import sys
import urllib.request
from datetime import datetime, timezone

# ---------------------------------------------------------------- config
SYMBOL = "SOLUSDT"               # SOL perp proxy via public spot klines
PAPER_STAKE_USD = 10.0           # fixed paper stake per position
MAX_OPEN_POSITIONS = 3
MIN_BARS = 60                    # data-quality gate: need this much history
TAKE_PROFIT_R = 2.5              # exit at 2.5x initial risk
TRAIL_KEEP = 0.75                # trailing exit keeps 75% of peak profit
BOOK_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "paper_positions.json")
BINANCE_VISION = "https://data-api.binance.vision/api/v3/klines"
COINGECKO = ("https://api.coingecko.com/api/v3/coins/solana/market_chart"
             "?vs_currency=usd&days=3")
SOLANA_RPC = "https://api.mainnet-beta.solana.com"
UA = {"User-Agent": "perps-sentinel-paper/0.1 (read-only demo)"}


# ---------------------------------------------------------------- data
def http_json(url, payload=None, timeout=20):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = dict(UA)
    if data:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def fetch_closes():
    """Hourly closes for SOL. Returns (closes, source) or (None, reason)."""
    try:
        url = f"{BINANCE_VISION}?symbol={SYMBOL}&interval=1h&limit=120"
        rows = http_json(url)
        closes = [float(r[4]) for r in rows]
        if len(closes) >= MIN_BARS:
            return closes, "binance-vision klines SOLUSDT 1h"
    except Exception as exc:  # fall through to the second public source
        primary_error = str(exc)
    else:
        primary_error = "insufficient bars"
    try:
        doc = http_json(COINGECKO)
        closes = [float(p[1]) for p in doc.get("prices", [])]
        if len(closes) >= MIN_BARS:
            return closes, "coingecko market_chart solana"
        return None, f"coingecko insufficient bars ({len(closes)})"
    except Exception as exc:
        return None, f"binance-vision: {primary_error}; coingecko: {exc}"


def solana_liveness():
    """Read-only chain check: current slot from the public RPC."""
    try:
        doc = http_json(SOLANA_RPC, {"jsonrpc": "2.0", "id": 1,
                                     "method": "getSlot"})
        return {"rpc_ok": True, "slot": doc.get("result")}
    except Exception as exc:
        return {"rpc_ok": False, "error": str(exc)}


# ---------------------------------------------------------------- signal
def ema_series(values, period):
    k = 2.0 / (period + 1)
    out, cur = [], values[0]
    for v in values:
        cur = v * k + cur * (1 - k)
        out.append(cur)
    return out


def evaluate_signal(closes):
    """Framework + momentum agreement, simplified from the strategy pack.

    Bullish frame: price above its 60-bar mean and DIF > 0 and MACD
    histogram > 0. Bearish is the mirror. Anything else: no signal.
    """
    price = closes[-1]
    ma60 = statistics.fmean(closes[-60:])
    ema12, ema26 = ema_series(closes, 12), ema_series(closes, 26)
    dif = [a - b for a, b in zip(ema12, ema26)]
    dea = ema_series(dif, 9)
    hist = dif[-1] - dea[-1]
    returns = [math.log(closes[i] / closes[i - 1])
               for i in range(1, len(closes))]
    vol = statistics.pstdev(returns[-24:])  # hourly log-return stdev
    detail = {"price": round(price, 4), "ma60": round(ma60, 4),
              "dif": round(dif[-1], 4), "macd_hist": round(hist, 4),
              "hourly_vol": round(vol, 5)}
    if price > ma60 and dif[-1] > 0 and hist > 0:
        return "long", detail
    if price < ma60 and dif[-1] < 0 and hist < 0:
        return "short", detail
    return None, detail


# ---------------------------------------------------------------- book
def load_book():
    if os.path.exists(BOOK_PATH):
        with open(BOOK_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    return {"positions": []}


def save_book(book):
    with open(BOOK_PATH, "w", encoding="utf-8") as fh:
        json.dump(book, fh, indent=2)


def settle_open_positions(book, price, now):
    """Exit rules: invalidation, 2.5R take-profit, 75% peak trailing."""
    settled = []
    for pos in book["positions"]:
        if pos["status"] != "open":
            continue
        sign = 1 if pos["side"] == "long" else -1
        pnl_r = sign * (price - pos["entry"]) / pos["risk_unit"]
        pos["peak_r"] = max(pos["peak_r"], pnl_r)
        reason = None
        if pnl_r <= -1.0:
            reason = "invalidated"
        elif pnl_r >= TAKE_PROFIT_R:
            reason = "take_profit"
        elif pos["peak_r"] >= 1.0 and pnl_r <= pos["peak_r"] * TRAIL_KEEP:
            reason = "trailing_peak"
        if reason:
            pos.update(status="settled", exit_price=round(price, 4),
                       exit_reason=reason, exit_time=now,
                       pnl_usd=round(pnl_r * pos["stake_usd"], 4))
            settled.append(pos["id"])
    return settled


def settled_stats(book):
    done = [p for p in book["positions"] if p["status"] == "settled"]
    wins = [p for p in done if p["pnl_usd"] > 0]
    return {"settled_n": len(done), "wins": len(wins),
            "win_rate": round(len(wins) / len(done), 3) if done else None,
            "net_pnl_usd": round(sum(p["pnl_usd"] for p in done), 4)}


# ---------------------------------------------------------------- main
def main():
    now = datetime.now(timezone.utc).isoformat()
    record = {"run_time_utc": now, "mode": "paper_only",
              "real_orders_placed": 0}
    closes, source = fetch_closes()
    record["chain"] = solana_liveness()
    if closes is None:
        record.update(decision="data_unavailable", detail=source)
        print(json.dumps(record, indent=2))
        return 0
    record["data_source"] = source
    record["bars"] = len(closes)

    book = load_book()
    price = closes[-1]
    record["settled_this_run"] = settle_open_positions(book, price, now)

    side, detail = evaluate_signal(closes)
    record["signal"] = {"side": side, **detail}

    open_n = sum(1 for p in book["positions"] if p["status"] == "open")
    gate_failures = []
    if side is None:
        gate_failures.append("no_framework_momentum_agreement")
    if open_n >= MAX_OPEN_POSITIONS:
        gate_failures.append("max_open_positions")
    if not record["chain"]["rpc_ok"]:
        gate_failures.append("solana_rpc_unreachable")
    if any(p["status"] == "open" and p["side"] == side
           for p in book["positions"]):
        gate_failures.append("same_side_already_open")

    if gate_failures:
        record.update(decision="no_entry", gate_failures=gate_failures)
    else:
        risk_unit = max(detail["hourly_vol"] * price * 1.5, price * 0.002)
        pos = {"id": f"paper-{len(book['positions']) + 1:04d}",
               "side": side, "entry": round(price, 4),
               "entry_time": now, "stake_usd": PAPER_STAKE_USD,
               "risk_unit": round(risk_unit, 4),
               "invalidation": round(price - risk_unit if side == "long"
                                     else price + risk_unit, 4),
               "take_profit": round(price + risk_unit * TAKE_PROFIT_R
                                    if side == "long"
                                    else price - risk_unit * TAKE_PROFIT_R, 4),
               "peak_r": 0.0, "status": "open",
               "signal_inputs": detail}
        book["positions"].append(pos)
        record.update(decision="paper_position_opened", position=pos)

    save_book(book)
    record["book"] = {"open_positions":
                      sum(1 for p in book["positions"]
                          if p["status"] == "open"),
                      "stats_from_settled_only": settled_stats(book)}
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
