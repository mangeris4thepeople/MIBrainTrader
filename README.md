# MIBrainTrader

Phase 1 of the MIBrain trading network: follows Congress and corporate insider stock buys and trades them small on an **Alpaca paper account** (no real money). Part of a planned 35-bot network.

## What runs

GitHub Actions starts one session run each weekday morning. It stays alive through market hours, runs `bots/run_network.py` every 15 minutes, and starts its own successor before GitHub's 6 hour job limit. Several backup start times cover a dropped schedule, and an evening run picks up filings that land after the close.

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

- Buys only signals scoring 75+ out of 100 (65+ until 2026-12-05). A buy scoring 75 to 84 is 2% of equity, 85+ is 1% (85+ was 3% until 2026-12-05 and 2% until 2026-12-19).
- Every buy is a bracket order: 8% stop loss, 20% take profit.
- Max 25 open positions, max 6 new buys a day, no new buys after a 3% down day.
- Money cap: at most $40,000 in stocks at once (held plus buys still waiting to fill). A buy that would pass it is skipped and logged.
- Exits after 45 days, or when the same insider or member files a sale.
- Red-day brake: no new buys while the S&P 500 (SPY) is down 1% or more on the day.
- Sector cap: at most 2 positions per sector (SEC industry code), held plus bought today.
- 7-day cooldown before re-buying a stock that just lost money. Entries are limit orders capped 1.5% over the quote; unfilled after 30 minutes, cancelled.
- Kill switch: create a file named `data/KILL` and all new buys stop.
- `bots/alpaca.py` refuses to run against anything but the paper endpoint.

## Files

- `REPORT.md`: live scorecard (equity, P&L vs $100/day target, positions, latest decisions with reasons)
- `data/signals.jsonl`: every filing parsed
- `data/decisions.jsonl`: every score and why
- `data/trades.jsonl`: every open, close and cancelled entry
- `data/blocks.jsonl`: every buy the rules stopped, and why
- `WEEKLY.md` and `data/weekly/<week>.json`: the weekly tally (by score, source, insider type, sector; wins, losses, exits, blocks, market move) that the Saturday review uses to retune the rules

## Run by hand

Actions tab, MIBrain Network, Run workflow: `dry` shows what it would buy, `live` places paper orders, `watch` only collects filings.

Tests: `python -m pytest -q`
