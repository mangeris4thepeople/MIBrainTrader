"""Bot 4: Insider Watcher. Pulls new SEC Form 4 filings and keeps open-market buys and sells."""
import re
import time
import xml.etree.ElementTree as ET

from .common import SEC_UA, http_get, load_json, save_json, log, now_utc

BOT = "insider"
FEED = "https://www.sec.gov/cgi-bin/browse-edgar?action=getcurrent&type=4&owner=include&count=100&start={start}&output=atom"
ATOM = "{http://www.w3.org/2005/Atom}"
MAX_FILINGS_PER_RUN = 250


def _txt(node, path):
    if node is None:
        return ""
    el = node.find(path)
    return (el.text or "").strip() if el is not None and el.text else ""


def feed_filings(pages=3):
    """Return {accession: index_url} for the latest Form 4 filings."""
    found = {}
    for p in range(pages):
        r = http_get(FEED.format(start=p * 100), ua=SEC_UA)
        if r is None or r.status_code != 200:
            log(BOT, f"feed page {p} failed: {getattr(r, 'status_code', 'no response')}")
            break
        try:
            root = ET.fromstring(r.content)
        except ET.ParseError:
            break
        for e in root.findall(f"{ATOM}entry"):
            link = e.find(f"{ATOM}link")
            href = link.get("href") if link is not None else ""
            acc = re.search(r"(\d{10}-\d{2}-\d{6})", href)
            if acc and href:
                found[acc.group(1)] = href
        time.sleep(0.2)
    return found


def form4_xml_url(index_url):
    """Find the primary Form 4 XML document inside a filing folder."""
    folder = index_url.rsplit("/", 1)[0] + "/"
    r = http_get(folder + "index.json", ua=SEC_UA)
    if r is None or r.status_code != 200:
        return None
    try:
        items = r.json()["directory"]["item"]
    except (ValueError, KeyError):
        return None
    xmls = [i["name"] for i in items if i["name"].lower().endswith(".xml") and not i["name"].lower().startswith("r")]
    if not xmls:
        return None
    return folder + xmls[0]


def parse_form4(xml_bytes, accession, url):
    """Return a list of signal dicts for open-market purchases (P) and sales (S)."""
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return []
    raw = _txt(root, "issuer/issuerTradingSymbol").upper()
    # filers sometimes write "NYSE:FLG", "FLG, FLGW" or "BRK.B"
    ticker = re.split(r"[\s,;/]+", raw.split(":")[-1].strip())[0].replace(".", "-") if raw else ""
    issuer = _txt(root, "issuer/issuerName")
    owner = _txt(root, "reportingOwner/reportingOwnerId/rptOwnerName")
    rel = root.find("reportingOwner/reportingOwnerRelationship")
    is_dir = _txt(rel, "isDirector") in ("1", "true")
    is_off = _txt(rel, "isOfficer") in ("1", "true")
    is_ten = _txt(rel, "isTenPercentOwner") in ("1", "true")
    title = _txt(rel, "officerTitle")
    if not ticker or ticker in ("NONE", "N/A"):
        return []
    agg = {}  # one signal per filing and side: several fills of one buy are one decision
    for tx in root.findall("nonDerivativeTable/nonDerivativeTransaction"):
        code = _txt(tx, "transactionCoding/transactionCode")
        if code not in ("P", "S"):
            continue
        try:
            shares = float(_txt(tx, "transactionAmounts/transactionShares/value") or 0)
            price = float(_txt(tx, "transactionAmounts/transactionPricePerShare/value") or 0)
        except ValueError:
            continue
        side = "buy" if code == "P" else "sell"
        tdate = _txt(tx, "transactionDate/value")[:10]
        if side not in agg:
            agg[side] = {
                "id": f"F4-{accession}-{side}",
                "source": "insider",
                "side": side,
                "ticker": ticker,
                "issuer": issuer,
                "person": owner,
                "role": title or ("Director" if is_dir else ("10% Owner" if is_ten else "Officer" if is_off else "")),
                "is_director": is_dir, "is_officer": is_off, "is_ten_pct": is_ten,
                "trade_date": tdate,
                "filed_date": now_utc().date().isoformat(),
                "shares": 0.0, "value": 0.0, "url": url,
            }
        a = agg[side]
        a["shares"] += shares
        a["value"] = round(a["value"] + shares * price, 2)
        a["trade_date"] = max(a["trade_date"], tdate)
    for a in agg.values():
        a["price"] = round(a["value"] / a["shares"], 4) if a["shares"] else 0
    return list(agg.values())


def run():
    seen = load_json("seen_insider.json", [])
    seen_set = set(seen)
    filings = feed_filings()
    new = [(a, u) for a, u in filings.items() if a not in seen_set][:MAX_FILINGS_PER_RUN]
    log(BOT, f"{len(filings)} recent Form 4 filings, {len(new)} new")
    signals = []
    for acc, idx in new:
        xml_url = form4_xml_url(idx)
        time.sleep(0.12)
        if xml_url:
            r = http_get(xml_url, ua=SEC_UA)
            time.sleep(0.12)
            if r is not None and r.status_code == 200:
                signals.extend(parse_form4(r.content, acc, xml_url))
        seen.append(acc)
    save_json("seen_insider.json", seen[-5000:])
    buys = sum(1 for s in signals if s["side"] == "buy")
    log(BOT, f"{len(signals)} open-market trades found ({buys} buys)")
    return signals
