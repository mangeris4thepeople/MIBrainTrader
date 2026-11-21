"""Weekly tally bot: everything that happened this trading week, sliced the ways a rebuild needs.

Writes WEEKLY.md (this week, plus lifetime) and data/weekly/<year>-W<week>.json after every live run,
so the Saturday review always has the full week in one place.
"""
import json
from collections import defaultdict
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from .sectors import sectors_for
from .common import ROOT, DATA, RISK, load_json, read_jsonl, now_utc

DAILY_TARGET = 100.0


def ny_today():
    return now_utc().astimezone(ZoneInfo("America/New_York")).date()


def week_bounds(d):
    mon = d - timedelta(days=d.weekday())
    return mon, mon + timedelta(days=4)


def band(score):
    if score is None:
        return "unknown"
    if score >= 85:
        return "85+"
    if score >= 75:
        return "75-84"
    return "65-74"


def role_kind(role, source):
    if source == "congress":
        return "Congress"
    r = (role or "").lower()
    if any(k in r for k in ("ceo", "chief executive", "cfo", "chief financial", "president", "chair", "coo")):
        return "Senior exec"
    if "director" in r:
        return "Director"
    if "10%" in r:
        return "10% owner"
    return "Other officer" if r else "Unknown"


def spy_week_close(api, mon, fri):
    """SPY change for the week from daily closes: last close before Monday to the latest close this week.

    market.json only has days the network ran, so a week with missed runs understates the move
    (W47: Nov 18 to 20 recorded -5.63%, the real Fri to Fri close was about -8.6%).
    """
    if api is None:
        return None
    try:
        start = api.close_on("SPY", mon - timedelta(days=3))
        end = None
        for back in range(5):
            d = fri - timedelta(days=back)
            if d < mon:
                break
            end = api.close_on("SPY", d)
            if end:
                break
    except Exception:  # noqa: BLE001
        return None
    if not start or not end:
        return None
    return round(end / start - 1, 4)


def tally(opened, closed, cancels, blocks, open_pos, all_opened=None):
    """Aggregate one period. open_pos: {ticker: unrealized P&L} for positions still open.
    all_opened: every opened event, so a trade closed this week but opened earlier keeps its score and source."""
    by_open = {}
    for o in sorted(all_opened or opened, key=lambda x: x.get("date", "")):
        by_open[o["ticker"]] = o
    t = {"opened": len(opened), "closed": len(closed), "cancelled": len(cancels)}
    pnls = [c["pnl"] for c in closed if c.get("pnl") is not None]
    wins, losses = [p for p in pnls if p > 0], [p for p in pnls if p <= 0]
    t.update({
        "wins": len(wins), "losses": len(losses),
        "win_rate": round(len(wins) / len(pnls), 3) if pnls else None,
        "avg_win": round(sum(wins) / len(wins), 2) if wins else None,
        "avg_loss": round(sum(losses) / len(losses), 2) if losses else None,
        "realized": round(sum(pnls), 2),
        "unrealized_open": round(sum(open_pos.get(o["ticker"], 0) for o in opened if o["ticker"] in open_pos), 2),
    })
    exits = defaultdict(int)
    for c in closed:
        p = c.get("pnl")
        exits["take profit" if (p or 0) > 0 and "stop or target" in (c.get("reason") or "") else
              "stop loss" if "stop or target" in (c.get("reason") or "") else (c.get("reason") or "other")] += 1
    t["exits"] = dict(exits)

    def slice_by(keyfn):
        out = defaultdict(lambda: {"opened": 0, "closed": 0, "wins": 0, "realized": 0.0, "open_pnl": 0.0})
        for o in opened:
            k = keyfn(o)
            out[k]["opened"] += 1
            out[k]["open_pnl"] = round(out[k]["open_pnl"] + open_pos.get(o["ticker"], 0), 2)
        for c in closed:
            o = by_open.get(c["ticker"], c)
            # the opening that preceded this close
            o = o if o.get("date", "") <= c.get("date", "") else c
            k = keyfn(o)
            out[k]["closed"] += 1
            if (c.get("pnl") or 0) > 0:
                out[k]["wins"] += 1
            out[k]["realized"] = round(out[k]["realized"] + (c.get("pnl") or 0), 2)
        return dict(out)

    t["by_score"] = slice_by(lambda o: band(o.get("score")))
    t["by_source"] = slice_by(lambda o: o.get("source") or "unknown")
    t["by_role"] = slice_by(lambda o: role_kind(o.get("role"), o.get("source")))
    t["by_sector"] = slice_by(lambda o: o.get("sector") or "Unknown")
    reasons = defaultdict(int)
    for b in blocks:
        reasons[b["reason"].split(":")[0].split(" (")[0]] += 1
    t["blocked"] = dict(reasons)
    return t


def table(title, d):
    rows = [f"**{title}**", "", "| | Opened | Closed | Wins | Realized | Open P&L |", "|---|---|---|---|---|---|"]
    for k, v in sorted(d.items(), key=lambda kv: -kv[1]["opened"]):
        rows.append(f"| {k} | {v['opened']} | {v['closed']} | {v['wins']} | ${v['realized']:+,.2f} | ${v['open_pnl']:+,.2f} |")
    return rows + [""]


def write(api=None):
    trades = read_jsonl("trades.jsonl")
    blocks = read_jsonl("blocks.jsonl")
    equity = load_json("equity.json", {})
    market = load_json("market.json", {})
    open_pos = {}
    if api is not None:
        try:
            open_pos = {p["symbol"]: float(p["unrealized_pl"]) for p in api.positions()}
        except Exception:  # noqa: BLE001
            pass

    # look up any sector not yet cached (SEC EDGAR, once per ticker), then fill older opened events
    sectors_for([t["ticker"] for t in trades if t.get("event") == "opened"])
    sectors = load_json("sectors.json", {})
    # opened events written before sectors and roles were tracked get them from the cache and the signal log
    roles = {s["id"]: s.get("role") for s in read_jsonl("signals.jsonl") if s.get("role")}
    for t in trades:
        if t.get("event") == "opened":
            t.setdefault("sector", None)
            t["sector"] = t["sector"] or sectors.get(t["ticker"], {}).get("sector", "Unknown")
            t["role"] = t.get("role") or roles.get(t.get("signal"))

    mon, fri = week_bounds(ny_today())
    inweek = lambda d: d and mon.isoformat() <= d[:10] <= fri.isoformat()  # noqa: E731
    wk = lambda ev: [t for t in trades if t.get("event") == ev and inweek(t.get("date"))]  # noqa: E731
    all_ = lambda ev: [t for t in trades if t.get("event") == ev]  # noqa: E731

    days = sorted(k for k in equity if inweek(k))
    prior = sorted(k for k in equity if k < mon.isoformat())
    start_eq = equity[prior[-1]] if prior else 100_000.0
    end_eq = equity[days[-1]] if days else start_eq
    spy_days = [market[k] for k in sorted(market) if inweek(k)]
    spy_week = 1.0
    for x in spy_days:
        spy_week *= 1 + x
    spy_close = spy_week_close(api, mon, fri)

    week = {
        "week": f"{mon.isocalendar()[0]}-W{mon.isocalendar()[1]:02d}",
        "from": mon.isoformat(), "to": fri.isoformat(), "trading_days": len(days),
        "start_equity": start_eq, "end_equity": end_eq, "pnl": round(end_eq - start_eq, 2),
        "target": DAILY_TARGET * len(days), "daily_equity": {k: equity[k] for k in days},
        "spy_daily": {k: market[k] for k in sorted(market) if inweek(k)},
        "spy_week_approx": round(spy_week - 1, 4) if spy_days else None,
        "spy_week_close": spy_close,
        "risk_settings": RISK,
        **tally(wk("opened"), wk("closed"), wk("cancelled"), [b for b in blocks if inweek(b.get("date"))], open_pos, all_("opened")),
    }
    life = tally(all_("opened"), all_("closed"), all_("cancelled"), blocks, open_pos)
    life["pnl"] = round((list(equity.values())[-1] if equity else 100_000.0) - 100_000.0, 2)
    life["trading_days"] = len(equity)

    (DATA / "weekly").mkdir(exist_ok=True)
    (DATA / "weekly" / f"{week['week']}.json").write_text(json.dumps({"week": week, "lifetime": life}, indent=1))

    def section(name, t, extra):
        wr = f"{t['win_rate']:.0%}" if t["win_rate"] is not None else "n/a"
        lines = [f"## {name}", ""] + extra + [
            f"- Trades opened {t['opened']}, closed {t['closed']} ({t['wins']} wins, {t['losses']} losses, win rate {wr}), "
            f"entries cancelled {t['cancelled']}",
            f"- Average win {('$%+.2f' % t['avg_win']) if t['avg_win'] is not None else 'n/a'}, "
            f"average loss {('$%+.2f' % t['avg_loss']) if t['avg_loss'] is not None else 'n/a'}, realized ${t['realized']:+,.2f}",
            f"- Exits: {', '.join(f'{k} {v}' for k, v in t['exits'].items()) or 'none'}",
            f"- Blocked buys: {', '.join(f'{k} {v}' for k, v in t['blocked'].items()) or 'none'}", ""]
        for title, key in (("By score", "by_score"), ("By source", "by_source"),
                           ("By insider type", "by_role"), ("By sector", "by_sector")):
            lines += table(title, t[key])
        return lines

    if week["spy_week_close"] is not None:
        spy_txt = f"{week['spy_week_close']:+.2%} (Friday to Friday close)"
    elif week["spy_week_approx"] is not None:
        spy_txt = f"{week['spy_week_approx']:+.2%} (approx, only days the network ran: {len(spy_days)})"
    else:
        spy_txt = "n/a"
    text = ["# MIBrain Weekly Tally", "",
            f"_Updated {now_utc():%Y-%m-%d %H:%M} UTC. Paper account. Raw data: data/weekly/{week['week']}.json_", ""]
    text += section(f"This week ({week['from']} to {week['to']})", week, [
        f"- P&L ${week['pnl']:+,.2f} over {week['trading_days']} trading days vs target ${week['target']:,.0f}",
        f"- S&P 500 (SPY) this week: {spy_txt}"])
    text += section("Since start", life, [
        f"- P&L ${life['pnl']:+,.2f} over {life['trading_days']} trading days "
        f"vs target ${DAILY_TARGET * life['trading_days']:,.0f}"])
    (ROOT / "WEEKLY.md").write_text("\n".join(text))
