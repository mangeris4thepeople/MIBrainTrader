"""Shared plumbing for the MIBrain trading network: config, HTTP, storage, logging."""
import json
import os
import time
from datetime import datetime, timezone, date
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

# SEC requires a contact in the User-Agent for automated access.
SEC_UA = os.environ.get("SEC_USER_AGENT", "MIBrainTrader research bot douglas.mangeris@gmail.com")
WEB_UA = "Mozilla/5.0 (X11; Linux x86_64) MIBrainTrader/1.0"

# ---------- risk settings (Risk Governor reads these; nothing overrides them) ----------
RISK = {
    # 75 (was 65 until 2026-12-05): the 65 to 74 band went 1 win in 13 closed, -5.0% per dollar on 20 buys,
    # vs +1.0% for 75 to 84. The 65 size tier is dropped so nothing under 75 can be sized by mistake.
    "min_score_to_buy": 75,
    # 75 to 84 is 2% of equity. 85+ is 1% (since 2026-12-19; it was 3% until 2026-12-05, then 2%):
    # 85+ went 0 wins in 11 closed, -6.6% per dollar on 13 buys, 4.3 points behind SPY on average,
    # vs 75 to 84 at +0.6% per dollar and 1.1 points ahead of SPY (19 buys, 12 closed, 3 wins).
    # The highest floor a score reaches decides its size.
    "size_pct_by_score": [(85, 0.01), (75, 0.02)],  # % of equity per position
    "max_open_positions": 25,
    "max_invested_dollars": 40000,    # total money in stocks (held + buys still working); no buy may push past it
    "max_new_buys_per_day": 6,
    "daily_loss_halt_pct": 0.03,   # stop new buys if equity drops 3% on the day
    "stop_loss_pct": 0.08,
    "take_profit_pct": 0.20,
    "max_hold_days": 45,
    "reentry_cooldown_days": 7,
    "red_day_brake_pct": 0.01,        # no new buys while SPY is down 1% or more on the day
    "max_per_sector": 2,              # at most 2 positions in one sector (held + bought today)
    "max_entry_slippage_pct": 0.015,  # entry limit: pay at most 1.5% over the quote
    "min_price": 3.00,
    "congress_max_signal_age_days": 21,   # filings older than this are logged, not traded
    "insider_max_signal_age_days": 10,
}


def now_utc():
    return datetime.now(timezone.utc)


def today_str():
    return now_utc().date().isoformat()


def log(bot, msg):
    print(f"[{now_utc():%H:%M:%S}] [{bot}] {msg}", flush=True)


def http_get(url, ua=WEB_UA, retries=3, **kw):
    headers = kw.pop("headers", {})
    headers.setdefault("User-Agent", ua)
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=headers, timeout=30, **kw)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(2 * (attempt + 1))
                continue
            return r
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
    return None


# ---------- simple JSON / JSONL storage committed back to the repo ----------
def load_json(name, default):
    p = DATA / name
    if p.exists():
        try:
            return json.loads(p.read_text())
        except json.JSONDecodeError:
            return default
    return default


def save_json(name, obj):
    (DATA / name).write_text(json.dumps(obj, indent=1, sort_keys=True, default=str))


def append_jsonl(name, rows):
    if not rows:
        return
    with open(DATA / name, "a") as f:
        for r in rows:
            f.write(json.dumps(r, default=str) + "\n")


def read_jsonl(name):
    p = DATA / name
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def parse_mdy(s):
    try:
        return datetime.strptime(s.strip(), "%m/%d/%Y").date()
    except (ValueError, AttributeError):
        return None


def parse_iso(s):
    try:
        return date.fromisoformat(str(s)[:10])
    except (ValueError, TypeError):
        return None


AMOUNT_LOW = {
    "$1,001": 1001, "$15,001": 15001, "$50,001": 50001, "$100,001": 100001,
    "$250,001": 250001, "$500,001": 500001, "$1,000,001": 1000001,
    "$5,000,001": 5000001, "$25,000,001": 25000001, "$50,000,001": 50000001,
}


def amount_low(text):
    """Lower bound of a congressional amount range like '$15,001 - $50,000'."""
    if not text:
        return 0
    t = text.replace(" ", "")
    if t.lower().startswith("over"):
        return 50000001
    first = t.split("-")[0]
    if first in AMOUNT_LOW:
        return AMOUNT_LOW[first]
    digits = "".join(c for c in first if c.isdigit())
    return int(digits) if digits else 0
