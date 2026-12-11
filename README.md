# Perps Sentinel — Signal & Risk Terminal for Solana Perps and Prediction Markets

## Track

Solana Perps and Prediction Markets Hackathon (Solana Foundation) — main track.
Deadline: 2026-12-08. Judging to 2026-12-15.

## One-line pitch

A read-only signal and risk terminal that turns public Solana perp prices into
auditable paper positions — signal first, risk gate second, execution only on
paper, every decision replayable from its audit log.

## Problem

Perp and prediction-market traders on Solana drown in raw feeds: mark prices,
funding, open interest, implied probabilities. What is missing is not another
chart, but a disciplined decision layer: when does the market state justify a
position, how big, what invalidates it, and can every past call be audited
after the fact? Retail tools show prices and leave the discipline to the user.

## Solution

Perps Sentinel adapts a battle-tested BTC options signal engine (see
"Existing code disclosure") to Solana perpetuals and prediction markets:

1. **Signal** — a framework detector over public prices: trend frame (price vs
   moving averages), momentum (MACD-style histogram sign and slope), and
   volatility regime. Direction must agree across all three before a signal
   exists. No agreement, no signal — the engine is allowed to say "nothing".
2. **Risk gate** — every candidate intent passes hard gates before it may
   become a paper position: fixed paper stake ($10), max concurrent positions,
   daily entry cap, minimum data quality (fresh quotes, enough history bars),
   and a data-source liveness check. A failed gate records *why* in the audit
   log instead of silently dropping the signal.
3. **Paper execution** — intents fill against the live public price with a
   modelled spread/slippage charge. Positions carry entry, invalidation level,
   take-profit multiple, and trailing-peak retention, mirroring the exit
   discipline of the original engine.
4. **Performance audit** — every decision (signal, gate verdict, fill, exit,
   settlement) is appended to a JSON audit trail with timestamps and the exact
   inputs used, so any result can be replayed and falsified. Win rate and
   expectancy are computed only from settled paper positions, never estimated
   at entry.

The same decision core maps onto prediction markets by swapping the signal
inputs: implied probability replaces price, probability momentum replaces price
momentum, and the risk gate adds a calibration check (model probability vs
market probability gap must exceed a threshold before paper entry).

## Architecture

```
Public data (read-only)
  Solana RPC (mainnet-beta) / public price APIs (CoinGecko, Jupiter Price)
        |
        v
  Adapter: fetch + normalize -> MarketSnapshot (pure data, no logic)
        |
        v
  Signal engine: framework + momentum + volatility regime -> Signal | None
        |
        v
  Risk gate: stake cap / position cap / data quality / liveness
        | pass                              | fail
        v                                   v
  Paper executor (spread model)      Audit log: rejection reason
        |
        v
  Position tracker: invalidation / take-profit / trailing peak
        |
        v
  Audit JSON: every decision replayable; stats from settled positions only
```

Design invariants: the engine is pure logic (no I/O, no platform fields — a
new venue needs one adapter, engine and risk gate untouched); no real-money
path exists in this codebase (no signing, no key handling, no order
submission — paper only, by construction); data failure is a first-class
outcome (stale or missing quotes record `data_unavailable`, open nothing,
and never fabricate a price).

## Demo

`code/paper_engine.py` is the minimal runnable demo:

- Pulls live SOL/USD price history from a free public API (CoinGecko) and
  cross-checks chain liveness via the public Solana RPC (`getSlot`).
- Computes the framework/momentum signal on the fetched series.
- Runs the risk gate and, if it passes, opens a $10 paper position.
- Writes the full decision record as JSON.

Run: `python3 code/paper_engine.py` — output captured in `demo-output.txt`
(real run, real public data, paper positions only).

## Existing code disclosure

- Built during this hackathon (2026-12-05): `code/paper_engine.py` in full —
  Solana data adapter, signal simplification, risk gate, paper executor, audit
  output. Written for this submission; no third-party code copied.
- Pre-existing work adapted (ideas and discipline, not code copied verbatim):
  our BTC options strategy asset pack (`strategy-asset-pack`, built
  2026-12-03/04) — a platform-agnostic signal engine with backtest grid,
  walk-forward validation, paper A/B sampling, and 28 property tests. This
  submission re-implements its core decision pattern (framework + momentum
  agreement, hard risk gates, paper-only execution, audit-from-settled-only)
  in a compact Solana-native form. The original pack is a tool/education
  asset; it makes no return promises and contains no live-order path.
- AI assistance: this project was built with AI coding assistance under human
  direction; all strategy parameters and safety boundaries were set by the
  human operator.

## Roadmap after the hackathon

1. Drift / Jupiter Perps adapters (mark price, funding, open interest) so the
   signal reads venue-native perp data instead of spot proxies.
2. Prediction-market mode: probability-gap signal + calibration ledger.
3. Public dashboard: live paper book, settled-only statistics, downloadable
   audit trail. Property tests for every gate invariant, ported from the
   original pack's test discipline.

## Project status & monetization path (2026-12-11 review)

- Status: hackathon/bounty submission, paper-only engine live in this repo (last push 2026-12-06). No real orders are placed anywhere in this codebase.
- Monetization path: bounty/hackathon line — the submission itself, plus the strategy-asset-pack discipline it re-implements (tools and education only, no return promises).
- Promotion surface: this GitHub repo; no standalone domain yet. Strategy detail: [docs/STRATEGY.md](docs/STRATEGY.md). Recorded demo run: [docs/RESULTS.md](docs/RESULTS.md).
