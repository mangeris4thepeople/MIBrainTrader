"""Bot 1: House Watcher. Finds new House periodic transaction reports and parses their trades."""
import io
import re
import zipfile
import xml.etree.ElementTree as ET
from datetime import timedelta

import pdfplumber

from .common import http_get, load_json, save_json, log, now_utc, parse_mdy

BOT = "house"
INDEX = "https://disclosures-clerk.house.gov/public_disc/financial-pdfs/{year}FD.zip"
PTR = "https://disclosures-clerk.house.gov/public_disc/ptr-pdfs/{year}/{doc}.pdf"
MAX_PDFS_PER_RUN = 40
LOOKBACK_DAYS = 30

ROW = re.compile(
    r"\(([A-Z][A-Z0-9.\-]{0,6})\)\s*\[(ST|OP)\]\s*"
    r"(P|S \(partial\)|S|E)\s+"
    r"(\d{2}/\d{2}/\d{4})\s+(\d{2}/\d{2}/\d{4})\s+"
    r"(\$[\d,]+\s*-\s*\$[\d,]+|Over \$[\d,]+|\$[\d,]+)"
)


def ptr_filings(year):
    """Return [{doc, name, district, filed}] for electronic PTRs in the yearly index."""
    r = http_get(INDEX.format(year=year))
    if r is None or r.status_code != 200:
        log(BOT, f"index download failed: {getattr(r, 'status_code', 'no response')}")
        return []
    try:
        z = zipfile.ZipFile(io.BytesIO(r.content))
        xml_name = next(n for n in z.namelist() if n.lower().endswith(".xml"))
        root = ET.fromstring(z.read(xml_name))
    except Exception as e:  # noqa: BLE001
        log(BOT, f"index parse failed: {e}")
        return []
    out = []
    for m in root.iter("Member"):
        g = lambda k: (m.findtext(k) or "").strip()  # noqa: E731
        if g("FilingType") != "P":
            continue
        doc = g("DocID")
        if not doc.startswith("2"):  # 8xxxx = scanned paper filings, no text to parse
            continue
        name = " ".join(x for x in (g("First"), g("Last"), g("Suffix")) if x)
        out.append({"doc": doc, "name": name, "district": g("StateDst"), "filed": g("FilingDate")})
    return out


def parse_ptr_text(text, filing, url):
    flat = re.sub(r"\s+", " ", text.replace("\x00", ""))
    filed = parse_mdy(filing["filed"])
    rows = []
    for i, m in enumerate(ROW.finditer(flat)):
        ticker, asset_type, tx, trade_dt, notified_dt, amount = m.groups()
        if asset_type != "ST":
            continue
        side = "buy" if tx == "P" else ("sell" if tx.startswith("S") else "exchange")
        if side == "exchange":
            continue
        rows.append({
            "id": f"H-{filing['doc']}-{i}",
            "source": "congress",
            "chamber": "House",
            "side": side,
            "ticker": ticker.replace(".", "-") if "." in ticker else ticker,
            "person": filing["name"],
            "district": filing["district"],
            "trade_date": str(parse_mdy(trade_dt) or ""),
            "filed_date": str(filed or ""),
            "amount": amount.strip(),
            "partial": "partial" in tx,
            "url": url,
        })
    return rows


def run():
    year = now_utc().year
    seen = set(load_json("seen_house.json", []))
    cutoff = now_utc().date() - timedelta(days=LOOKBACK_DAYS)
    filings = [f for f in ptr_filings(year) if f["doc"] not in seen]
    fresh = [f for f in filings if (parse_mdy(f["filed"]) or cutoff) >= cutoff]
    # anything older than the lookback is marked seen without downloading
    for f in filings:
        if f not in fresh:
            seen.add(f["doc"])
    fresh.sort(key=lambda f: parse_mdy(f["filed"]) or cutoff, reverse=True)
    log(BOT, f"{len(fresh)} new electronic PTRs in the last {LOOKBACK_DAYS} days")
    signals = []
    for f in fresh[:MAX_PDFS_PER_RUN]:
        url = PTR.format(year=year, doc=f["doc"])
        r = http_get(url)
        if r is None or r.status_code != 200:
            continue
        try:
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                text = "\n".join((p.extract_text() or "") for p in pdf.pages)
        except Exception:  # noqa: BLE001
            text = ""
        signals.extend(parse_ptr_text(text, f, url))
        seen.add(f["doc"])
    save_json("seen_house.json", sorted(seen))
    log(BOT, f"{len(signals)} stock trades parsed")
    return signals
