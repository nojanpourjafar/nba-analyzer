"""The full model: Elo plus player-based lineup strength, re-fitted before every season.

prepare() runs Elo and adds each team's expected lineup strength from player ratings and the
last injury report before tip-off. predict_walk_forward() then fits a logistic regression of the
home win on those inputs using only earlier seasons, and predicts each season in turn, so every
prediction is one that could have been made at the time.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from nba_analyzer.elo import EloModel, run_elo
from nba_analyzer.evaluate import _fit_logistic
from nba_analyzer.features import add_lineup_strength, pregame_injuries
from nba_analyzer.players import fit_box_weights, rate_players

BOX_WEIGHT_SEASONS = ["2015-16", "2016-17", "2017-18"]  # before any season the model is tested on
FEATURES = {
    "elo": lambda r: r["spread"] / 10,  # Elo's expected margin, in tens of points
    "lineup": lambda r: r["home_lineup"] - r["away_lineup"],  # expected lineup value gap, points
}


def prepare(
    games: pd.DataFrame,
    player_games: pd.DataFrame,
    injuries: pd.DataFrame,
    elo: EloModel | None = None,
    box_seasons: list[str] = BOX_WEIGHT_SEASONS,
) -> pd.DataFrame:
    """Elo results plus lineup strength for every game (NaN lineup where there's no report)."""
    results, _ = run_elo(games, elo or EloModel(home_adv=40.0))
    weights = fit_box_weights(player_games, box_seasons)
    rated = rate_players(player_games, weights)
    return add_lineup_strength(results, rated, pregame_injuries(injuries))


def _design(results: pd.DataFrame, features: tuple[str, ...]) -> np.ndarray:
    return np.column_stack([np.ones(len(results))] + [FEATURES[f](results).to_numpy(float) for f in features])


def predict_walk_forward(
    results: pd.DataFrame, features: tuple[str, ...] = ("elo", "lineup"), first_test: str = "2019-20"
) -> tuple[pd.DataFrame, dict[str, dict[str, float]]]:
    """Add p_model: for each season from `first_test`, fitted on earlier seasons only.

    Games missing any input (e.g. no injury report) are neither fitted on nor predicted.
    Returns the results with p_model (NaN where not predicted) and the weights fitted for each
    season.
    """
    usable = pd.concat([FEATURES[f](results) for f in features], axis=1).notna().all(axis=1)
    out = results.assign(p_model=np.nan)
    weights = {}
    for season in sorted(s for s in results["season"].unique() if s >= first_test):
        train = results[usable & (results["season"] < season)]
        test = usable & (results["season"] == season)
        if train.empty or not test.any():
            continue
        w = _fit_logistic(_design(train, features), train["home_win"].to_numpy())
        out.loc[test, "p_model"] = 1 / (1 + np.exp(-_design(results[test], features) @ w))
        weights[season] = dict(zip(["const", *features], w.round(3), strict=True))
    return out, weights
