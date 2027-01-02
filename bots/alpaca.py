"""Thin Alpaca client. Paper trading endpoint only; keys come from repo secrets."""
import os
import time
from datetime import timedelta

import requests

from .common import now_utc

TRADE = os.environ.get("ALPACA_BASE_URL", "https://paper-api.alpaca.markets")
DATA = "https://data.alpaca.markets"

if "paper" not in TRADE:
    raise SystemExit("Refusing to run: ALPACA_BASE_URL is not a paper trading endpoint.")


class Alpaca:
    def __init__(self):
        key, secret = os.environ.get("ALPACA_KEY"), os.environ.get("ALPACA_SECRET")
        if not key or not secret:
            raise SystemExit("ALPACA_KEY / ALPACA_SECRET are not set in the repo secrets.")
        self.h = {"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret}

    def _get(self, base, path, **params):
        r = requests.get(base + path, headers=self.h, params=params, timeout=30)
        r.raise_for_status()
        return r.json()

    # account / market
    def account(self):
        return self._get(TRADE, "/v2/account")

    def clock(self):
        return self._get(TRADE, "/v2/clock")

    def positions(self):
        return self._get(TRADE, "/v2/positions")

    def open_orders(self):
        return self._get(TRADE, "/v2/orders", status="open", limit=500)

    def last_sell_fill(self, sym):
        try:
            orders = self._get(TRADE, "/v2/orders", status="closed", symbols=sym, limit=20, nested="true")
        except requests.HTTPError:
            return None
        flat = []
        for o in orders:
            flat.append(o)
            flat.extend(o.get("legs") or [])
        sells = [o for o in flat if o.get("side") == "sell" and o.get("filled_avg_price")]
        sells.sort(key=lambda o: o.get("filled_at") or "", reverse=True)
        if not sells:
            return None
        o = sells[0]
        self.last_exit_detail = {k: o.get(k) for k in ("type", "stop_price", "limit_price", "filled_qty",
                                                        "filled_avg_price", "filled_at", "status")}
        return float(o["filled_avg_price"])

    def asset(self, sym):
        try:
            return self._get(TRADE, f"/v2/assets/{sym}")
        except requests.HTTPError:
            return None

    # data
    def last_price(self, sym):
        try:
            return float(self._get(DATA, f"/v2/stocks/{sym}/trades/latest", feed="iex")["trade"]["p"])
        except (requests.HTTPError, KeyError, TypeError, ValueError):
            return None

    def day_change(self, sym="SPY"):
        """Today's move vs the previous close, e.g. -0.012 for down 1.2%. None if unavailable."""
        try:
            s = self._get(DATA, f"/v2/stocks/{sym}/snapshot", feed="iex")
            now = float(s["latestTrade"]["p"])
            prev = float(s["prevDailyBar"]["c"])
            return now / prev - 1 if prev else None
        except (requests.HTTPError, KeyError, TypeError, ValueError):
            return None

    def close_on(self, sym, day):
        """Closing price on (or the first trading day after) a date."""
        start = day.isoformat()
        end = (day + timedelta(days=7)).isoformat()
        try:
            bars = self._get(DATA, f"/v2/stocks/{sym}/bars", timeframe="1Day", start=start, end=end,
                             feed="iex", limit=5).get("bars") or []
        except requests.HTTPError:
            return None
        return float(bars[0]["c"]) if bars else None

    # orders
    def cancel_order(self, order_id):
        return requests.delete(f"{TRADE}/v2/orders/{order_id}", headers=self.h, timeout=30).status_code

    def bracket_buy(self, sym, qty, stop_price, take_price, client_id, limit=None):
        """Entry is a limit order capped at `limit`, so a stale quote cannot buy far above it."""
        body = {
            "symbol": sym, "qty": str(qty), "side": "buy", "time_in_force": "gtc",
            **({"type": "limit", "limit_price": f"{limit:.2f}"} if limit else {"type": "market"}),
            "order_class": "bracket", "client_order_id": client_id[:48],
            "take_profit": {"limit_price": f"{take_price:.2f}"},
            "stop_loss": {"stop_price": f"{stop_price:.2f}"},
        }
        r = requests.post(TRADE + "/v2/orders", headers=self.h, json=body, timeout=30)
        return r.status_code, r.json() if r.content else {}

    def close_position(self, sym, wait_s=15):
        """Cancel the bracket legs, wait until Alpaca has released the shares, then sell.

        Returns the HTTP status of the sell. Cancels are not instant: selling straight after them
        can be refused because the shares are still held by the stop order (AN on 2026-12-28).
        """
        for o in self.open_orders():
            if o.get("symbol") == sym:
                requests.delete(f"{TRADE}/v2/orders/{o['id']}", headers=self.h, timeout=30)
        for _ in range(wait_s):
            if not any(o.get("symbol") == sym for o in self.open_orders()):
                break
            time.sleep(1)
        r = requests.delete(f"{TRADE}/v2/positions/{sym}", headers=self.h, timeout=30)
        return r.status_code


def market_is_open(api):
    try:
        return bool(api.clock().get("is_open"))
    except requests.RequestException:
        return False


def utc_now():
    return now_utc()
