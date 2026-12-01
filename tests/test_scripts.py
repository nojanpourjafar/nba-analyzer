"""Smoke test: the backtest script runs end to end on simulated games plus odds."""

import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from nba_analyzer.simulate import simulate_seasons

ROOT = Path(__file__).resolve().parents[1]


def test_backtest_with_odds(tmp_path):
    games = simulate_seasons(seasons=2, teams=6, games_per_team=20)
    games.to_csv(tmp_path / "games.csv", index=False)
    odds = games[["date", "home", "away"]].iloc[::2].assign(home_ml=-150, away_ml=130)
    odds.to_csv(tmp_path / "odds.csv", index=False)

    out = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts" / "backtest.py"),
            "--games",
            str(tmp_path / "games.csv"),
            "--odds",
            str(tmp_path / "odds.csv"),
            "--out",
            str(tmp_path / "pred.csv"),
        ],
        capture_output=True,
        text=True,
        check=True,
        # Find the package even if this Python doesn't have it installed (e.g. conda's base).
        env={**os.environ, "PYTHONPATH": str(ROOT)},
    ).stdout
    assert "Model vs market (30 of 60 scored games have odds)" in out
    assert "market" in out
    pred = pd.read_csv(tmp_path / "pred.csv")
    assert np.isclose(pred["p_market"].dropna(), 0.6 / (0.6 + 100 / 230)).all()


def test_paper_trade_predicts_only_games_about_to_start():
    import importlib.util

    spec = importlib.util.spec_from_file_location("paper_trade", ROOT / "scripts" / "paper_trade.py")
    paper_trade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paper_trade)

    day = pd.Timestamp("2026-12-01")
    hours = pd.Timedelta(hours=1)
    upcoming = pd.DataFrame({"game_id": ["a", "b", "c"], "date": [day, day, day + 24 * hours]})
    tipoffs = pd.Series({"a": day + 19 * hours})  # 7 PM; b has no tip-off time yet

    def due_at(hour):
        return paper_trade.due(upcoming, tipoffs, day + hour * hours, hours=3).tolist()

    assert due_at(8) == [False, False, False]  # too early for anything
    assert due_at(10) == [False, True, False]  # b might tip off at noon
    assert due_at(17) == [True, False, False]  # a is 2 hours away; b may have started
    assert due_at(19) == [False, False, False]  # a has tipped off; c is tomorrow


def test_paper_trade_falls_back_when_the_official_report_fails(monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("paper_trade", ROOT / "scripts" / "paper_trade.py")
    paper_trade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paper_trade)

    def broken(*args, **kwargs):
        raise OSError("site down")

    monkeypatch.setattr(paper_trade.official, "fetch_report", broken)
    tipoffs = pd.Series({"a": pd.Timestamp("2026-12-01 19:00")})
    rows, out = paper_trade.official_reports(
        pd.Timestamp("2026-12-01 17:00"), pd.DataFrame(), pd.DataFrame(), tipoffs, 3
    )
    assert rows.empty
    assert out.equals(tipoffs)


def test_market_odds_survive_a_day_with_no_open_games(monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("paper_trade", ROOT / "scripts" / "paper_trade.py")
    paper_trade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paper_trade)
    from nba_analyzer.espn import parse_scoreboard

    tomorrow = {
        "date": "2026-12-02T00:00Z",
        "competitions": [
            {
                "status": {"type": {"state": "pre"}},
                "competitors": [
                    {"homeAway": "home", "team": {"abbreviation": "CLE"}},
                    {"homeAway": "away", "team": {"abbreviation": "IND"}},
                ],
                "odds": [
                    {"moneyline": {"home": {"close": {"odds": "-158"}}, "away": {"close": {"odds": "+133"}}}}
                ],
            }
        ],
    }
    days = {
        pd.Timestamp("2026-11-30").date(): {"events": []},
        pd.Timestamp("2026-12-01").date(): {"events": [tomorrow]},
    }
    monkeypatch.setattr(paper_trade.espn, "fetch_odds", lambda day: parse_scoreboard(days[day]))
    schedule = pd.DataFrame(
        {"game_id": ["g1"], "date": pd.to_datetime(["2026-12-01"]), "home": ["CLE"], "away": ["IND"]}
    )
    odds = paper_trade.market_odds(pd.Timestamp("2026-11-30"), schedule)
    assert odds["game_id"].tolist() == ["g1"]


def test_same_night_finals_fill_in_until_the_official_data_arrives(monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("paper_trade", ROOT / "scripts" / "paper_trade.py")
    paper_trade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paper_trade)

    day = pd.Timestamp("2026-11-30")
    espn_rows = pd.DataFrame(
        {
            "date": [day, day],
            "home": ["SAC", "MIL"],
            "away": ["NOP", "SAS"],
            "home_pts": [118, 99],
            "away_pts": [121, 1],
        }
    )
    monkeypatch.setattr(
        paper_trade.espn, "fetch_finals", lambda d: espn_rows if d == day.date() else espn_rows.iloc[:0]
    )
    schedule = pd.DataFrame(
        {
            "game_id": ["g1", "g2"],
            "season": "2026-27",
            "date": [day, day],
            "home": ["SAC", "MIL"],
            "away": ["NOP", "SAS"],
        }
    )
    finals = paper_trade.final_scores(day + pd.Timedelta(days=1), schedule)
    official = pd.DataFrame(
        {
            "game_id": ["g2"],
            "season": "2026-27",
            "home": ["MIL"],
            "away": ["SAS"],
            "home_pts": [99],
            "away_pts": [120],
        }
    )
    results = paper_trade.with_finals(official, finals).set_index("game_id")
    assert results.loc["g1", "away_pts"] == 121  # from ESPN, the same night
    assert results.loc["g2", "away_pts"] == 120  # the official score wins where both exist
