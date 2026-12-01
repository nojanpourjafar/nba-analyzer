"""Live betting odds and same-night final scores from ESPN's public scoreboard (no key needed).

The scoreboard carries each upcoming game's moneylines and point spread until tip-off and drops
them once the game is over, so the paper-trading job records the market's price itself when it
locks a prediction, and again just before tip-off (the closing line). Final scores appear there
minutes after a game ends, a day before the official dataset, so live predictions are graded the
same night; the model itself still learns only from the official data.
"""

from __future__ import annotations

import json
import urllib.request
from datetime import date
from zoneinfo import ZoneInfo

import pandas as pd

from nba_analyzer.market import american_to_prob, fair_probs
from nba_analyzer.teams import normalize_team

URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={day:%Y%m%d}"
EASTERN = ZoneInfo("America/New_York")
ODDS_COLUMNS = ["date", "home", "away", "tipoff", "provider", "home_ml", "away_ml", "home_spread", "p_market"]


def _american(text) -> float | None:
    """'-158' -> -158.0, '+133' -> 133.0, 'EVEN' -> 100.0; anything else -> None."""
    if text is None:
        return None
    text = str(text).strip().upper()
    if text in ("EVEN", "EV"):
        return 100.0
    try:
        value = float(text)
    except ValueError:
        return None
    return value if abs(value) >= 100 else None


def _close(odds: dict, market: str, side: str, field: str):
    entry = (odds.get(market) or {}).get(side) or {}
    return (entry.get("close") or entry.get("open") or {}).get(field)


def parse_scoreboard(data: dict) -> pd.DataFrame:
    """Scoreboard JSON -> one row per game not yet started that has both moneylines.

    p_market is the home team's chance with the bookmaker's margin removed. home_spread is the
    expected home margin (positive = home favoured), the convention market.load_odds uses.
    """
    rows = []
    for event in data.get("events", []):
        comp = (event.get("competitions") or [{}])[0]
        if (comp.get("status") or event.get("status") or {}).get("type", {}).get("state") != "pre":
            continue  # started or finished: the line is no longer a pre-game price
        teams = {
            t.get("homeAway"): normalize_team(t["team"]["abbreviation"]) for t in comp.get("competitors", [])
        }
        odds = (comp.get("odds") or [None])[0]
        if odds is None or set(teams) != {"home", "away"}:
            continue
        home_ml = _american(_close(odds, "moneyline", "home", "odds"))
        away_ml = _american(_close(odds, "moneyline", "away", "odds"))
        if home_ml is None or away_ml is None:
            continue
        line = _close(odds, "pointSpread", "home", "line")
        try:
            home_spread = -float(line)
        except (TypeError, ValueError):
            home_spread = None
        tip = pd.Timestamp(event["date"]).tz_convert(EASTERN).tz_localize(None)
        p_home, _ = fair_probs(american_to_prob(home_ml), american_to_prob(away_ml))
        rows.append(
            {
                "date": tip.normalize(),
                "home": teams["home"],
                "away": teams["away"],
                "tipoff": tip,
                "provider": (odds.get("provider") or {}).get("name", ""),
                "home_ml": home_ml,
                "away_ml": away_ml,
                "home_spread": home_spread,
                "p_market": round(float(p_home), 4),
            }
        )
    out = pd.DataFrame(rows, columns=ODDS_COLUMNS)
    # Typed even when empty (e.g. every game today has started), so days can be combined.
    for col in ("date", "tipoff"):
        out[col] = pd.to_datetime(out[col]).astype("datetime64[ns]")
    for col in ("home_ml", "away_ml", "home_spread", "p_market"):
        out[col] = pd.to_numeric(out[col]).astype(float)
    return out


def _scoreboard(day: date, timeout: float) -> dict:
    req = urllib.request.Request(URL.format(day=day), headers={"User-Agent": "nba-analyzer"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)


def fetch_odds(day: date, timeout: float = 20.0) -> pd.DataFrame:
    """Pre-game odds for the games on `day` (US Eastern date)."""
    return parse_scoreboard(_scoreboard(day, timeout))


FINAL_COLUMNS = ["date", "home", "away", "home_pts", "away_pts"]


def parse_finals(data: dict) -> pd.DataFrame:
    """Scoreboard JSON -> final scores of completed games (postponed or unfinished games excluded)."""
    rows = []
    for event in data.get("events", []):
        comp = (event.get("competitions") or [{}])[0]
        status = (comp.get("status") or event.get("status") or {}).get("type", {})
        if not status.get("completed") or status.get("name") != "STATUS_FINAL":
            continue
        sides = {t.get("homeAway"): t for t in comp.get("competitors", [])}
        try:
            home_pts, away_pts = int(sides["home"]["score"]), int(sides["away"]["score"])
        except (KeyError, TypeError, ValueError):
            continue
        rows.append(
            {
                "date": pd.Timestamp(event["date"]).tz_convert(EASTERN).tz_localize(None).normalize(),
                "home": normalize_team(sides["home"]["team"]["abbreviation"]),
                "away": normalize_team(sides["away"]["team"]["abbreviation"]),
                "home_pts": home_pts,
                "away_pts": away_pts,
            }
        )
    out = pd.DataFrame(rows, columns=FINAL_COLUMNS)
    out["date"] = pd.to_datetime(out["date"]).astype("datetime64[ns]")
    return out


def fetch_finals(day: date, timeout: float = 20.0) -> pd.DataFrame:
    """Final scores of the games on `day` (US Eastern date), minutes after each one ends."""
    return parse_finals(_scoreboard(day, timeout))
