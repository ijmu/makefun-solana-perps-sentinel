# Strategy — framework + momentum agreement with hard risk gates

Source of truth: `code/paper_engine.py`. This page restates its rules; if the two ever disagree, the code wins.

## Data in (read-only)
- SOLUSDT 1h klines from Binance Vision (`data-api.binance.vision`), falling back to CoinGecko `market_chart` (3 days). Fewer than 60 bars = data unavailable, no decision.
- Solana liveness: `getSlot` on the public mainnet RPC. RPC unreachable blocks entry.

## Signal (all three must agree)
- Long: price > MA60 **and** DIF (EMA12 − EMA26) > 0 **and** MACD histogram > 0.
- Short: the mirror (price < MA60, DIF < 0, histogram < 0).
- Anything else: no signal. Hourly volatility = stdev of the last 24 hourly log returns.

## Risk gates (any failure = no entry, recorded in the audit JSON)
- `no_framework_momentum_agreement` — signal is null.
- `max_open_positions` — already 3 paper positions open.
- `solana_rpc_unreachable` — chain liveness check failed.
- `same_side_already_open` — a same-side paper position is already open.

## Paper book rules
- Fixed paper stake: $10 per position. Risk unit = max(1.5 × hourly_vol × price, 0.2% × price).
- Exits: invalidation at −1R; take-profit at +2.5R; trailing exit keeps 75% of peak profit once peak ≥ 1R.
- Statistics are computed from settled positions only (settled_n, wins, win_rate, net_pnl_usd) — open positions never flatter the numbers.

## Safety boundary
No keys, no signing, no real orders anywhere in this file. `real_orders_placed` is 0 in every audit record by construction.
