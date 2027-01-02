"""Bots 27 to 31: Position Sizer, Risk Governor, Executor, Exit Manager, Reconciler (Alpaca paper)."""
import math
from datetime import datetime, timedelta

from .sectors import sectors_for
from .common import RISK, DATA, load_json, save_json, append_jsonl, read_jsonl, log, now_utc, parse_iso, today_str

BOT = "trader"


def size_pct(score):
    # highest floor first, so the order of the table in RISK can never pick the wrong size
    for floor, pct in sorted(RISK["size_pct_by_score"], reverse=True):
        if score >= floor:
            return pct
    return 0


def governor_blocks(acct, positions, buys_today):
    """Risk Governor. Returns a reason string when no new buys are allowed, else None."""
    if (DATA / "KILL").exists():
        return "kill switch file data/KILL is present"
    equity, last = float(acct["equity"]), float(acct["last_equity"])
    if last and equity < last * (1 - RISK["daily_loss_halt_pct"]):
        return f"daily loss limit hit ({equity / last - 1:.1%})"
    if len(positions) >= RISK["max_open_positions"]:
        return "max open positions reached"
    if buys_today >= RISK["max_new_buys_per_day"]:
        return "max new buys for today reached"
    if acct.get("trading_blocked") or acct.get("account_blocked"):
        return "account is blocked"
    return None


def exits(api, live, sell_signals):
    """Exit Manager: time stop, and follow the insider or member out when they file a sale."""
    meta = load_json("positions_meta.json", {})
    held = {p["symbol"]: p for p in api.positions()}
    sellers = {}
    for s in sell_signals:
        sellers.setdefault(s["ticker"], set()).add(s.get("person"))
    events = []
    # Reconciler: a stock still held with no tracking (an exit that did not go through) is tracked
    # again from its last "opened" entry, so the time stop and sale exits keep working on it.
    # Stocks with no opened entry (the SPAC leftover) are left alone.
    ledger = read_jsonl("trades.jsonl")
    for sym in held:
        if sym in meta:
            continue
        last_open = max((i for i, t in enumerate(ledger) if t.get("ticker") == sym and t.get("event") == "opened"),
                        default=None)
        last_close = max((i for i, t in enumerate(ledger) if t.get("ticker") == sym and t.get("event") == "closed"),
                         default=-1)
        if last_open is not None and last_open > last_close:
            o = ledger[last_open]
            meta[sym] = {"date": o.get("date"), "person": o.get("person"), "source": o.get("source"),
                         "score": o.get("score"), "signal": o.get("signal"), "entry": o.get("price"),
                         "qty": o.get("qty")}
            log(BOT, f"RECONCILE {sym}: held but untracked, tracking again from {o.get('date')}")
    # entries are limit orders; one still unfilled after 30 minutes means the price ran away: cancel it
    for o in api.open_orders():
        if o.get("side") == "buy" and float(o.get("filled_qty") or 0) == 0 and o.get("symbol") not in held:
            age_min = (now_utc() - datetime.fromisoformat(o["created_at"].replace("Z", "+00:00"))).total_seconds() / 60
            if age_min > 30:
                log(BOT, f"CANCEL unfilled entry {o['symbol']} (limit {o.get('limit_price')}, {age_min:.0f} min old)")
                if live:
                    api.cancel_order(o["id"])
                    meta.pop(o["symbol"], None)
                events.append({"event": "cancelled", "ticker": o["symbol"], "date": today_str(),
                               "limit": o.get("limit_price"), "age_min": round(age_min), "dry_run": not live})
    pending = {o["symbol"] for o in api.open_orders()}
    for sym, m in list(meta.items()):
        if sym in held:
            # P&L from the real fill, not the pre-trade quote
            m["entry"] = round(float(held[sym]["avg_entry_price"]), 4)
        if sym not in held:
            if sym in pending:
                continue  # buy not filled yet: still working, not closed
            # Reconciler: the bracket stop or target closed it. Price the exit from the fill.
            exit_px = api.last_sell_fill(sym)
            pnl = round((exit_px - m["entry"]) * m["qty"], 2) if exit_px and m.get("entry") and m.get("qty") else None
            detail = getattr(api, "last_exit_detail", None) if exit_px else None
            log(BOT, f"CLOSED {sym} by bracket: exit {exit_px}, P&L {pnl}, order {detail}")
            events.append({"event": "closed", "ticker": sym, "person": m.get("person"),
                           "reason": "stop or target hit" if exit_px else "no position found (order never filled)",
                           "pnl": pnl, "exit": exit_px, "date": today_str(), "entry": m.get("entry"),
                           "order": detail})
            if live:
                meta.pop(sym)
            continue
        p = held[sym]
        age = (now_utc().date() - (parse_iso(m.get("date")) or now_utc().date())).days
        reason = None
        if age >= RISK["max_hold_days"]:
            reason = f"time stop ({age} days)"
        elif m.get("person") in sellers.get(sym, set()):
            reason = f"{m.get('person')} filed a sale"
        if reason:
            pnl = float(p.get("unrealized_pl") or 0)
            log(BOT, f"EXIT {sym}: {reason}, P&L ${pnl:,.2f}" + ("" if live else " (dry run)"))
            if live:
                status = api.close_position(sym)
                if not status or status >= 300:
                    # the sell did not go through: keep tracking it and try again next run
                    log(BOT, f"EXIT FAILED {sym}: sell refused (HTTP {status}), will retry next run")
                    continue
                meta.pop(sym)
            events.append({"event": "closed", "ticker": sym, "person": m.get("person"), "reason": reason,
                           "pnl": pnl, "date": today_str(), "entry": m.get("entry"), "dry_run": not live})
    if live:
        save_json("positions_meta.json", meta)
    return events


def _log_blocks(blocks):
    """Write each blocked buy once per day per stock and rule, however many runs see it."""
    key = lambda b: (b["date"], b["ticker"], b["reason"].split(":")[0].split(" (")[0])
    seen = {key(b) for b in read_jsonl("blocks.jsonl") if b.get("reason") and b.get("date") == today_str()}
    fresh = []
    for b in blocks:
        if key(b) not in seen:
            seen.add(key(b))
            fresh.append(b)
    append_jsonl("blocks.jsonl", fresh)


def enter(api, live, ranked, just_closed=None):
    """Executor: place bracket buys for the top-scored signals the Risk Governor allows.

    just_closed: close events from this same run (from exits()). They are not in trades.jsonl
    yet, so without them a stock stopped out minutes ago could be bought straight back.
    """
    acct = api.account()
    positions = api.positions()
    held = {p["symbol"] for p in positions} | {o["symbol"] for o in api.open_orders()}
    meta = load_json("positions_meta.json", {})
    trades_today = [t for t in load_json("buys_by_day.json", {}).get(today_str(), [])]
    # cooldown: no re-buy of a ticker that was just closed at a loss
    cutoff = (now_utc().date() - timedelta(days=RISK["reentry_cooldown_days"])).isoformat()
    cooling = {t["ticker"] for t in read_jsonl("trades.jsonl")
               if t.get("event") == "closed" and (t.get("pnl") or 0) < 0 and t.get("date", "") >= cutoff}
    cooling |= {t["ticker"] for t in (just_closed or [])
                if t.get("event") == "closed" and (t.get("pnl") or 0) < 0}
    events, blocks = [], []
    equity = float(acct["equity"])
    # Money cap: what is already in stocks, plus buy orders still waiting to fill
    invested = sum(abs(float(p.get("market_value") or 0)) for p in positions)
    invested += sum(float(o.get("qty") or 0) * float(o.get("limit_price") or 0)
                    for o in api.open_orders() if o.get("side") == "buy")

    def blocked(sig, sc, why):
        log(BOT, f"skip {sig['ticker']}: {why}")
        blocks.append({"date": today_str(), "ticker": sig["ticker"], "score": sc, "source": sig["source"],
                       "person": sig.get("person"), "reason": why})

    # Red-day brake: no new buys while the S&P 500 (SPY) is down 1% or more on the day
    spy = api.day_change("SPY")
    market = load_json("market.json", {})
    if spy is not None:
        market[today_str()] = round(spy, 4)
        if live:
            save_json("market.json", market)
    if spy is not None and spy <= -RISK["red_day_brake_pct"]:
        log(BOT, f"red-day brake: SPY {spy:+.2%}, no new buys today")
        for sig, sc, _, _ in ranked:
            if sig["ticker"] in held:
                continue  # already owned: it would not have been bought anyway, so it is not a block
            blocked(sig, sc, f"red-day brake (SPY {spy:+.2%})")
        if live:
            _log_blocks(blocks)
        return events

    # Sector cap: at most N positions per sector, counting what is held and what is bought today
    sector_of = sectors_for([p["symbol"] for p in positions] + [s["ticker"] for s, *_ in ranked])
    in_sector = {}
    for sym in held:
        sec = sector_of.get(sym, "Unknown")
        in_sector[sec] = in_sector.get(sec, 0) + 1

    for sig, sc, reasons, price in ranked:
        block = governor_blocks(acct, positions, len(trades_today))
        if block:
            log(BOT, f"no more buys: {block}")
            break
        sym = sig["ticker"]
        if sym in held:
            continue
        if sym in cooling:
            blocked(sig, sc, f"cooldown: lost money on it in the last {RISK['reentry_cooldown_days']} days")
            continue
        sec = sector_of.get(sym, "Unknown")
        if sec != "Unknown" and in_sector.get(sec, 0) >= RISK["max_per_sector"]:
            blocked(sig, sc, f"sector cap: already {in_sector[sec]} in {sec}")
            continue
        asset = api.asset(sym)
        if not asset or not asset.get("tradable"):
            continue
        dollars = equity * size_pct(sc)
        qty = math.floor(dollars / price)
        if qty < 1:
            continue
        if invested + qty * price > RISK["max_invested_dollars"]:
            blocked(sig, sc, f"money cap: ${invested:,.0f} in stocks, limit ${RISK['max_invested_dollars']:,.0f}")
            continue
        stop = price * (1 - RISK["stop_loss_pct"])
        take = price * (1 + RISK["take_profit_pct"])
        msg = f"BUY {qty} {sym} @~${price:.2f} (${qty * price:,.0f}) score {sc}: {sig['source']} {sig.get('person')}"
        if live:
            limit = price * (1 + RISK["max_entry_slippage_pct"])
            status, body = api.bracket_buy(sym, qty, stop, take, f"mib-{sig['id']}", limit=limit)
            if status >= 300:
                log(BOT, f"order rejected for {sym}: {body.get('message', status)}")
                continue
        log(BOT, msg + ("" if live else " (dry run)"))
        held.add(sym)
        invested += qty * price
        in_sector[sec] = in_sector.get(sec, 0) + 1
        trades_today.append(sym)
        positions.append({"symbol": sym})
        meta[sym] = {"date": today_str(), "person": sig.get("person"), "source": sig["source"],
                     "score": sc, "signal": sig["id"], "entry": round(price, 2), "qty": qty}
        events.append({"event": "opened", "ticker": sym, "qty": qty, "price": round(price, 2), "score": sc,
                       "reasons": reasons, "person": sig.get("person"), "source": sig["source"],
                       "role": sig.get("role"), "sector": sec, "signal": sig["id"], "date": today_str(),
                       "spy_day": round(spy, 4) if spy is not None else None, "dry_run": not live})
    if live:
        _log_blocks(blocks)
        save_json("positions_meta.json", meta)
        days = load_json("buys_by_day.json", {})
        days[today_str()] = trades_today
        keep = sorted(days)[-10:]
        save_json("buys_by_day.json", {k: days[k] for k in keep})
    return events


def record(events):
    append_jsonl("trades.jsonl", [e for e in events if not e.get("dry_run")])
