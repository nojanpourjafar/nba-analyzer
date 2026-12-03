"""Spreads, the paper-bet profit chart, the calibration table and the optional Discord post."""

from datetime import datetime

import pandas as pd
import pytest

from nba_analyzer import notify
from nba_analyzer.dashboard import render
from nba_analyzer.live import SPREAD_SCALE, model_spread, spread_text

MINUS = chr(0x2212)


def test_spreads_follow_the_sportsbooks_scale():
    assert model_spread(0.5) == pytest.approx(0.0)
    assert model_spread(0.75) == pytest.approx(
        SPREAD_SCALE * 0.6745, abs=0.01
    )  # 75% is about a 7.5-point favourite
    assert model_spread(0.25) == pytest.approx(-model_spread(0.75))
    assert spread_text("BOS", "CHA", model_spread(0.85)) == f"BOS {MINUS}11.5"
    assert spread_text("BOS", "CHA", -3.2) == f"CHA {MINUS}3"
    assert spread_text("BOS", "CHA", 0.1) == "pick'em"


def _season_so_far(n):
    log = pd.DataFrame(
        {
            "game_id": [str(i) for i in range(n)],
            "date": "2026-11-30",
            "home": "BOS",
            "away": "CHA",
            "p_home": [0.75] * n,
            "p_elo": [0.7] * n,
        }
    )
    home_pts = [110 if i % 4 else 100 for i in range(n)]  # the home team wins 3 games in 4
    games = pd.DataFrame({"game_id": log["game_id"], "home_pts": home_pts, "away_pts": 105})
    market = pd.DataFrame(
        {
            "game_id": log["game_id"],
            "kind": "at_pick",
            "p_market": 0.6,
            "home_ml": -150,
            "away_ml": 130,
            "home_spread": 4.5,
        }
    )
    return log, games, market


def test_page_shows_spreads_profit_and_calibration():
    log, games, market = _season_so_far(60)
    tonight = log.iloc[[0]].assign(game_id="99", date="2026-12-01")  # locked, not played yet
    log = pd.concat([log, tonight], ignore_index=True)
    market = pd.concat([market, market.iloc[[0]].assign(game_id="99")], ignore_index=True)
    today = pd.DataFrame({"game_id": ["99"], "home": ["BOS"], "away": ["CHA"]})
    page = render(log, games, today, {}, datetime(2026, 11, 30, 18), market=market)
    assert f"BOS {MINUS}7.5" in page and f"Market's spread: BOS {MINUS}4.5" in page
    assert "Paper bets, running profit in units" in page and "break-even" in page
    # Every game is a paper bet on BOS at -150 (75% vs 60%): 45 wins x 2/3 unit - 15 losses = +15 units.
    assert "+15.00" in page
    assert "Well calibrated means" in page and "<td>70-80%</td><td class='num'>60</td>" in page


def test_calibration_waits_for_enough_games():
    log, games, market = _season_so_far(10)
    page = render(
        log, games, log[["game_id", "home", "away"]].iloc[:0], {}, datetime(2026, 11, 30), market=market
    )
    assert "appears after 50 graded games; 10 so far" in page


def test_discord_message_and_post(monkeypatch):
    added = pd.DataFrame({"game_id": ["1"], "home": ["SAC"], "away": ["DAL"], "p_home": [0.69]})
    reasons = pd.DataFrame({"game_id": ["1"], "home_out": [None], "away_out": [f"Kyrie Irving {MINUS}2.9"]})
    market = pd.DataFrame({"game_id": ["1"], "kind": ["at_pick"], "p_market": [0.74]})
    text = notify.picks_message(added, reasons, market)
    assert f"DAL @ SAC: **SAC 69%** (SAC {MINUS}5.5), market 74%. Out: Kyrie Irving" in text

    monkeypatch.delenv("DISCORD_WEBHOOK_URL", raising=False)
    assert notify.post_to_discord(text) is False  # no webhook configured: nothing is sent
    sent = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    def fake_urlopen(req, timeout):
        sent["url"], sent["body"] = req.full_url, req.data
        return Response()

    monkeypatch.setattr(notify.urllib.request, "urlopen", fake_urlopen)
    assert notify.post_to_discord(text, url="https://discord.com/api/webhooks/x/y")
    assert sent["url"].endswith("/x/y") and b'"parse": []' in sent["body"]  # never pings anyone
