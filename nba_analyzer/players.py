"""Player ratings from box scores, using only games before each date.

1. Box weights: how a player's per-48-minute box score (points, shots, rebounds, assists,
   turnovers...) relates to his team's per-48 plus-minus while he plays. Fitted once, by
   weighted ridge regression, on early seasons only, so later seasons are never peeked at.
   It is a simple cousin of public "box plus-minus" metrics.
2. Ratings: each player's minutes-weighted, exponentially fading average of that box value,
   shrunk toward replacement level when he has played little. A rating for a game uses only
   his earlier games.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

BOX_STATS = ["pts", "fga", "fta", "fg3m", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]
REPLACEMENT = -2.0  # rating of a freely available player, in points per 48 minutes
PRIOR_MINUTES = 300.0  # minutes of replacement-level play every player starts with
DECAY = 0.97  # weight kept by older games each time a player plays (half-life ~23 games)


def _per48(player_games: pd.DataFrame) -> np.ndarray:
    minutes = player_games["minutes"].to_numpy(float)
    stats = player_games[BOX_STATS].to_numpy(float) / minutes[:, None] * 48
    return np.column_stack([np.ones(len(player_games)), stats])


def fit_box_weights(player_games: pd.DataFrame, seasons: list[str], ridge: float = 50.0) -> pd.Series:
    """Weights turning a per-48 box score into points per 48 minutes, fitted on `seasons`."""
    train = player_games[player_games["season"].isin(seasons) & (player_games["minutes"] > 0)]
    if train.empty:
        raise ValueError(f"No player games in {seasons} to fit box weights on")
    X = _per48(train)
    y = train["plus_minus"].to_numpy(float) / train["minutes"].to_numpy(float) * 48
    w = train["minutes"].to_numpy(float)
    coef = np.linalg.solve(X.T @ (X * w[:, None]) + ridge * np.eye(X.shape[1]), X.T @ (w * y))
    return pd.Series(coef, index=["const", *BOX_STATS])


def rate_players(
    player_games: pd.DataFrame,
    weights: pd.Series,
    replacement: float = REPLACEMENT,
    prior_minutes: float = PRIOR_MINUTES,
    decay: float = DECAY,
    season_carry: float = 1.0,
) -> pd.DataFrame:
    """Add box_value (this game, per 48), rating (before this game) and rating_after.

    rating_after is what a player is rated going into his next game; it is what to use for a
    player who sits out, since his last game is already known by then. season_carry < 1 fades a
    player's history extra at the start of each season (1.0 = no extra fade).
    """
    pg = player_games.sort_values(["date", "game_id"]).reset_index(drop=True)
    pg = pg[pg["minutes"] > 0].reset_index(drop=True)
    order = ["const", *BOX_STATS]
    if set(weights.index) != set(order):
        raise ValueError(f"weights must have exactly {order}")
    pg["box_value"] = _per48(pg) @ weights.reindex(order).to_numpy()  # match by name, not position
    num: dict[int, float] = {}
    den: dict[int, float] = {}
    before = np.empty(len(pg))
    after = np.empty(len(pg))
    last_season: dict[int, str] = {}
    rows = zip(pg["player_id"], pg["minutes"], pg["box_value"], pg["season"], strict=True)
    for i, (pid, minutes, value, season) in enumerate(rows):
        n, d = num.get(pid, 0.0), den.get(pid, 0.0)
        if season_carry != 1.0 and last_season.get(pid, season) != season:
            n, d = n * season_carry, d * season_carry  # new season: lean less on last season
        last_season[pid] = season
        before[i] = (n + replacement * prior_minutes) / (d + prior_minutes)
        n, d = n * decay + value * minutes, d * decay + minutes
        num[pid], den[pid] = n, d
        after[i] = (n + replacement * prior_minutes) / (d + prior_minutes)
    pg["rating"] = before
    pg["rating_after"] = after
    return pg
