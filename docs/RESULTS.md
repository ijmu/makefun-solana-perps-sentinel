# Results — recorded demo run (paper only)

Verbatim summary of `demo-output.txt` (run 2026-12-06T01:35:07Z). Paper positions only; `real_orders_placed: 0`.

| Field | Value |
|---|---|
| Mode | paper_only |
| Data source | binance-vision klines SOLUSDT 1h (120 bars) |
| Chain liveness | RPC ok, slot 477997976 |
| Signal | side=null, price 58.19, MA60 61.8143, DIF −0.7508, MACD hist 0.552, hourly vol 0.01611 |
| Decision | no_entry (`no_framework_momentum_agreement`: price below MA60 and DIF negative, but histogram positive — framework and momentum disagree) |
| Settled this run | paper-0001 |
| Book after run | 0 open; settled_n=1, wins=1, win_rate=1.0, net_pnl_usd=+62.7855 (paper) |

Reading: the single settled paper position is a sample of one — it demonstrates the audit trail (signal → gate failures → settled-only statistics), not a performance claim. This project makes no return promises.
