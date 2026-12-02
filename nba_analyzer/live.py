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
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from nba_analyzer.elo import ELO_PER_POINT, EloModel, run_elo
from nba_analyzer.evaluate import _fit_logistic
from nba_analyzer.features import SIT_PROBABILITY, add_lineup_strength, pregame_injuries
from nba_analyzer.model import FEATURES, _design, player_ratings
from nba_analyzer.rapm import REPLACEMENT

log = logging.getLogger(__name__)

LOG_COLUMNS = [
    "game_id", "date", "home", "away", "p_home", "p_elo", "elo_spread", "lineup_gap",
    "home_b2b", "away_b2b", "injury_report", "predicted_at",
]  # fmt: skip
FEATURE_SET = ("elo", "lineup")
LOCK_HOURS = 3.0  # live games are predicted once they are this close to tip-off
# Sportsbooks price games so that spread = SPREAD_SCALE x the normal quantile of the win chance:
# fitted on 11,957 games of past closing lines, it reproduces their spreads within 1.1 points.
SPREAD_SCALE = 11.2


def model_spread(p_home: float) -> float:
    """The home team's expected margin implied by a win probability, on the sportsbooks' scale."""
    from statistics import NormalDist

    return SPREAD_SCALE * NormalDist().inv_cdf(min(max(float(p_home), 1e-6), 1 - 1e-6))


def spread_text(home: str, away: str, margin: float) -> str:
    """'BOS -7.5': the favourite and its line, rounded to the half point as sportsbooks quote it."""
    line = round(abs(margin) * 2) / 2
    if line == 0:
        return "pick'em"
    return f"{home if margin > 0 else away} \u2212{line:g}"


REASON_COLUMNS = ["game_id", "p_results", "p_rosters", "p_home", "home_out", "away_out"]


def explain(weights: np.ndarray, spread: float, home_full: float, home_loss: float, away_full: float,
            away_loss: float) -> tuple[float, float, float]:  # fmt: skip
    """The home team's chance after each of the model's steps, with its fitted weights.

    1. results: Elo's expected margin (team results, home court, back-to-backs) alone;
    2. rosters: plus both teams' full-strength lineups;
    3. final: plus tonight's injury report. The last equals the model's prediction.
    """
    w = dict(zip(["const", *FEATURE_SET], weights, strict=True))
    base = w["const"] + w["elo"] * spread / 10
    rosters = base + w["lineup"] * (home_full - away_full)
    final = rosters - w["lineup"] * (home_loss - away_loss)
    return tuple(float(1 / (1 + np.exp(-x))) for x in (base, rosters, final))


def who_is_out(values: pd.Series, p_sit: dict, names: pd.Series, min_value: float = 0.3) -> str:
    """'Kyrie Irving -2.9; Luka Doncic (questionable) -0.8': listed players and the lineup value
    each is expected to cost (value x chance he sits), biggest first; small ones are left out."""
    lost = []
    for pid, value in values.items():
        sit = p_sit.get(pid, 0.0)
        if sit > 0 and value * sit >= min_value:
            tag = "" if sit >= 0.95 else " (doubtful)" if sit >= 0.75 else " (questionable)"
            lost.append((value * sit, f"{names.get(pid, pid)}{tag} \u2212{value * sit:.1f}"))
    return "; ".join(text for _, text in sorted(lost, reverse=True))


def player_values(rated: pd.DataFrame, team: str, season: str, window: int = 10,
                  replacement: float = REPLACEMENT) -> pd.Series:  # fmt: skip
    """Each rotation player's expected contribution to the team's next game, in points.

    Expected minutes (average over the team's last `window` games, 0 when he sat) / 48 x his
    latest rating above replacement, exactly as add_lineup_strength computes it.
    """
    t = rated[(rated["season"] == season) & (rated["team"] == team)]
    if t.empty:  # first game of the season: no rotation known yet
        return pd.Series(dtype=float)
    order = t.drop_duplicates("game_id").sort_values(["date", "game_id"])["game_id"]
    mins = t.pivot_table(index="game_id", columns="player_id", values="minutes", aggfunc="sum")
    mins = mins.reindex(order).fillna(0.0)
    rating = t.pivot_table(index="game_id", columns="player_id", values="rating_after", aggfunc="last")
    # Players with no rating yet (e.g. only garbage-time minutes) count as replacement level.
    latest = rating.reindex(order).ffill().iloc[-1].reindex(mins.columns).fillna(replacement)
    return mins.tail(window).mean() / 48 * (latest - replacement)


def team_lineup_now(rated: pd.DataFrame, team: str, season: str, p_sit: dict, window: int = 10,
                    replacement: float = REPLACEMENT) -> tuple[float, float]:  # fmt: skip
    """(full, loss) for a team's next game, computed exactly as add_lineup_strength would."""
    value = player_values(rated, team, season, window, replacement)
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


@dataclass
class LiveModel:
    """Everything a live prediction needs, fitted once per run on what was known before it."""

    elo: EloModel  # ratings after the last completed game, regressed if a new season has begun
    rated: pd.DataFrame  # player games with each player's rating after them
    weights: np.ndarray  # logistic weights for (const, *FEATURE_SET)
    season: str
    last_played: pd.Series  # team -> date of its last completed game this season
    history: pd.DataFrame | None = None  # this season: game_id, date, team, opponent, elo going in, won


def fit_live_model(
    games: pd.DataFrame,
    player_games: pd.DataFrame,
    injuries: pd.DataFrame,
    possessions: pd.DataFrame,
    season: str,
) -> LiveModel:
    """Fit the evaluated model on everything completed so far, as the backtest would."""
    results, elo = run_elo(games, EloModel(home_adv=40.0))
    rated = player_ratings(games, player_games, possessions)
    history = add_lineup_strength(results, rated, pregame_injuries(injuries), replacement=REPLACEMENT)
    usable = pd.concat([FEATURES[f](history) for f in FEATURE_SET], axis=1).notna().all(axis=1)
    weights = _fit_logistic(_design(history[usable], FEATURE_SET), history.loc[usable, "home_win"].to_numpy())
    if season != sorted(games["season"].unique())[-1]:
        elo.new_season()
    played = games[games["season"] == season]
    sides = pd.concat([played[["home", "date"]].rename(columns={"home": "team"}),
                       played[["away", "date"]].rename(columns={"away": "team"})])  # fmt: skip
    this = results[results["season"] == season]
    history = pd.concat(
        [
            pd.DataFrame({"game_id": this["game_id"], "date": this["date"], "team": this["home"],
                          "opponent": this["away"], "elo": this["home_elo"], "won": this["home_win"] == 1,
                          "home": True}),
            pd.DataFrame({"game_id": this["game_id"], "date": this["date"], "team": this["away"],
                          "opponent": this["home"], "elo": this["away_elo"], "won": this["home_win"] == 0,
                          "home": False}),
        ]
    ).sort_values(["date", "game_id"])  # fmt: skip
    return LiveModel(elo, rated, weights, season, sides.groupby("team")["date"].max(), history)


def predict_upcoming(
    games: pd.DataFrame,
    player_games: pd.DataFrame,
    injuries: pd.DataFrame,
    possessions: pd.DataFrame,
    upcoming: pd.DataFrame,
    as_of: pd.Timestamp,
    model: LiveModel | None = None,
) -> pd.DataFrame:
    """Predictions for `upcoming` (game_id, date, season, home, away) as they could be made at `as_of`.

    `games`, `player_games`, `injuries` and `possessions` must only contain information from before `as_of`
    (completed games, published reports). `as_of` is US Eastern time, like the injury reports. Pass a
    `model` from fit_live_model to reuse one fit; otherwise it is fitted here.
    """
    if upcoming.empty:
        return pd.DataFrame(columns=LOG_COLUMNS)
    model = model or fit_live_model(games, player_games, injuries, possessions, upcoming["season"].iloc[0])
    elo, rated, weights, season, last_played = (
        model.elo,
        model.rated,
        model.weights,
        model.season,
        model.last_played,
    )

    names = rated.drop_duplicates("player_id", keep="last").set_index("player_id")["player"]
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
        p_results, p_rosters, _ = explain(
            weights, frame["spread"].iloc[0], home_full, home_loss, away_full, away_loss
        )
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
                "p_results": round(p_results, 4),
                "p_rosters": round(p_rosters, 4),
                "home_out": who_is_out(player_values(rated, g.home, season), p_sit, names),
                "away_out": who_is_out(player_values(rated, g.away, season), p_sit, names),
            }
        )
    return pd.DataFrame(rows)


def log_reasons(predictions: pd.DataFrame, path: str | Path) -> pd.DataFrame:
    """Append each new prediction's explanation (REASON_COLUMNS), one row per game, never changed."""
    path = Path(path)
    if predictions.empty:
        return predictions
    logged = (
        pd.read_csv(path, dtype={"game_id": str}) if path.exists() else pd.DataFrame(columns=REASON_COLUMNS)
    )
    new = predictions[~predictions["game_id"].astype(str).isin(logged["game_id"].astype(str))]
    if new.empty:
        return new
    path.parent.mkdir(parents=True, exist_ok=True)
    new[REASON_COLUMNS].to_csv(path, mode="a", header=not path.exists(), index=False)
    return new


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


def latest_team_report(
    injuries: pd.DataFrame, team: str, as_of: pd.Timestamp, max_age_days: float = 3.0
) -> dict:
    """player_id -> chance he sits, from the newest report (at or before `as_of`) listing `team`."""
    rows = injuries[(injuries["team"] == team) & (injuries["report_time"] <= as_of)]
    rows = rows[rows["report_time"] >= as_of - pd.Timedelta(days=max_age_days)]
    if rows.empty:
        return {}
    snap = rows[rows["report_time"] == rows["report_time"].max()].drop_duplicates("player_id")
    return dict(zip(snap["player_id"], snap["status"].map(SIT_PROBABILITY).fillna(0.0), strict=True))


def power_rankings(model: LiveModel, injuries: pd.DataFrame, as_of: pd.Timestamp) -> pd.DataFrame:
    """Every team's chance to beat an average team on a neutral court, with its latest injuries.

    Uses the model's own two inputs with its fitted weights: the Elo gap (no home court) and the
    lineup gap, each measured against the league average. Returns team, chance, elo, lineup
    (expected lineup value with injuries), lost (value missing to injuries) and out (the most
    valuable players likely to sit, with what each costs), best team first.
    """
    names = model.rated.drop_duplicates("player_id", keep="last").set_index("player_id")["player"]
    rows = []
    for team in sorted(model.last_played.index):
        values = player_values(model.rated, team, model.season)
        p_sit = latest_team_report(injuries, team, as_of)
        sits = pd.Series([p_sit.get(pid, 0.0) for pid in values.index], index=values.index, dtype=float)
        missing = (values * sits).sort_values(ascending=False)
        out = [
            (names.get(pid, str(pid)), float(v))
            for pid, v in missing.items()
            if v >= 0.3 and p_sit.get(pid, 0) >= 0.5
        ]
        lost = float(missing.sum())
        rows.append({"team": team, "elo": model.elo.rating(team), "lineup": float(values.sum()) - lost,
                     "lost": lost, "out": out[:3]})  # fmt: skip
    table = pd.DataFrame(rows)
    elo_term = (table["elo"] - table["elo"].mean()) / ELO_PER_POINT / 10  # same scale as FEATURES["elo"]
    lineup_term = table["lineup"] - table["lineup"].mean()
    w = dict(zip(["const", *FEATURE_SET], model.weights, strict=True))
    table["chance"] = 1 / (1 + np.exp(-(w["elo"] * elo_term + w["lineup"] * lineup_term)))
    return table.sort_values("chance", ascending=False).reset_index(drop=True)


def matchup_data(
    model: LiveModel, injuries: pd.DataFrame, as_of: pd.Timestamp, min_value: float = 0.05
) -> dict:
    """Everything the live page's matchup tool needs to rerun the model in the browser.

    Per team: its Elo rating and its rotation (name, lineup value, chance he sits per the latest
    report). Plus the fitted weights and the home-court edge. A game's home chance is then
    sigmoid(const + w_elo * (elo_home + home_adv - elo_away) / ELO_PER_POINT / 10
    + w_lineup * (lineup_home - lineup_away)), the model without back-to-back fatigue.
    """
    names = model.rated.drop_duplicates("player_id", keep="last").set_index("player_id")["player"]
    teams = {}
    for team in sorted(model.last_played.index):
        values = player_values(model.rated, team, model.season).sort_values(ascending=False)
        p_sit = latest_team_report(injuries, team, as_of)
        teams[team] = {
            "elo": round(float(model.elo.rating(team)), 1),
            "players": [
                {
                    "name": str(names.get(pid, pid)),
                    "value": round(float(v), 2),
                    "sit": round(float(p_sit.get(pid, 0.0)), 2),
                }
                for pid, v in values.items()
                if v >= min_value
            ],
        }
    w = dict(zip(["const", *FEATURE_SET], model.weights, strict=True))
    return {
        "teams": teams,
        "weights": {k: round(float(v), 4) for k, v in w.items()},
        "home_adv": round(float(model.elo.home_adv), 1),
        "elo_per_point": ELO_PER_POINT,
    }
