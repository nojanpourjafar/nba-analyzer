"""Player ratings, pre-game injury snapshots, lineup strength and the walk-forward model."""

import numpy as np
import pandas as pd
import pytest

from nba_analyzer.features import add_lineup_strength, pregame_injuries
from nba_analyzer.model import predict_walk_forward
from nba_analyzer.players import BOX_STATS, fit_box_weights, rate_players


def _box(rows):
    """rows: (game_id, season, date, team, player_id, minutes, pts, plus_minus)."""
    cols = ["game_id", "season", "date", "team", "player_id", "minutes", "pts", "plus_minus"]
    df = pd.DataFrame(rows, columns=cols)
    for col in BOX_STATS:
        if col not in df:
            df[col] = 0
    df["fga"] = (df["pts"] / 1.1).round().astype(int)
    return df.assign(date=lambda d: pd.to_datetime(d["date"]))


def test_box_weights_reward_what_drives_plus_minus():
    rng = np.random.default_rng(0)
    n = 4000
    pts = rng.integers(0, 35, n)
    ast = rng.integers(0, 12, n)
    df = pd.DataFrame({"season": "2015-16", "minutes": 30.0, "pts": pts, "ast": ast})
    for col in BOX_STATS:
        if col not in df:
            df[col] = 0
    df["plus_minus"] = 0.8 * ast + rng.normal(0, 3, n)  # assists matter, points don't
    w = fit_box_weights(df, ["2015-16"])
    assert w["ast"] == pytest.approx(0.8, abs=0.1)
    assert abs(w["pts"]) < 0.1
    with pytest.raises(ValueError):
        fit_box_weights(df, ["1999-00"])


def test_ratings_use_only_earlier_games_and_shrink_newcomers():
    rows = [(str(g), "2023-24", f"2024-01-{g:02d}", "BOS", 1, 36.0, 30, 10) for g in range(1, 21)]
    weights = pd.Series(0.0, index=["const", *BOX_STATS]).add(pd.Series({"const": 10.0}), fill_value=0)
    rated = rate_players(_box(rows), weights, replacement=-2.0, prior_minutes=300.0)
    assert rated["rating"].iloc[0] == -2.0  # no games yet: replacement level
    assert rated["rating"].is_monotonic_increasing  # climbs toward +10 as evidence builds
    assert rated["rating"].iloc[-1] < 10.0  # still shrunk a little
    assert rated["rating_after"].iloc[0] == rated["rating"].iloc[1]


def test_pregame_injuries_ignore_reports_too_close_to_tipoff():
    tip = pd.Timestamp("2024-01-05 19:30")
    inj = pd.DataFrame(
        {
            "game_id": ["1"] * 3,
            "team": ["BOS"] * 3,
            "player_id": [7, 7, 8],
            "status": ["Questionable", "Out", "Out"],
            "report_time": [tip - pd.Timedelta(hours=h) for h in (5, 0.5, 0.5)],
            "tipoff": [tip] * 3,
        }
    )
    snap = pregame_injuries(inj, hours_before=1)
    assert snap[["player_id", "status", "p_sit"]].values.tolist() == [[7, "Questionable", 0.5]]


def test_lineup_strength_drops_when_a_star_is_listed_out():
    days = [f"2024-01-{d:02d}" for d in (1, 3, 5, 7)]
    rows = []
    for g, day in enumerate(days, start=1):
        rows += [
            (str(g), "2023-24", day, "BOS", 1, 36.0, 30, 10),  # star
            (str(g), "2023-24", day, "BOS", 2, 36.0, 6, 0),  # role player
            (str(g), "2023-24", day, "NYK", 3, 36.0, 10, 0),
        ]
    pg = _box(rows)
    weights = pd.Series(0.0, index=["const", *BOX_STATS]).add(pd.Series({"pts": 0.5}), fill_value=0)
    rated = rate_players(pg, weights)
    games = pd.DataFrame({"game_id": ["1", "2", "3", "4"], "home": "BOS", "away": "NYK"})
    pregame = pd.DataFrame({"game_id": ["3", "4"], "player_id": [1, 2], "p_sit": [1.0, 1.0]})
    out = add_lineup_strength(games, rated, pregame).set_index("game_id")
    assert np.isnan(out.loc["2", "home_lineup"])  # no injury report for game 2
    star_out, role_player_out = out.loc["3", "home_lineup"], out.loc["4", "home_lineup"]
    assert star_out < role_player_out  # losing the 30-point scorer hurts more
    assert out.loc["3", "home_loss"] > 0 and out.loc["3", "away_loss"] == 0


def test_walk_forward_never_peeks_at_later_seasons():
    rng = np.random.default_rng(1)
    seasons = ["2018-19", "2019-20", "2020-21"]
    n = 600
    df = pd.DataFrame(
        {
            "season": np.repeat(seasons, n),
            "spread": rng.normal(2, 6, 3 * n),
            "home_lineup": rng.normal(0, 3, 3 * n),
            "away_lineup": rng.normal(0, 3, 3 * n),
        }
    )
    df["home_win"] = (rng.uniform(size=3 * n) < 1 / (1 + np.exp(-(df.spread / 6)))).astype(int)
    first, weights = predict_walk_forward(df)
    assert set(weights) == {"2019-20", "2020-21"}
    assert first.loc[first.season == "2018-19", "p_model"].isna().all()
    changed = df.copy()
    changed.loc[changed.season == "2020-21", "home_win"] = 1  # rewrite the future
    second, _ = predict_walk_forward(changed)
    early = first.season == "2019-20"
    assert np.allclose(first.loc[early, "p_model"], second.loc[early, "p_model"])


def test_season_carry_fades_last_season_at_a_new_season():
    rows = [(str(g), "2023-24", f"2024-01-{g:02d}", "BOS", 1, 36.0, 40, 10) for g in range(1, 11)]
    rows.append(("99", "2024-25", "2024-10-25", "BOS", 1, 36.0, 0, 0))
    weights = pd.Series(0.0, index=["const", *BOX_STATS])
    weights["pts"] = 0.5
    keep = rate_players(_box(rows), weights, season_carry=1.0)
    fade = rate_players(_box(rows), weights, season_carry=0.3)
    # Going into the new season's first game, the faded rating leans less on last season.
    assert fade["rating"].iloc[-1] < keep["rating"].iloc[-1]
    assert (fade["rating"].iloc[:-1] == keep["rating"].iloc[:-1]).all()  # same within a season
