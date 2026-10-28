# MIBrainTrader

Phase 1 of the MIBrain trading network: follows Congress and corporate insider stock buys and trades them small on an **Alpaca paper account** (no real money). The full 35-bot roster lives in `MIBrain Trading Network Roster.pdf` in Doug's Google Drive Claude folder.

## What runs

GitHub Actions runs `bots/run_network.py` every 30 minutes on weekdays while markets can be open, plus one evening sweep.

| Roster # | Bot | File |
|---|---|---|
| 1 | House Watcher | `bots/house_watcher.py` |
| 2 | Senate Watcher | `bots/senate_watcher.py` |
| 4 | Insider Watcher (SEC Form 4) | `bots/insider_watcher.py` |
| 15, 16, 17, 22 | Member Profiler, Lag Scorer, Cluster Detector, Signal Scorer | `bots/scorer.py` |
| 27 to 31 | Position Sizer, Risk Governor, Executor, Exit Manager, Reconciler | `bots/trader.py` |
| 32 | Ledger | `data/*.jsonl` |
| 35 | Overseer report | `bots/report.py` writes `REPORT.md` |

## Rules (in `bots/common.py`, `RISK`)

- Buys only signals scoring 65+ out of 100. Size 1.5% to 3% of equity by score.
- Every buy is a bracket order: 8% stop loss, 20% take profit.
- Max 25 open positions, max 6 new buys a day, no new buys after a 3% down day.
- Exits after 45 days, or when the same insider or member files a sale.
- Kill switch: create a file named `data/KILL` and all new buys stop.
- `bots/alpaca.py` refuses to run against anything but the paper endpoint.

## Files

- `REPORT.md`: live scorecard (equity, P&L vs $100/day target, positions, latest decisions with reasons)
- `data/signals.jsonl`: every filing parsed
- `data/decisions.jsonl`: every score and why
- `data/trades.jsonl`: every open and close

## Run by hand

Actions tab, MIBrain Network, Run workflow: `dry` shows what it would buy, `live` places paper orders, `watch` only collects filings.

Tests: `python -m pytest -q`
