"""Red-day brake, sector cap and weekly tally, with a fake broker. Run: python -m pytest -q"""
import json

from bots import trader, sectors, weekly
from bots.common import DATA


def test_sector_buckets():
    assert sectors.bucket("6022") == "Banks and lenders"
    assert sectors.bucket("6798") == "Real estate and REITs"
    assert sectors.bucket("6311") == "Insurance"
    assert sectors.bucket("2834") == "Health care and biotech"
    assert sectors.bucket("3721") == "Transport and autos"
    assert sectors.bucket("3560") == "Industrials and manufacturing"
    assert sectors.bucket("1311") == "Energy"
    assert sectors.bucket(None) == "Unknown"


class FakeAPI:
    def __init__(self, spy, held):
        self.spy, self.held, self.orders = spy, held, []
    def account(self): return {"equity": "100000", "last_equity": "100000"}
    def positions(self): return [{"symbol": s} for s in self.held]
    def open_orders(self): return []
    def asset(self, s): return {"tradable": True}
    def day_change(self, s): return self.spy
    def bracket_buy(self, sym, qty, stop, take, cid, limit=None):
        self.orders.append(sym); return 200, {}


def sig(t, i):
    return ({"id": f"x{i}", "ticker": t, "source": "insider", "person": f"P{i}"}, 80, ["r"], 50.0)


def setup(monkeypatch, tmp_path, sector_map):
    monkeypatch.setattr(trader, "load_json", lambda n, d: d)
    monkeypatch.setattr(trader, "save_json", lambda n, o: None)
    monkeypatch.setattr(trader, "append_jsonl", lambda n, r: None)
    monkeypatch.setattr(trader, "read_jsonl", lambda n: [])
    monkeypatch.setattr(trader, "sectors_for", lambda ts: {t: sector_map.get(t, "Unknown") for t in ts})


def test_red_day_brake(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, {})
    api = FakeAPI(-0.012, [])
    assert trader.enter(api, True, [sig("AAA", 1)]) == [] and api.orders == []


def test_sector_cap(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, {"B1": "Banks", "B2": "Banks", "B3": "Banks", "T1": "Tech"})
    api = FakeAPI(-0.004, ["B1"])
    ev = trader.enter(api, True, [sig("B2", 1), sig("B3", 2), sig("T1", 3)])
    assert api.orders == ["B2", "T1"] and [e["ticker"] for e in ev] == ["B2", "T1"]


def test_weekly_runs_on_real_ledger():
    weekly.write(None)
    files = sorted((DATA / "weekly").glob("*.json"))
    d = json.loads(files[-1].read_text())
    assert "week" in d and "lifetime" in d and d["lifetime"]["opened"] >= 1


def test_cooldown_covers_stop_out_in_same_run(monkeypatch, tmp_path):
    # Nov 13: AN stopped out for $-251 and was bought straight back in the same run,
    # because the close was only written to trades.jsonl after the buy step ran.
    setup(monkeypatch, tmp_path, {})
    api = FakeAPI(-0.004, [])
    closed = [{"event": "closed", "ticker": "AN", "pnl": -251.45},
              {"event": "closed", "ticker": "WIN", "pnl": 120.0}]
    ev = trader.enter(api, True, [sig("AN", 1), sig("WIN", 2)], just_closed=closed)
    assert api.orders == ["WIN"] and [e["ticker"] for e in ev] == ["WIN"]


def test_cooldown_still_reads_ledger(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, {})
    monkeypatch.setattr(trader, "read_jsonl", lambda n: [
        {"event": "closed", "ticker": "OLD", "pnl": -50.0, "date": trader.today_str()}])
    api = FakeAPI(-0.004, [])
    trader.enter(api, True, [sig("OLD", 1), sig("NEW", 2)])
    assert api.orders == ["NEW"]
