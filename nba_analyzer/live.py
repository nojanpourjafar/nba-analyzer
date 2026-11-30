"""Live predictions for upcoming games, and an append-only paper-trading log.

Uses exactly the evaluated model (model.py): Elo through every game played so far, each team's
expected lineup from current player ratings, recent minutes and the latest injury report, and
the combining regression fitted on every completed game. A game's first logged prediction is
final: later runs skip games already in the log, so the record can't be improved with hindsight.

Live predictions use the latest injury report available when they are made (sportsdataverse
updates about once a day), which can be earlier than the "an hour before tip-off" report the
backtest uses; the log records which report each prediction used.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from nba_analyzer.elo import EloModel, run_elo
from nba_analyzer.evaluate import _fit_logistic
from nba_analyzer.features import add_lineup_strength, pregame_injuries
from nba_analyzer.model import FEATURES, _design, player_ratings
from nba_analyzer.rapm import REPLACEMENT

log = logging.getLogger(__name__)

LOG_COLUMNS = [
    "game_id", "date", "home", "away", "p_home", "p_elo", "elo_spread", "lineup_gap",
    "home_b2b", "away_b2b", "injury_report", "predicted_at",
]  # fmt: skip
FEATURE_SET = ("elo", "lineup")


def team_lineup_now(rated: pd.DataFrame, team: str, season: str, p_sit: dict, window: int = 10,
                    replacement: float = REPLACEMENT) -> tuple[float, float]:  # fmt: skip
    """(full, loss) for a team's next game, computed exactly as add_lineup_strength would."""
    t = rated[(rated["season"] == season) & (rated["team"] == team)]
    if t.empty:  # first game of the season: no rotation known yet
        return 0.0, 0.0
    order = t.drop_duplicates("game_id").sort_values(["date", "game_id"])["game_id"]
    mins = t.pivot_table(index="game_id", columns="player_id", values="minutes", aggfunc="sum")
    mins = mins.reindex(order).fillna(0.0)
    rating = t.pivot_table(index="game_id", columns="player_id", values="rating_after", aggfunc="last")
    # Players with no rating yet (e.g. only garbage-time minutes) count as replacement level.
    latest = rating.reindex(order).ffill().iloc[-1].reindex(mins.columns).fillna(replacement)
    expected = mins.tail(window).mean()
    value = expected / 48 * (latest - replacement)
    loss = sum(v * p_sit.get(pid, 0.0) for pid, v in value.items())
    return float(value.sum()), float(loss)


def _latest_snapshot(injuries: pd.DataFrame, game_id: str, as_of: pd.Timestamp, hours_before: float = 1.0):
    """The newest injury report for a game that was public at `as_of` (and >= 1h before tip-off)."""
    rows = injuries[injuries["game_id"] == game_id]
    if rows.empty:
        return None, {}
    cutoff = rows["tipoff"] - pd.Timedelta(hours=hours_before)
    rows = rows[(rows["report_time"] <= cutoff) & (rows["report_time"] <= as_of)]
    if rows.empty:
        return None, {}
    snap = pregame_injuries(rows.assign(tipoff=rows["report_time"] + pd.Timedelta(hours=hours_before)))
    return rows["report_time"].max(), dict(zip(snap["player_id"], snap["p_sit"], strict=True))


def predict_upcoming(
    games: pd.DataFrame,
    player_games: pd.DataFrame,
    injuries: pd.DataFrame,
    possessions: pd.DataFrame,
    upcoming: pd.DataFrame,
    as_of: pd.Timestamp,
) -> pd.DataFrame:
    """Predictions for `upcoming` (game_id, date, season, home, away) as they could be made at `as_of`.

    `games`, `player_games`, `injuries` and `possessions` must only contain information from before `as_of`
    (completed games, published reports). `as_of` is US Eastern time, like the injury reports.
    """
    if upcoming.empty:
        return pd.DataFrame(columns=LOG_COLUMNS)
    results, elo = run_elo(games, EloModel(home_adv=40.0))
    rated = player_ratings(games, player_games, possessions)
    history = add_lineup_strength(results, rated, pregame_injuries(injuries), replacement=REPLACEMENT)
    usable = pd.concat([FEATURES[f](history) for f in FEATURE_SET], axis=1).notna().all(axis=1)
    weights = _fit_logistic(_design(history[usable], FEATURE_SET), history.loc[usable, "home_win"].to_numpy())

    season = upcoming["season"].iloc[0]
    if season != sorted(games["season"].unique())[-1]:
        elo.new_season()
    played = games[games["season"] == season]
    last_played = (
        pd.concat(
            [
                played[["home", "date"]].rename(columns={"home": "team"}),
                played[["away", "date"]].rename(columns={"away": "team"}),
            ]
        )
        .groupby("team")["date"]
        .max()
    )

    rows = []
    for g in upcoming.itertuples(index=False):
        day = pd.Timestamp(g.date).normalize()
        b2b = {side: int((day - last_played.get(team, pd.Timestamp.min)).days == 1)
               for side, team in (("home_b2b", g.home), ("away_b2b", g.away))}  # fmt: skip
        report_time, p_sit = _latest_snapshot(injuries, g.game_id, as_of)
        home_full, home_loss = team_lineup_now(rated, g.home, season, p_sit)
        away_full, away_loss = team_lineup_now(rated, g.away, season, p_sit)
        frame = pd.DataFrame(
            {
                "spread": [elo.spread(g.home, g.away, **b2b)],
                "home_lineup": [home_full - home_loss],
                "away_lineup": [away_full - away_loss],
            }
        )
        p_home = float(1 / (1 + np.exp(-_design(frame, FEATURE_SET) @ weights))[0])
        rows.append(
            {
                "game_id": g.game_id,
                "date": day.strftime("%Y-%m-%d"),
                "home": g.home,
                "away": g.away,
                "p_home": round(p_home, 4),
                "p_elo": round(elo.win_prob(g.home, g.away, **b2b), 4),
                "elo_spread": round(frame["spread"].iloc[0], 1),
                "lineup_gap": round(frame["home_lineup"].iloc[0] - frame["away_lineup"].iloc[0], 2),
                **b2b,
                "injury_report": "" if report_time is None else str(report_time),
            }
        )
    return pd.DataFrame(rows)


def log_predictions(predictions: pd.DataFrame, path: str | Path) -> pd.DataFrame:
    """Append predictions for games not already in the log. Returns the rows actually added."""
    path = Path(path)
    logged = pd.read_csv(path, dtype={"game_id": str}) if path.exists() else pd.DataFrame(columns=LOG_COLUMNS)
    new = predictions[~predictions["game_id"].astype(str).isin(logged["game_id"].astype(str))].copy()
    blank = new["p_home"].isna()
    if blank.any():  # never lock in a game without a prediction; a later run can still make one
        log.warning(
            "Not logging %d games with no model probability: %s", blank.sum(), list(new.loc[blank, "game_id"])
        )
        new = new[~blank]
    if new.empty:
        return new
    new["predicted_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.parent.mkdir(parents=True, exist_ok=True)
    new[LOG_COLUMNS].to_csv(path, mode="a", header=not path.exists(), index=False)
    return new


def grade(log: pd.DataFrame, games: pd.DataFrame) -> pd.DataFrame:
    """Logged predictions joined with final scores (games not yet played are left out)."""
    results = games[["game_id", "home_pts", "away_pts"]].assign(game_id=lambda g: g["game_id"].astype(str))
    graded = log.assign(game_id=log["game_id"].astype(str)).merge(results, on="game_id", how="inner")
    return graded.assign(home_win=(graded["home_pts"] > graded["away_pts"]).astype(int))
