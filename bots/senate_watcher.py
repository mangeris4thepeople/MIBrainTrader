"""Bot 2: Senate Watcher. Pulls new Senate eFD periodic transaction reports."""
import re
from datetime import timedelta

import requests
from bs4 import BeautifulSoup

from .common import WEB_UA, load_json, save_json, log, now_utc, parse_mdy

BOT = "senate"
BASE = "https://efdsearch.senate.gov"
LOOKBACK_DAYS = 30
MAX_REPORTS_PER_RUN = 40


def _session():
    s = requests.Session()
    s.headers["User-Agent"] = WEB_UA
    r = s.get(f"{BASE}/search/home/", timeout=30)
    token = _csrf(r.text) or s.cookies.get("csrftoken", "")
    log(BOT, f"home {r.status_code}, csrf {'found' if token else 'missing'}")
    a = s.post(f"{BASE}/search/home/", data={"prohibition_agreement": "1", "csrfmiddlewaretoken": token},
               headers={"Referer": f"{BASE}/search/home/"}, timeout=30)
    log(BOT, f"agreement {a.status_code} -> {a.url}")
    return s


def _csrf(html):
    m = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
    return m.group(1) if m else None


def list_ptrs(s, since):
    data = {
        "start": "0", "length": "100", "report_types": "[11]", "filer_types": "[]",
        "submitted_start_date": since.strftime("%m/%d/%Y 00:00:00"), "submitted_end_date": "",
        "candidate_state": "", "senator_state": "", "office_id": "", "first_name": "", "last_name": "",
        "csrfmiddlewaretoken": s.cookies.get("csrftoken", ""),
    }
    r = s.post(f"{BASE}/search/report/data/", data=data, timeout=30,
               headers={"Referer": f"{BASE}/search/", "X-CSRFToken": s.cookies.get("csrftoken", "")})
    if r.status_code != 200:
        log(BOT, f"report list failed: {r.status_code}")
        return []
    try:
        rows = r.json().get("data", [])
    except ValueError:
        log(BOT, "report list was not JSON (site may have changed)")
        return []
    out = []
    for row in rows:
        m = re.search(r'href="(/search/view/ptr/[^"]+)"', row[3])
        if not m:
            continue  # paper filings have no parseable table
        out.append({"path": m.group(1), "name": f"{row[0]} {row[1]}".strip(), "filed": row[4]})
    return out


def parse_ptr(html, rep, url):
    soup = BeautifulSoup(html, "html.parser")
    table = soup.find("table")
    if table is None:
        return []
    rows = []
    for i, tr in enumerate(table.find_all("tr")[1:]):
        tds = [td.get_text(" ", strip=True) for td in tr.find_all("td")]
        if len(tds) < 8:
            continue
        _, tdate, owner, ticker, asset, atype, ttype, amount = tds[:8]
        ticker = ticker.strip().upper()
        if not ticker or ticker == "--" or "stock" not in atype.lower():
            continue
        tl = ttype.lower()
        side = "buy" if tl.startswith("purchase") else ("sell" if tl.startswith("sale") else None)
        if side is None:
            continue
        rows.append({
            "id": f"S-{rep['path'].rstrip('/').split('/')[-1]}-{i}",
            "source": "congress", "chamber": "Senate", "side": side,
            "ticker": ticker.replace(".", "-"), "person": rep["name"], "owner": owner,
            "trade_date": str(parse_mdy(tdate) or ""), "filed_date": str(parse_mdy(rep["filed"]) or ""),
            "amount": amount, "partial": "partial" in tl, "url": url,
        })
    return rows


def run():
    seen = set(load_json("seen_senate.json", []))
    since = now_utc().date() - timedelta(days=LOOKBACK_DAYS)
    try:
        s = _session()
        reports = [r for r in list_ptrs(s, since) if r["path"] not in seen]
    except requests.RequestException as e:
        log(BOT, f"site unreachable: {e}")
        return []
    log(BOT, f"{len(reports)} new electronic PTRs")
    signals = []
    for rep in reports[:MAX_REPORTS_PER_RUN]:
        url = BASE + rep["path"]
        try:
            r = s.get(url, timeout=30, headers={"Referer": f"{BASE}/search/"})
        except requests.RequestException:
            continue
        if r.status_code == 200:
            signals.extend(parse_ptr(r.text, rep, url))
            seen.add(rep["path"])
    save_json("seen_senate.json", sorted(seen))
    log(BOT, f"{len(signals)} stock trades parsed")
    return signals
