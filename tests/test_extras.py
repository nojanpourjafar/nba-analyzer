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


def test_rss_feed_lists_picks_with_reasons():
    import xml.etree.ElementTree as ET

    from nba_analyzer.feed import rss

    log = pd.DataFrame(
        {
            "game_id": ["1", "2"],
            "date": ["2026-12-02", "2026-12-03"],
            "home": ["SAC", "<B>"],
            "away": ["DAL", "X"],
            "p_home": [0.69, 0.4],
            "p_elo": [0.41, 0.5],
            "predicted_at": ["2026-12-02T22:44:00Z", "2026-12-03T21:00:00Z"],
        }
    )
    reasons = pd.DataFrame(
        {
            "game_id": ["1"],
            "p_results": [0.44],
            "p_rosters": [0.40],
            "p_home": [0.69],
            "home_out": [None],
            "away_out": ["Kyrie Irving -2.9"],
        }
    )
    xml = rss(log, reasons, datetime(2026, 12, 3, 22))
    items = ET.fromstring(xml).find("channel").findall("item")  # well-formed, names escaped
    assert [i.find("title").text for i in items] == [
        f"X at <B>: X 60% (X {MINUS}3)",
        f"DAL at SAC: SAC 69% (SAC {MINUS}5.5)",
    ]
    assert "Out: Kyrie Irving -2.9" in items[1].find("description").text


def test_team_pages_list_next_games_and_tonight_lists_absences():
    from test_live import _live_model

    from nba_analyzer.site import upcoming_chances

    model = _live_model()
    schedule = pd.DataFrame(
        {
            "date": pd.to_datetime(["2024-01-20", "2024-01-22", "2024-01-25"]),
            "home": ["BOS", "NYK", None],
            "away": ["NYK", "BOS", None],
        }
    )
    nxt = upcoming_chances(model, schedule, "BOS", pd.Timestamp("2024-01-19").date())
    assert nxt["opponent"].tolist() == ["NYK", "NYK"]  # the undecided game is skipped
    assert nxt.iloc[0]["chance"] > 0.5 and bool(nxt.iloc[0]["home"]) and not bool(nxt.iloc[1]["home"])

    matchup = {
        "teams": {
            "PHI": {
                "elo": 1500.0,
                "players": [
                    {"name": "Joel Embiid", "value": 1.6, "sit": 1.0},
                    {"name": "Bench", "value": 0.2, "sit": 1.0},
                ],
            }
        },
        "weights": {"const": 0.1, "elo": 0.6, "lineup": 0.17},
        "home_adv": 40.0,
        "elo_per_point": 28.0,
    }
    empty = pd.DataFrame(columns=["game_id", "date", "home", "away", "p_home", "p_elo"])
    today = pd.DataFrame({"game_id": ["9", "10"], "home": ["PHI", None], "away": ["DEN", None]})
    games = pd.DataFrame(columns=["game_id", "home_pts", "away_pts"])
    page = render(empty, games, today, {}, datetime(2026, 12, 2, 18), matchup=matchup)
    assert "Biggest absences tonight" in page and "Joel Embiid" in page and "Bench" not in page
    assert 'id="theme-toggle"' in page and "feed.xml" in page


def test_time_machine_embeds_every_game_without_market_prices():
    import json
    import re

    from nba_analyzer.timemachine import render_time_machine, time_machine_data

    pred = pd.DataFrame(
        {
            "game_id": ["1", "2", "3"],
            "season": ["2024-25", "2024-25", "2025-26"],
            "date": pd.to_datetime(["2024-12-30", "2024-12-30", "2025-10-21"]),
            "home": ["SAC", "NOP", "OKC"],
            "away": ["DAL", "LAC", "HOU"],
            "p_home": [0.407, 0.31, 0.7],
            "p_model": [0.691, 0.37, None],
            "p_market": [0.737, 0.3, 0.7],
            "home_pts": [110, 113, 125],
            "away_pts": [100, 116, 124],
            "home_loss": [0.04, None, 0.0],
            "away_loss": [6.76, 0.7, 0.0],
        }
    )
    data = time_machine_data(pred)
    assert data["seasons"] == ["2024-25"]  # games the model didn't predict are left out
    sac = data["games"][0]
    assert [data["teams"][sac[2]], data["teams"][sac[3]], sac[4], sac[5], sac[6], sac[7], sac[9]] == [
        "SAC",
        "DAL",
        0.691,
        0.407,
        110,
        100,
        6.8,
    ]
    page = render_time_machine(pred)
    raw = re.search(r'id="tm-data">(.*?)</script>', page, re.S).group(1)
    assert json.loads(raw) == data and "0.737" not in page  # no market prices published
