"""One pass of the network: watch, score, trade, report.

Usage: python -m bots.run_network --mode live|dry|watch
  watch: watchers only, no Alpaca calls
  dry:   watch + score + show what it would trade, no orders
  live:  places orders on the Alpaca PAPER account (paper endpoint is enforced in alpaca.py)
"""
import argparse
import os
from datetime import timedelta

from . import house_watcher, senate_watcher, insider_watcher, scorer, trader, report, weekly
from .common import RISK, append_jsonl, read_jsonl, load_json, save_json, log, now_utc, parse_iso

BOT = "network"


def collect():
    new = []
    for name, bot in (("house", house_watcher), ("senate", senate_watcher), ("insider", insider_watcher)):
        try:
            new.extend(bot.run())
        except Exception as e:  # noqa: BLE001  one broken watcher must not stop the others
            log(BOT, f"{name} watcher failed: {e}")
    known = {s["id"] for s in read_jsonl("signals.jsonl")}
    fresh = [s for s in new if s["id"] not in known]
    append_jsonl("signals.jsonl", fresh)
    log(BOT, f"{len(fresh)} new signals saved")
    return fresh


def candidates(all_signals):
    acted = set(load_json("acted.json", []))
    today = now_utc().date()
    out = []
    for s in all_signals:
        if s.get("side") != "buy" or s["id"] in acted:
            continue
        filed = parse_iso(s.get("filed_date")) or today
        limit = RISK["insider_max_signal_age_days"] if s["source"] == "insider" else RISK["congress_max_signal_age_days"]
        if (today - filed).days <= limit:
            out.append(s)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default=os.environ.get("MODE", "dry"), choices=["live", "dry", "watch"])
    mode = ap.parse_args().mode
    log(BOT, f"run start, mode={mode}")

    collect()
    all_signals = read_jsonl("signals.jsonl")
    cutoff = now_utc().date() - timedelta(days=60)
    recent = [s for s in all_signals if (parse_iso(s.get("filed_date")) or cutoff) >= cutoff]

    if mode == "watch":
        report.write(None, recent, [])
        return

    from .alpaca import Alpaca, market_is_open
    api = Alpaca()
    clusters = scorer.build_clusters(recent)
    records = scorer.member_record(read_jsonl("trades.jsonl"))

    # Score candidates (Lag Scorer needs prices: one quote per ticker)
    cands = candidates(recent)
    price_cache, ranked, decisions = {}, [], []
    for s in cands[:80]:
        t = s["ticker"]
        if t not in price_cache:
            price_cache[t] = api.last_price(t)
        now_p = price_cache[t]
        trade_d = parse_iso(s.get("trade_date"))
        then_p = s.get("price") or (api.close_on(t, trade_d) if trade_d else None)
        sc, reasons = scorer.score(s, clusters, records, now_p, then_p)
        decisions.append({"signal": s["id"], "ticker": t, "person": s.get("person"), "source": s["source"],
                          "score": sc, "reasons": reasons, "date": now_utc().date().isoformat()})
        if sc >= RISK["min_score_to_buy"] and now_p:
            ranked.append((s, sc, reasons, now_p))
    ranked.sort(key=lambda x: x[1], reverse=True)
    log(BOT, f"{len(cands)} candidates scored, {len(ranked)} cleared the bar of {RISK['min_score_to_buy']}")
    for s, sc, reasons, _ in ranked[:10]:
        log(BOT, f"  {sc:>3} {s['ticker']:<6} {s['source']:<8} {s.get('person', '')[:28]:<28} {'; '.join(reasons)}")

    live = mode == "live"
    events = []
    if market_is_open(api):
        sells = [s for s in recent if s.get("side") == "sell"]
        closed_now = trader.exits(api, live, sells)
        events += closed_now
        events += trader.enter(api, live, ranked, just_closed=closed_now)
    else:
        log(BOT, "market closed: scored only, no orders")

    if live:
        trader.record(events)
        # a signal is only retired once it was traded or scored below the bar
        acted = load_json("acted.json", [])
        traded = {e["signal"] for e in events if e.get("event") == "opened"}
        low = {d["signal"] for d in decisions if d["score"] < RISK["min_score_to_buy"]}
        save_json("acted.json", (acted + sorted(traded | low))[-20000:])
        logged = {d["signal"] for d in read_jsonl("decisions.jsonl")}
        append_jsonl("decisions.jsonl", [d for d in decisions if d["signal"] not in logged])

    report.write(api, recent, events)
    try:
        weekly.write(api)
    except Exception as e:  # noqa: BLE001  the tally must never stop trading
        log(BOT, f"weekly tally failed: {e}")
    log(BOT, "run complete")


if __name__ == "__main__":
    main()
