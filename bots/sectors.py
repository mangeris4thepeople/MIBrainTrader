"""Sector lookup for the sector cap: ticker -> SEC SIC code -> broad sector bucket. Cached in data/sectors.json."""
import time

from .common import SEC_UA, http_get, load_json, save_json, log

BOT = "sectors"
TICKERS_URL = "https://www.sec.gov/files/company_tickers.json"
SUBMISSIONS = "https://data.sec.gov/submissions/CIK{cik:010d}.json"


def bucket(sic):
    """Broad sector from a 4-digit SIC code. Coarse on purpose: the point is not stacking one kind of risk."""
    if not sic:
        return "Unknown"
    s = int(sic)
    if s == 6798 or 6500 <= s < 6600:
        return "Real estate and REITs"
    if s == 6770:
        # blank check shells (SPACs) own no business yet, so they are not brokers (Doug's call, Dec 22)
        return "Blank check shells (SPACs)"
    if 6000 <= s < 6200:
        return "Banks and lenders"
    if 6200 <= s < 6300 or 6700 <= s < 6800:
        return "Brokers and asset managers"
    if 6300 <= s < 6500:
        return "Insurance"
    if 2833 <= s <= 2836 or s in (8731, 3841, 3842, 3845) or 8000 <= s < 8100:
        return "Health care and biotech"
    if 1300 <= s < 1400 or 2900 <= s < 3000 or 4600 <= s < 4700:
        return "Energy"
    if 4900 <= s < 5000:
        return "Utilities"
    if 7370 <= s < 7380 or 3570 <= s < 3580 or 3600 <= s < 3700 or 3670 <= s < 3680:
        return "Technology"
    if 4800 <= s < 4900 or 7800 <= s < 7900:
        return "Media and telecom"
    if 5000 <= s < 6000:
        return "Retail and distribution"
    if 3710 <= s < 3800 or 4000 <= s < 4800:
        return "Transport and autos"
    if 1000 <= s < 1500 or 1500 <= s < 1800 or 2400 <= s < 2500 or 3200 <= s < 3400:
        return "Materials and construction"
    if 2000 <= s < 2200:
        return "Food and beverage"
    if 2000 <= s < 4000:
        return "Industrials and manufacturing"
    return "Services and other"


def sectors_for(tickers):
    """Return {ticker: sector}. Unknown tickers are looked up once on SEC EDGAR and cached."""
    cache = load_json("sectors.json", {})
    missing = [t for t in set(tickers) if t not in cache]
    # keep cached sectors in step with bucket() when the buckets change
    stale = [t for t, v in cache.items() if v.get("sic") and v.get("sector") != bucket(v["sic"])]
    for t in stale:
        log(BOT, f"{t}: SIC {cache[t]['sic']} {cache[t]['sector']} -> {bucket(cache[t]['sic'])}")
        cache[t]["sector"] = bucket(cache[t]["sic"])
    if missing:
        r = http_get(TICKERS_URL, ua=SEC_UA)
        index = {}
        if r is not None and r.status_code == 200:
            for row in r.json().values():
                index[row["ticker"].upper().replace(".", "-")] = row["cik_str"]
        for t in missing:
            cik = index.get(t)
            sic = None
            if cik:
                s = http_get(SUBMISSIONS.format(cik=cik), ua=SEC_UA)
                time.sleep(0.12)
                if s is not None and s.status_code == 200:
                    sic = s.json().get("sic")
            cache[t] = {"sic": sic, "sector": bucket(sic)}
            log(BOT, f"{t}: SIC {sic} -> {cache[t]['sector']}")
    if missing or stale:
        save_json("sectors.json", cache)
    return {t: cache.get(t, {}).get("sector", "Unknown") for t in tickers}
