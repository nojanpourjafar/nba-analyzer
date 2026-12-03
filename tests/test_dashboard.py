"""The live page renders today's picks, the record and the chart, and escapes what it shows."""

from datetime import datetime

import pandas as pd

from nba_analyzer.dashboard import render


def test_page_shows_picks_record_and_waiting_games():
    log = pd.DataFrame(
        {
            "game_id": ["1", "2", "3"],
            "date": ["2026-11-29", "2026-11-29", "2026-11-30"],
            "home": ["UTA", "POR", "CHA"],
            "away": ["PHX", "NOP", "WAS"],
            "p_home": [0.30, 0.78, 0.59],
            "p_elo": [0.31, 0.78, 0.70],
        }
    )
    games = pd.DataFrame({"game_id": ["1", "2"], "home_pts": [112, 112], "away_pts": [105, 109]})
    today = pd.DataFrame({"game_id": ["3", "4"], "home": ["CHA", "SAC"], "away": ["WAS", "<b>NOP"]})
    tipoffs = {"3": pd.Timestamp("2026-11-30 19:00"), "4": pd.Timestamp("2026-11-30 22:00")}
    page = render(log, games, today, tipoffs, datetime(2026, 11, 30, 18, 0))
    assert "1-1" in page  # PHX picked and lost, POR picked and won
    assert "<span class='team-name'>CHA</span><span class='big'>59%</span>" in page  # today's locked pick
    assert "Predicted in the 3 hours before tip-off" in page  # game 4 not locked yet
    assert "<b>NOP" not in page and "&lt;b&gt;NOP" in page  # names are escaped
    assert '<svg id="chart"' in page


def test_page_with_nothing_graded_yet():
    empty = pd.DataFrame(columns=["game_id", "date", "home", "away", "p_home", "p_elo"])
    games = pd.DataFrame(columns=["game_id", "home_pts", "away_pts"])
    page = render(empty, games, pd.DataFrame(columns=["game_id", "home", "away"]), {}, datetime(2026, 12, 1))
    assert "No games today." in page and "<svg" not in page


def test_page_shows_power_rankings():
    empty = pd.DataFrame(columns=["game_id", "date", "home", "away", "p_home", "p_elo"])
    games = pd.DataFrame(columns=["game_id", "home_pts", "away_pts"])
    rankings = pd.DataFrame(
        {
            "team": ["OKC", "DEN"],
            "chance": [0.74, 0.55],
            "elo": [1650.0, 1580.0],
            "lineup": [10.0, 6.0],
            "lost": [0.0, 4.2],
            "out": [[], [("Jamal Murray", 2.5), ("<i>Aaron Gordon", 1.7)]],
        }
    )
    page = render(
        empty, games, pd.DataFrame(columns=["game_id", "home", "away"]), {}, datetime(2026, 12, 1), rankings
    )
    assert "Power rankings" in page and "74%" in page
    assert "Jamal Murray (2.5)" in page and "&lt;i&gt;Aaron Gordon (1.7)" in page


def test_page_compares_with_the_market():
    log = pd.DataFrame(
        {
            "game_id": ["1", "2"],
            "date": ["2026-11-29", "2026-11-30"],
            "home": ["UTA", "CHA"],
            "away": ["PHX", "WAS"],
            "p_home": [0.30, 0.65],
            "p_elo": [0.31, 0.70],
        }
    )
    games = pd.DataFrame({"game_id": ["1"], "home_pts": [112], "away_pts": [105]})
    market = pd.DataFrame(
        {
            "game_id": ["1", "2"],
            "kind": ["at_pick", "at_pick"],
            "p_market": [0.45, 0.55],
            "home_ml": [120, -125],
            "away_ml": [-140, 105],
        }
    )
    today = pd.DataFrame({"game_id": ["2"], "home": ["CHA"], "away": ["WAS"]})
    page = render(log, games, today, {}, datetime(2026, 11, 30, 18), market=market)
    assert "Against the betting market (1 games)" in page
    assert "paper bet" in page  # CHA: model 65% vs market 55%
    assert "Paper bets" in page and "-1.00 u" in page  # game 1: bet PHX, lost


def test_page_explains_each_locked_pick():
    log = pd.DataFrame(
        {
            "game_id": ["9"],
            "date": ["2026-12-01"],
            "home": ["SAC"],
            "away": ["DAL"],
            "p_home": [0.69],
            "p_elo": [0.41],
        }
    )
    reasons = pd.DataFrame(
        {
            "game_id": ["9"],
            "p_results": [0.44],
            "p_rosters": [0.40],
            "p_home": [0.69],
            "home_out": [""],
            "away_out": [f"Kyrie Irving {chr(0x2212)}2.9; <b>Luka"],
        }
    )
    today = pd.DataFrame({"game_id": ["9"], "home": ["SAC"], "away": ["DAL"]})
    games = pd.DataFrame(columns=["game_id", "home_pts", "away_pts"])
    page = render(log, games, today, {}, datetime(2026, 12, 1, 18), reasons=reasons)
    assert (
        "Why SAC: Results and home court: 44% &rarr; full rosters: 40% &rarr; tonight's injury report: 69%"
        in page
    )
    assert "DAL without Kyrie Irving" in page and "&lt;b&gt;Luka" in page


def test_matchup_panel_embeds_data_safely():
    import json
    import re

    empty = pd.DataFrame(columns=["game_id", "date", "home", "away", "p_home", "p_elo"])
    games = pd.DataFrame(columns=["game_id", "home_pts", "away_pts"])
    matchup = {
        "teams": {
            "DEN": {"elo": 1580.0, "players": [{"name": "Nikola Jokić", "value": 6.1, "sit": 0.0}]},
            "SAS": {"elo": 1670.0, "players": [{"name": "</script><b>x & y", "value": 4.7, "sit": 0.5}]},
        },
        "weights": {"const": 0.12, "elo": 0.65, "lineup": 0.17},
        "home_adv": 40.0,
        "elo_per_point": 28.0,
    }
    page = render(
        empty,
        games,
        pd.DataFrame(columns=["game_id", "home", "away"]),
        {},
        datetime(2026, 12, 2),
        matchup=matchup,
    )
    assert "Try a matchup" in page and "</script><b>" not in page
    raw = re.search(r"id='matchup-data'[^>]*>(.*?)</script>", page, re.S).group(1)
    assert json.loads(raw) == matchup  # names survive exactly, accents and all
