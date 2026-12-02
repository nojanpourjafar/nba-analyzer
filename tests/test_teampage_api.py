"""Team pages, the JSON feed and tonight's headlines on the live page."""

import json
from datetime import datetime

import pandas as pd

from nba_analyzer.api import teams_feed, today_feed
from nba_analyzer.dashboard import render
from nba_analyzer.teampage import render_team


def test_team_page_shows_record_elo_rotation_and_graded_picks():
    history = pd.DataFrame(
        {
            "game_id": ["1", "2"],
            "date": pd.to_datetime(["2026-10-22", "2026-10-24"]),
            "team": "DEN",
            "opponent": ["LAL", "<b>X"],
            "elo": [1560.0, 1572.0],
            "won": [True, False],
            "home": [True, False],
        }
    )
    graded = pd.DataFrame(
        {
            "game_id": ["9"],
            "date": ["2026-11-30"],
            "home": ["DET"],
            "away": ["DEN"],
            "p_home": [0.47],
            "home_pts": [112],
            "away_pts": [99],
        }
    )
    pending = pd.DataFrame(
        {"game_id": ["10"], "date": ["2026-12-02"], "home": ["PHI"], "away": ["DEN"], "p_home": [0.26]}
    )
    roster = [
        {"name": "Nikola Jokić", "value": 5.6, "sit": 0.0},
        {"name": "Christian Braun", "value": 0.9, "sit": 0.5},
    ]
    page = render_team(
        "DEN",
        history,
        1566.0,
        roster,
        graded,
        pending,
        datetime(2026, 12, 2),
        {"rank": 16, "chance": 0.53},
        None,
    )
    assert "1-1" in page and "#16" in page and "1566" in page
    assert "Nikola Jokić" in page and "50% to sit" in page
    # The model gave DEN 53% at DET and DEN lost 99-112, so that pick was wrong.
    assert "53%" in page and "L 99-112" in page and "&#10007; wrong" in page
    assert "74%" in page and "to play" in page  # upcoming: DEN 74% at PHI
    raw = page.split("data-chart>")[1].split('<script type="application/json">')[1].split("</script>")[0]
    data = json.loads(raw)
    assert data["series"][0]["text"] == ["1560", "1572", "1566"]
    assert "<b>X" in data["label"][1]  # parsed back intact
    assert "the chart appears after the second day" in page  # no odds history yet
    assert "<b>X" not in page.replace(raw, "")  # but never as raw HTML


def test_feeds_list_todays_games_and_teams():
    log = pd.DataFrame(
        {
            "game_id": ["1"],
            "date": ["2026-12-02"],
            "home": ["BOS"],
            "away": ["CHA"],
            "p_home": [0.85],
            "p_elo": [0.76],
            "predicted_at": ["2026-12-02T21:46:00Z"],
        }
    )
    today = pd.DataFrame({"game_id": ["1", "2"], "home": ["BOS", "SAC"], "away": ["CHA", "PHX"]})
    market = pd.DataFrame({"game_id": ["1"], "kind": ["at_pick"], "p_market": [0.82]})
    reasons = pd.DataFrame(
        {
            "game_id": ["1"],
            "p_results": [0.64],
            "p_rosters": [0.85],
            "p_home": [0.85],
            "home_out": [None],
            "away_out": ["Somebody -1.0"],
        }
    )
    feed = today_feed(
        log, today, {"1": pd.Timestamp("2026-12-02 19:30")}, market, reasons, datetime(2026, 12, 2, 18)
    )
    boston, sacramento = feed["games"]
    assert boston["pick"] == "BOS" and boston["p_home"] == {
        "model": 0.85,
        "elo": 0.76,
        "market_at_pick": 0.82,
    }
    assert boston["why"]["results_and_home_court"] == 0.64 and boston["why"]["home_missing"] == ""
    assert boston["tipoff_et"] == "2026-12-02T19:30:00"
    assert sacramento["status"].startswith("predicted in the 3 hours")
    json.dumps(feed)  # serialisable

    rankings = pd.DataFrame(
        {
            "team": ["OKC"],
            "chance": [0.74],
            "elo": [1650.0],
            "lineup": [10.0],
            "lost": [0.0],
            "out": [[("Someone", 1.23)]],
        }
    )
    proj = pd.DataFrame(
        {
            "team": ["OKC"],
            "wins": [10],
            "losses": [10],
            "proj_wins": [46.2],
            "wins_lo": [39.0],
            "wins_hi": [53.0],
            "p_playoffs": [0.75],
            "p_conf": [0.03],
            "p_title": [0.01],
        }
    )
    teams = teams_feed(rankings, proj, datetime(2026, 12, 2))["teams"]
    assert teams[0]["power_rank"] == 1 and teams[0]["projection"]["record_now"] == "10-10"
    assert teams[0]["likely_out"] == [{"player": "Someone", "lineup_value": 1.23}]


def test_headlines_pick_the_closest_game_and_the_biggest_market_gap():
    log = pd.DataFrame(
        {
            "game_id": ["1", "2", "3"],
            "date": "2026-12-02",
            "home": ["BOS", "DAL", "PHI"],
            "away": ["CHA", "ORL", "DEN"],
            "p_home": [0.85, 0.48, 0.26],
            "p_elo": [0.76, 0.52, 0.53],
        }
    )
    market = pd.DataFrame(
        {
            "game_id": ["1", "2", "3"],
            "kind": "at_pick",
            "p_market": [0.82, 0.50, 0.36],
            "home_ml": [-600, -110, 235],
            "away_ml": [440, -110, -290],
        }
    )
    today = log[["game_id", "home", "away"]]
    games = pd.DataFrame(columns=["game_id", "home_pts", "away_pts"])
    page = render(log, games, today, {}, datetime(2026, 12, 2, 18), market=market)
    assert "Closest game tonight" in page and "ORL @ DAL" in page and "just 52%" in page
    assert "Biggest disagreement with the market" in page and "Model 74% for DEN, market 64%" in page


def test_team_page_charts_odds_once_two_days_are_logged(tmp_path):
    from nba_analyzer.season import log_projections

    proj = pd.DataFrame({"team": ["DEN"], "proj_wins": [53.2], "p_playoffs": [0.96], "p_title": [0.071]})
    path = tmp_path / "projections.csv"
    assert log_projections(proj, pd.Timestamp("2026-12-02 09:00"), path)
    assert not log_projections(
        proj.assign(p_title=0.5), pd.Timestamp("2026-12-02 21:00"), path
    )  # first of the day kept
    assert log_projections(proj.assign(p_title=0.09), pd.Timestamp("2026-12-03"), path)
    odds = pd.read_csv(path)
    assert odds["p_title"].tolist() == [0.071, 0.09]
    history = pd.DataFrame(columns=["game_id", "date", "team", "opponent", "elo", "won", "home"])
    empty = pd.DataFrame(columns=["game_id", "date", "home", "away", "p_home", "home_pts", "away_pts"])
    page = render_team(
        "DEN", history, 1566.0, [], empty, empty, datetime(2026, 12, 3), odds=odds[odds["team"] == "DEN"]
    )
    assert page.count('<div class="chart" data-chart>') == 2 and "Playoffs" in page and "Title" in page


def test_players_page_ranks_this_seasons_players():
    from test_live import _live_model

    from nba_analyzer.playerpage import player_table, render_players

    model = _live_model()
    table = player_table(model, min_minutes=50)
    assert table["rating"].is_monotonic_decreasing
    assert set(table["team"]) == {"BOS", "NYK"}
    star = table[table["player"] == "Star Player"].iloc[0]
    assert star["games"] == 5 and star["mpg"] == 36 and star["value"] > 0
    page = render_players(
        table.assign(player=table["player"].replace({"Bench Guy": "<i>Bench"})), datetime(2026, 12, 2)
    )
    assert "player-search" in page and "teams/BOS.html" in page
    assert "<i>Bench" not in page and "&lt;i&gt;Bench" in page
