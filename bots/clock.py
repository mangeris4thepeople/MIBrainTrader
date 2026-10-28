"""Prints the market state for the session loop: open, soon (opens within 2 hours) or closed."""
from datetime import datetime

from .alpaca import Alpaca

if __name__ == "__main__":
    try:
        c = Alpaca().clock()
    except Exception:  # noqa: BLE001  if the clock is unreachable, let the loop try again
        print("soon")
        raise SystemExit(0)
    if c.get("is_open"):
        print("open")
    else:
        nxt = datetime.fromisoformat(c["next_open"].replace("Z", "+00:00"))
        now = datetime.fromisoformat(c["timestamp"].replace("Z", "+00:00"))
        print("soon" if (nxt - now).total_seconds() <= 120 * 60 else "closed")
