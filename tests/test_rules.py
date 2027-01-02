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


def test_weekly_runs_on_real_ledger(monkeypatch, tmp_path):
    # reads the real ledger but writes the tally to a temp folder, so running tests never overwrites WEEKLY.md
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(weekly, "DATA", tmp_path / "data")
    monkeypatch.setattr(weekly, "ROOT", tmp_path)
    monkeypatch.setattr(weekly, "sectors_for", lambda ts: {})
    weekly.write(None)
    files = sorted((tmp_path / "data" / "weekly").glob("*.json"))
    d = json.loads(files[-1].read_text())
    assert "week" in d and "lifetime" in d and d["lifetime"]["opened"] >= 1
    assert d["week"]["spy_week_close"] is None
    assert (tmp_path / "WEEKLY.md").exists()


class BarsAPI:
    def __init__(self, closes):
        self.closes = closes  # {date: close}, trading days only
    def close_on(self, sym, day):
        later = sorted(d for d in self.closes if d >= day)
        return self.closes[later[0]] if later else None


def test_spy_week_close_uses_friday_to_friday():
    from datetime import date
    mon, fri = date(2026, 11, 16), date(2026, 11, 20)
    api = BarsAPI({date(2026, 11, 13): 754.37, date(2026, 11, 16): 739.95, date(2026, 11, 19): 715.87,
                   date(2026, 11, 20): 689.81})
    assert weekly.spy_week_close(api, mon, fri) == round(689.81 / 754.37 - 1, 4)
    # mid-week: no Friday bar yet, uses the latest close so far
    mid = BarsAPI({date(2026, 11, 13): 754.37, date(2026, 11, 16): 739.95, date(2026, 11, 17): 732.44})
    assert weekly.spy_week_close(mid, mon, fri) == round(732.44 / 754.37 - 1, 4)
    assert weekly.spy_week_close(None, mon, fri) is None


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


def test_money_cap_blocks_buys_past_40k(monkeypatch, tmp_path):
    from bots.common import RISK
    assert RISK["max_invested_dollars"] == 40000
    setup(monkeypatch, tmp_path, {})
    api = FakeAPI(-0.004, ["H1"])
    api.positions = lambda: [{"symbol": "H1", "market_value": "37500"}]
    # each buy is 2% of 100k = $2,000: the first fits (39,500), the second would pass 40,000
    ev = trader.enter(api, True, [sig("A1", 1), sig("A2", 2)])
    assert api.orders == ["A1"] and [e["ticker"] for e in ev] == ["A1"]


def test_money_cap_counts_unfilled_buy_orders(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, {})
    api = FakeAPI(-0.004, [])
    api.positions = lambda: [{"symbol": "H1", "market_value": "36000"}]
    api.open_orders = lambda: [{"symbol": "W1", "side": "buy", "qty": "100", "limit_price": "30"}]
    assert trader.enter(api, True, [sig("A1", 1)]) == [] and api.orders == []


def test_blocks_logged_once_per_day(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, {})
    written = []
    monkeypatch.setattr(trader, "append_jsonl", lambda n, r: written.extend(r))
    monkeypatch.setattr(trader, "read_jsonl", lambda n: list(written) if n == "blocks.jsonl" else [])
    for _ in range(3):
        api = FakeAPI(-0.004, ["H1"])
        api.positions = lambda: [{"symbol": "H1", "market_value": "39900"}]
        trader.enter(api, True, [sig("A1", 1)])
    assert len(written) == 1 and written[0]["reason"].startswith("money cap")


def test_min_score_is_75_and_nothing_under_75_gets_sized():
    # 2026-12-05 review: the 65 to 74 band went 1 win in 13 closed, -5.0% per dollar
    from bots.common import RISK
    assert RISK["min_score_to_buy"] == 75
    assert trader.size_pct(74) == 0 and trader.size_pct(65) == 0
    assert trader.size_pct(75) == 0.02 and trader.size_pct(84) == 0.02
    # 2026-12-19: 85+ is sized at 1% (0 wins in 11 closed, -6.6% per dollar)
    assert trader.size_pct(85) == 0.01 and trader.size_pct(100) == 0.01


def test_85_plus_is_half_the_size_of_75_to_84():
    assert trader.size_pct(85) == 0.01 and trader.size_pct(95) == 0.01
    assert trader.size_pct(84) == 0.02 and trader.size_pct(75) == 0.02
    # no score ever gets more than 2% of equity
    assert max(trader.size_pct(s) for s in range(0, 101)) == 0.02


def test_size_table_order_does_not_matter(monkeypatch):
    from bots.common import RISK
    monkeypatch.setitem(RISK, "size_pct_by_score", [(75, 0.02), (85, 0.01)])
    assert trader.size_pct(90) == 0.01 and trader.size_pct(80) == 0.02 and trader.size_pct(70) == 0


def test_score_under_75_is_never_bought(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, {})
    api = FakeAPI(0.002, [])
    low = ({"id": "x9", "ticker": "LOW1", "source": "insider", "person": "P9"}, 70, ["r"], 50.0)
    trader.enter(api, True, [low])
    assert api.orders == []


def test_hard_limits_not_loosened():
    from bots.common import RISK
    assert RISK["stop_loss_pct"] <= 0.08
    assert RISK["max_open_positions"] <= 25
    assert RISK["max_new_buys_per_day"] <= 6
    assert RISK["daily_loss_halt_pct"] <= 0.03
    assert RISK["red_day_brake_pct"] <= 0.01
    assert RISK["max_per_sector"] <= 2
    assert RISK["max_entry_slippage_pct"] <= 0.015


def test_spac_shells_are_not_brokers():
    assert sectors.bucket("6770") == "Blank check shells (SPACs)"
    assert sectors.bucket("6211") == "Brokers and asset managers"
    assert sectors.bucket("6726") == "Brokers and asset managers"


def test_stale_cached_sector_is_refreshed(monkeypatch):
    saved = {}
    cache = {"SCQC": {"sic": "6770", "sector": "Brokers and asset managers"},
             "SF": {"sic": "6211", "sector": "Brokers and asset managers"}}
    monkeypatch.setattr(sectors, "load_json", lambda n, d: cache)
    monkeypatch.setattr(sectors, "save_json", lambda n, o: saved.update(o))
    monkeypatch.setattr(sectors, "log", lambda *a: None)
    got = sectors.sectors_for(["SCQC", "SF"])
    assert got == {"SCQC": "Blank check shells (SPACs)", "SF": "Brokers and asset managers"}
    assert saved["SCQC"]["sector"] == "Blank check shells (SPACs)"


def test_spac_halves_no_longer_block_a_broker_buy(monkeypatch, tmp_path):
    m = {"SCQC": "Blank check shells (SPACs)", "SCQCW": "Blank check shells (SPACs)",
         "SF": "Brokers and asset managers"}
    setup(monkeypatch, tmp_path, m)
    api = FakeAPI(0.002, ["SCQC", "SCQCW"])
    trader.enter(api, True, [sig("SF", 1)])
    assert api.orders == ["SF"]


def test_sector_cap_still_two_for_spacs(monkeypatch, tmp_path):
    m = {"S1": "Blank check shells (SPACs)", "S2": "Blank check shells (SPACs)", "S3": "Blank check shells (SPACs)"}
    setup(monkeypatch, tmp_path, m)
    api = FakeAPI(0.002, ["S1", "S2"])
    trader.enter(api, True, [sig("S3", 1)])
    assert api.orders == []


# ---------- 2027-01-02 review: a time stop that fails must not be recorded as a close ----------

class ExitAPI:
    """Fake broker for exits(): positions held, no open orders, close_position returns a status."""
    def __init__(self, held, close_status=200):
        self.held, self.close_status, self.closed = held, close_status, []
    def positions(self):
        return [{"symbol": s, "avg_entry_price": "100", "unrealized_pl": "5"} for s in self.held]
    def open_orders(self): return []
    def close_position(self, sym):
        self.closed.append(sym); return self.close_status


def exit_setup(monkeypatch, meta, ledger):
    saved = {}
    monkeypatch.setattr(trader, "load_json", lambda n, d: meta if n == "positions_meta.json" else d)
    monkeypatch.setattr(trader, "save_json", lambda n, o: saved.__setitem__(n, o))
    monkeypatch.setattr(trader, "read_jsonl", lambda n: ledger if n == "trades.jsonl" else [])
    return saved


def test_failed_time_stop_is_not_recorded_and_keeps_tracking(monkeypatch):
    meta = {"AN": {"date": "2026-11-13", "person": "P", "entry": 100, "qty": 16}}
    saved = exit_setup(monkeypatch, meta, [])
    api = ExitAPI(["AN"], close_status=403)
    ev = trader.exits(api, True, [])
    assert api.closed == ["AN"]
    assert ev == []                              # no "closed" event for a sell that was refused
    assert "AN" in saved["positions_meta.json"]  # still tracked, so the next run tries again


def test_successful_time_stop_is_recorded(monkeypatch):
    meta = {"AN": {"date": "2026-11-13", "person": "P", "entry": 100, "qty": 16}}
    saved = exit_setup(monkeypatch, meta, [])
    ev = trader.exits(ExitAPI(["AN"], close_status=200), True, [])
    assert [e["event"] for e in ev] == ["closed"] and "time stop" in ev[0]["reason"]
    assert "AN" not in saved["positions_meta.json"]


def test_untracked_held_stock_is_tracked_again_and_time_stopped(monkeypatch):
    ledger = [{"event": "opened", "ticker": "AN", "date": "2026-11-13", "price": 177.5, "qty": 16, "score": 90,
               "person": "P", "source": "insider", "signal": "s"},
              {"event": "close_failed", "ticker": "AN", "date": "2026-12-28", "pnl": 10.2}]
    exit_setup(monkeypatch, {}, ledger)
    api = ExitAPI(["AN"])
    ev = trader.exits(api, True, [])
    assert api.closed == ["AN"] and ev[0]["event"] == "closed"


def test_spac_leftover_without_opened_entry_is_left_alone(monkeypatch):
    exit_setup(monkeypatch, {}, [{"event": "opened", "ticker": "SCQCU", "date": "2026-10-30"}])
    api = ExitAPI(["SCQC", "SCQCW"])
    assert trader.exits(api, True, []) == [] and api.closed == []


def test_closed_stock_is_not_tracked_again(monkeypatch):
    ledger = [{"event": "opened", "ticker": "X", "date": "2026-11-01"},
              {"event": "closed", "ticker": "X", "date": "2026-11-10"}]
    saved = exit_setup(monkeypatch, {}, ledger)
    trader.exits(ExitAPI(["X"]), True, [])
    assert "X" not in saved["positions_meta.json"]


def test_red_day_brake_does_not_log_stocks_already_held(monkeypatch, tmp_path):
    setup(monkeypatch, tmp_path, {})
    logged = []
    monkeypatch.setattr(trader, "_log_blocks", lambda b: logged.extend(b))
    api = FakeAPI(-0.012, ["TEAM"])
    trader.enter(api, True, [sig("TEAM", 1), sig("BORR", 2)])
    assert [b["ticker"] for b in logged] == ["BORR"] and api.orders == []


def test_alpaca_close_waits_for_cancels(monkeypatch):
    import os
    monkeypatch.setenv("ALPACA_KEY", "k"); monkeypatch.setenv("ALPACA_SECRET", "s")
    from bots import alpaca
    calls = {"open": 0, "deleted": []}
    api = alpaca.Alpaca()
    def open_orders():
        calls["open"] += 1
        return [{"symbol": "AN", "id": "o1"}] if calls["open"] <= 2 else []
    api.open_orders = open_orders
    class R:
        status_code = 200
    monkeypatch.setattr(alpaca.requests, "delete", lambda url, **k: calls["deleted"].append(url) or R())
    monkeypatch.setattr(alpaca.time, "sleep", lambda s: None)
    assert api.close_position("AN") == 200
    assert calls["deleted"][-1].endswith("/v2/positions/AN") and calls["open"] >= 3
