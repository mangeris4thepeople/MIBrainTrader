"""The workflow must start the network inside market hours often enough to survive late or dropped runs."""
import re
from pathlib import Path

WF = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "network.yml"


def crons():
    return [tuple(int(x) for x in m.groups()) for m in re.finditer(r'^\s*- cron: "(\d+) (\d+) \* \* 1-5"', WF.read_text(), re.M)]


def test_starts_cover_market_hours_on_off_minutes():
    mins = sorted(h * 60 + m for m, h in crons() if h != 23)
    assert all(m % 15 != 0 for m in mins), "avoid :00 :15 :30 :45, GitHub delays those"
    window = [m for m in mins if 14 * 60 + 30 <= m <= 21 * 60]
    assert len(window) >= 10
    assert window[0] <= 14 * 60 + 40
    assert window[-1] >= 20 * 60
    assert all(b - a <= 45 for a, b in zip(window, window[1:])), "gap over 45 minutes"


def test_evening_cron_and_dispatch_kept():
    text = WF.read_text()
    assert '"17 23 * * 1-5"' in text and "workflow_dispatch:" in text
