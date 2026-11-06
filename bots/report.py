"""Bot 35 (Overseer, reporting half): writes REPORT.md and the run summary."""
import os
from datetime import date
from zoneinfo import ZoneInfo

from .common import ROOT, load_json, save_json, read_jsonl, now_utc

START_EQUITY = 100_000.0
DAILY_TARGET = 100.0


def write(api, recent, events):
    lines = [f"# MIBrain Trading Network: Scorecard", "",
             f"_Updated {now_utc():%Y-%m-%d %H:%M} UTC. Paper account, no real money._", ""]
    if api is not None:
        try:
            acct = api.account()
            positions = api.positions()
        except Exception:  # noqa: BLE001
            acct, positions = None, []
        if acct:
            eq, last = float(acct["equity"]), float(acct["last_equity"])
            hist = load_json("equity.json", {})
            # key by the New York trading date, so an evening run after midnight UTC does not add a weekend day
            ny = now_utc().astimezone(ZoneInfo("America/New_York")).date()
            if ny.weekday() < 5:
                hist[ny.isoformat()] = eq
            hist = {k: v for k, v in hist.items() if date.fromisoformat(k).weekday() < 5}
            save_json("equity.json", hist)
            days_live = max(1, len(hist))
            total = eq - START_EQUITY
            lines += [
                "## Account",
                f"| Equity | Today | Since start | Avg per day | Target per day |",
                f"|---|---|---|---|---|",
                f"| ${eq:,.2f} | ${eq - last:+,.2f} | ${total:+,.2f} ({total / START_EQUITY:+.2%}) "
                f"| ${total / days_live:+,.2f} | ${DAILY_TARGET:,.0f} |", "",
            ]
        if positions:
            lines += ["## Open positions", "| Ticker | Qty | Entry | Now | P&L | Why |", "|---|---|---|---|---|---|"]
            meta = load_json("positions_meta.json", {})
            for p in sorted(positions, key=lambda x: x["symbol"]):
                m = meta.get(p["symbol"], {})
                lines.append(f"| {p['symbol']} | {p['qty']} | ${float(p['avg_entry_price']):,.2f} "
                             f"| ${float(p['current_price']):,.2f} | ${float(p['unrealized_pl']):+,.2f} "
                             f"| {m.get('source', '')} {m.get('person', '')} (score {m.get('score', '?')}) |")
            lines.append("")

    trades = read_jsonl("trades.jsonl")
    closed = [t for t in trades if t.get("event") == "closed"]
    wins = sum(1 for t in closed if (t.get("pnl") or 0) > 0)
    lines += ["## Track record",
              f"- Trades opened: {sum(1 for t in trades if t.get('event') == 'opened')}",
              f"- Trades closed: {len(closed)}" + (f" ({wins} winners)" if closed else ""), ""]

    buys = [s for s in recent if s.get("side") == "buy"]
    lines += ["## Signal intake (last 60 days)",
              f"- Congress buys: {sum(1 for s in buys if s['source'] == 'congress')}",
              f"- Insider buys: {sum(1 for s in buys if s['source'] == 'insider')}",
              f"- Sells tracked: {sum(1 for s in recent if s.get('side') == 'sell')}", ""]

    decisions = read_jsonl("decisions.jsonl")[-25:]
    if decisions:
        lines += ["## Latest decisions", "| Date | Ticker | Score | Who | Why |", "|---|---|---|---|---|"]
        for d in reversed(decisions):
            lines.append(f"| {d['date']} | {d['ticker']} | {d['score']} | {d.get('person', '')} "
                         f"| {'; '.join(d.get('reasons', []))} |")
        lines.append("")

    if events:
        lines += ["## This run"] + [f"- {e['event']} {e['ticker']} " + (f"(score {e.get('score')})" if e.get("score") else
                                    e.get("reason", "")) for e in events] + [""]

    text = "\n".join(lines)
    (ROOT / "REPORT.md").write_text(text)
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a") as f:
            f.write(text)
