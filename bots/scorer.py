"""Bots 15, 16, 17, 22: Member Profiler, Lag Scorer, Cluster Detector and Signal Scorer.

Every buy signal gets a 0 to 100 score with the reasons written next to it, so the
ledger always shows why the network acted or passed.
"""
from collections import defaultdict
from datetime import timedelta

from .common import RISK, amount_low, parse_iso, now_utc

SENIOR_PTS = 15
SENIOR = ("ceo", "chief executive", "cfo", "chief financial", "president", "chair", "coo", "chief operating")


def build_clusters(all_signals, days=30):
    """ticker -> set of distinct people buying it in the window (insiders and Congress together)."""
    cutoff = now_utc().date() - timedelta(days=days)
    buyers = defaultdict(set)
    for s in all_signals:
        if s.get("side") != "buy":
            continue
        d = parse_iso(s.get("trade_date")) or parse_iso(s.get("filed_date"))
        if d and d >= cutoff:
            buyers[s["ticker"]].add(s.get("person", "?"))
    return buyers


def member_record(history):
    """Member Profiler: past closed results per person, from the trade ledger."""
    rec = defaultdict(lambda: {"wins": 0, "losses": 0})
    for t in history:
        if t.get("event") == "closed" and t.get("person") and t.get("pnl") is not None:
            key = "wins" if (t.get("pnl") or 0) > 0 else "losses"
            rec[t["person"]][key] += 1
    return rec


def score(sig, clusters, records, price_now=None, price_at_trade=None):
    """Return (score, reasons). Score 0 means do not trade."""
    reasons = []
    if sig.get("side") != "buy":
        return 0, ["not a buy"]
    # SPACs: units sit near the $10 trust value, a sponsor buying them says nothing about a business
    t = sig.get("ticker", "")
    if "acquisition" in (sig.get("issuer") or "").lower() or (len(t) == 5 and t[-1] in "UWR"):
        return 0, ["SPAC or SPAC unit"]
    today = now_utc().date()
    trade_d = parse_iso(sig.get("trade_date"))
    filed_d = parse_iso(sig.get("filed_date")) or today
    if not trade_d:
        return 0, ["no trade date"]

    if sig["source"] == "insider":
        if (today - trade_d).days > RISK["insider_max_signal_age_days"]:
            return 0, ["insider trade too old"]
        if sig.get("value", 0) < 25000:
            return 0, [f"too small (${sig.get('value', 0):,.0f})"]
        s = 40
        role = (sig.get("role") or "").lower()
        if any(k in role for k in SENIOR):
            # +15 (was +20 until 2026-11-21): senior exec buys lost 5.2% per dollar vs 2.3% for directors, 11 closed with 1 win
            s += SENIOR_PTS; reasons.append(f"senior exec ({sig.get('role')}) +{SENIOR_PTS}")
        elif sig.get("is_officer"):
            s += 10; reasons.append("officer +10")
        elif sig.get("is_director"):
            s += 8; reasons.append("director +8")
        elif sig.get("is_ten_pct"):
            # funds stacking a stake (activists, VCs, CEF arbitrage) say less than an operator buying
            entity = any(k in (sig.get("person") or "").lower()
                         for k in ("capital", "management", "partners", "fund", "llc", " lp", "l.p.", "holdings"))
            if entity:
                s -= 10; reasons.append("fund 10% owner -10")
            else:
                s += 5; reasons.append("10% owner +5")
        v = sig.get("value", 0)
        for floor, pts in ((1_000_000, 20), (250_000, 15), (100_000, 10), (50_000, 5)):
            if v >= floor:
                s += pts; reasons.append(f"${v:,.0f} buy +{pts}"); break
        age = (today - trade_d).days
        if age <= 3:
            s += 5; reasons.append("fresh (<=3 days) +5")
    else:  # congress
        if (today - filed_d).days > RISK["congress_max_signal_age_days"]:
            return 0, ["filing too old to act on"]
        s = 35
        low = amount_low(sig.get("amount"))
        for floor, pts in ((1_000_001, 20), (250_001, 15), (50_001, 10), (15_001, 5)):
            if low >= floor:
                s += pts; reasons.append(f"size {sig.get('amount')} +{pts}"); break
        lag = (filed_d - trade_d).days
        if lag <= 7:
            s += 15; reasons.append(f"filed fast ({lag}d) +15")
        elif lag <= 20:
            s += 8; reasons.append(f"filed in {lag}d +8")
        elif lag > 35:
            s -= 10; reasons.append(f"slow filer ({lag}d) -10")

    # Cluster Detector
    others = len(clusters.get(sig["ticker"], set()) - {sig.get("person")})
    if others:
        pts = min(20, 10 * others)
        s += pts; reasons.append(f"{others} other buyer(s) in 30d +{pts}")

    # Member Profiler
    rec = records.get(sig.get("person"))
    if rec and rec["wins"] + rec["losses"] >= 3:
        rate = rec["wins"] / (rec["wins"] + rec["losses"])
        if rate >= 0.6:
            s += 5; reasons.append(f"track record {rate:.0%} +5")
        elif rate <= 0.35:
            s -= 10; reasons.append(f"poor track record {rate:.0%} -10")

    # Lag Scorer: has the move already happened?
    if price_now and price_at_trade:
        run = price_now / price_at_trade - 1
        if run > 0.15:
            s -= 25; reasons.append(f"already up {run:.0%} since trade -25")
        elif run > 0.08:
            s -= 10; reasons.append(f"already up {run:.0%} -10")
        elif run < -0.20:
            s -= 10; reasons.append(f"down {run:.0%} since trade -10")
    if price_now is not None and price_now < RISK["min_price"]:
        return 0, [f"price ${price_now:.2f} under minimum"]

    return max(0, min(100, s)), reasons
