"""Offline checks for the parsers and scorer. Run: python -m pytest -q"""
from datetime import timedelta

from bots import insider_watcher, house_watcher, senate_watcher, scorer
from bots.common import now_utc, amount_low

TODAY = now_utc().date()
D = lambda n: (TODAY - timedelta(days=n))  # noqa: E731

FORM4 = f"""<?xml version="1.0"?>
<ownershipDocument>
 <issuer><issuerCik>1</issuerCik><issuerName>Acme Corp</issuerName><issuerTradingSymbol>ACME</issuerTradingSymbol></issuer>
 <reportingOwner><reportingOwnerId><rptOwnerName>Doe Jane</rptOwnerName></reportingOwnerId>
  <reportingOwnerRelationship><isOfficer>1</isOfficer><officerTitle>Chief Executive Officer</officerTitle></reportingOwnerRelationship>
 </reportingOwner>
 <nonDerivativeTable>
  <nonDerivativeTransaction>
   <transactionDate><value>{D(1).isoformat()}</value></transactionDate>
   <transactionCoding><transactionCode>P</transactionCode></transactionCoding>
   <transactionAmounts><transactionShares><value>10000</value></transactionShares>
    <transactionPricePerShare><value>25.50</value></transactionPricePerShare>
    <transactionAcquiredDisposedCode><value>A</value></transactionAcquiredDisposedCode></transactionAmounts>
  </nonDerivativeTransaction>
  <nonDerivativeTransaction>
   <transactionDate><value>{D(1).isoformat()}</value></transactionDate>
   <transactionCoding><transactionCode>M</transactionCode></transactionCoding>
   <transactionAmounts><transactionShares><value>500</value></transactionShares>
    <transactionPricePerShare><value>1</value></transactionPricePerShare></transactionAmounts>
  </nonDerivativeTransaction>
 </nonDerivativeTable>
</ownershipDocument>""".encode()


def test_form4_keeps_open_market_buy_only():
    sigs = insider_watcher.parse_form4(FORM4, "0000000001-26-000001", "u")
    assert len(sigs) == 1
    s = sigs[0]
    assert (s["ticker"], s["side"], s["value"], s["price"]) == ("ACME", "buy", 255000.0, 25.5)
    assert "Chief Executive" in s["role"]


HOUSE_TEXT = (
    "ID Owner Asset Transaction Type Date Notification Date Amount\n"
    "SP Apple Inc. - Common Stock (AAPL) [ST] P 10/01/2026 10/15/2026 $15,001 -\n$50,000\n"
    "F S : New\n"
    "JT Microsoft Corporation (MSFT) [OP] P 10/02/2026 10/15/2026 $1,001 - $15,000\n"
    "Nvidia Corp (NVDA) [ST] S (partial) 10/03/2026 10/15/2026 $100,001 - $250,000\n"
)


def test_house_ptr_text():
    rows = house_watcher.parse_ptr_text(HOUSE_TEXT, {"doc": "20031234", "name": "Jane Rep", "district": "CA11",
                                                      "filed": "10/20/2026"}, "u")
    assert [(r["ticker"], r["side"]) for r in rows] == [("AAPL", "buy"), ("NVDA", "sell")]
    assert rows[0]["amount"].replace(" ", "") == "$15,001-$50,000"
    assert rows[0]["trade_date"] == "2026-10-01" and rows[0]["filed_date"] == "2026-10-20"


SENATE_HTML = """<table><thead><tr><th>#</th></tr></thead><tbody>
<tr><td>1</td><td>10/14/2026</td><td>Spouse</td><td><a href="x">LMT</a></td><td>Lockheed Martin</td>
<td>Stock</td><td>Purchase</td><td>$50,001 - $100,000</td><td>--</td></tr>
<tr><td>2</td><td>10/14/2026</td><td>Self</td><td>--</td><td>Muni bond</td>
<td>Municipal Security</td><td>Purchase</td><td>$1,001 - $15,000</td><td>--</td></tr>
</tbody></table>"""


def test_senate_ptr_html():
    rows = senate_watcher.parse_ptr(SENATE_HTML, {"path": "/search/view/ptr/abc/", "name": "John Sen",
                                                  "filed": "10/20/2026"}, "u")
    assert len(rows) == 1 and rows[0]["ticker"] == "LMT" and rows[0]["side"] == "buy"


def test_amount_low():
    assert amount_low("$50,001 - $100,000") == 50001
    assert amount_low("Over $50,000,000") == 50000001


def test_scorer_ranks_and_lag_penalty():
    sig = insider_watcher.parse_form4(FORM4, "0000000001-26-000001", "u")[0]
    clusters = scorer.build_clusters([sig, {**sig, "person": "Other Insider"}])
    sc, why = scorer.score(sig, clusters, {}, price_now=26.0, price_at_trade=25.5)
    assert sc >= 65, why
    sc2, why2 = scorer.score(sig, clusters, {}, price_now=31.0, price_at_trade=25.5)
    assert sc2 < sc and any("already up" in w for w in why2)

    congress = {"id": "H-1", "source": "congress", "side": "buy", "ticker": "AAPL", "person": "Jane Rep",
                "trade_date": D(12).isoformat(), "filed_date": D(2).isoformat(), "amount": "$250,001 - $500,000"}
    sc3, why3 = scorer.score(congress, {}, {}, price_now=100, price_at_trade=99)
    assert sc3 == 35 + 15 + 8, why3
    stale = {**congress, "filed_date": D(40).isoformat()}
    assert scorer.score(stale, {}, {}, 100, 99)[0] == 0


def test_spac_filtered():
    spac = {"id": "x", "source": "insider", "side": "buy", "ticker": "SCQCU", "issuer": "Some Acquisition Corp",
            "person": "A", "trade_date": D(1).isoformat(), "filed_date": D(0).isoformat(), "value": 2_000_000,
            "is_director": True}
    assert scorer.score(spac, {}, {}, 10.0, 9.99) == (0, ["SPAC or SPAC unit"])


def test_senior_exec_bonus_is_15():
    # 2026-11-21 review: senior exec bonus cut from +20 to +15 (11 closed trades, 1 win, -5.2% per dollar)
    base = {"id": "y", "source": "insider", "side": "buy", "ticker": "ACME", "person": "A",
            "trade_date": D(5).isoformat(), "filed_date": D(4).isoformat(), "value": 30_000}
    ceo, why = scorer.score({**base, "role": "Chief Executive Officer", "is_officer": True}, {}, {}, 50.0, 50.0)
    director, _ = scorer.score({**base, "role": "Director", "is_director": True}, {}, {}, 50.0, 50.0)
    assert ceo == 40 + 15 and "senior exec (Chief Executive Officer) +15" in why, why
    assert director == 40 + 8
    # a $1M+ CEO buy with two other buyers now lands at 95, still the top size band
    big, _ = scorer.score({**base, "role": "CEO", "value": 2_000_000, "trade_date": D(1).isoformat()},
                          {"ACME": {"A", "B", "C"}}, {}, 50.0, 50.0)
    assert big == 40 + 15 + 20 + 5 + 20
