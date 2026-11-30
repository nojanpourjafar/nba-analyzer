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


def test_paper_trade_skips_games_that_may_have_started():
    import importlib.util

    spec = importlib.util.spec_from_file_location("paper_trade", ROOT / "scripts" / "paper_trade.py")
    paper_trade = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(paper_trade)

    day = pd.Timestamp("2026-12-01")
    upcoming = pd.DataFrame({"game_id": ["a", "b", "c"], "date": [day, day, day + pd.Timedelta(days=1)]})
    injuries = pd.DataFrame({"game_id": ["a"], "tipoff": [day + pd.Timedelta(hours=19)]})

    morning = paper_trade.not_started(upcoming, injuries, day + pd.Timedelta(hours=10))
    evening = paper_trade.not_started(upcoming, injuries, day + pd.Timedelta(hours=17))
    assert morning.tolist() == [True, True, True]
    # By 5 PM a game with no report may already be under way, so it is skipped; a known 7 PM
    # tip-off and tomorrow's game are still predicted.
    assert evening.tolist() == [True, False, True]
