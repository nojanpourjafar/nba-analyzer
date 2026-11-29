import numpy as np
import pandas as pd
import pytest

from nba_analyzer.features import add_rest_days, add_travel, miles_between
from nba_analyzer.simulate import simulate_seasons


def _games(rows):
    return pd.DataFrame(rows, columns=["game_id", "season", "date", "home", "away"]).assign(
        date=lambda d: pd.to_datetime(d["date"])
    )


def test_rest_days_and_back_to_backs():
    g = add_rest_days(
        _games(
            [
                ("1", "2023-24", "2024-01-01", "BOS", "NYK"),
                ("2", "2023-24", "2024-01-02", "NYK", "MIA"),  # NYK on a back-to-back
                ("3", "2023-24", "2024-01-04", "MIA", "BOS"),  # MIA 2 days, BOS 3 days
                ("4", "2023-24", "2024-01-20", "BOS", "NYK"),  # long breaks are capped
            ]
        )
    )
    assert g[["home_rest", "away_rest"]].values.tolist() == [[4, 4], [1, 4], [2, 3], [4, 4]]
    assert g["home_b2b"].tolist() == [0, 1, 0, 0]
    assert g["away_b2b"].sum() == 0


def test_rest_resets_each_season():
    g = add_rest_days(
        _games(
            [
                ("1", "2022-23", "2023-04-09", "BOS", "NYK"),
                ("2", "2023-24", "2023-04-10", "BOS", "NYK"),  # new season, not a back-to-back
            ]
        )
    )
    assert g["home_rest"].tolist() == [4, 4]


def test_rest_ignores_time_of_day_and_keeps_rows():
    games = _games(
        [
            ("1", "2023-24", "2024-01-01 22:00", "BOS", "NYK"),
            ("2", "2023-24", "2024-01-02 12:00", "BOS", "MIA"),  # next calendar day: back-to-back
        ]
    )
    g = add_rest_days(games)
    assert len(g) == 2
    assert g.loc[1, "home_b2b"] == 1


def test_simulated_schedule_looks_like_the_nba():
    g = add_rest_days(simulate_seasons(seasons=1, seed=1))
    assert len(g) == 30 * 82 // 2
    assert (g[["home_rest", "away_rest"]] >= 1).all().all()  # never two games in one day
    b2b_share = (g["home_b2b"].mean() + g["away_b2b"].mean()) / 2
    assert 0.12 < b2b_share < 0.22
    assert 150 < g["date"].dt.normalize().nunique() < 200  # roughly a real season's length


def test_miles_between_known_cities():
    from nba_analyzer.teams import ARENAS

    assert miles_between(*ARENAS["LAL"], *ARENAS["BOS"]) == pytest.approx(2600, rel=0.02)
    assert miles_between(*ARENAS["NYK"], *ARENAS["BKN"]) < 10
    assert miles_between(*ARENAS["LAL"], *ARENAS["LAC"]) == 0


def test_travel_follows_each_teams_trip():
    g = add_travel(
        _games(
            [
                ("1", "2023-24", "2024-01-01", "BOS", "LAL"),  # LAL flies LA -> Boston
                ("2", "2023-24", "2024-01-03", "NYK", "LAL"),  # LAL Boston -> New York
                ("3", "2023-24", "2024-01-05", "LAC", "LAL"),  # LAL back to LA; LAC at home
                ("4", "2023-24", "2024-01-07", "BOS", "NYK"),  # NYK New York -> Boston
            ]
        )
    )
    assert g.loc[0, "home_travel"] == 0
    assert g.loc[0, "away_travel"] == pytest.approx(2600, rel=0.02)
    assert g.loc[1, "away_travel"] == pytest.approx(190, rel=0.05)
    assert g.loc[2, "away_travel"] == pytest.approx(2450, rel=0.03)
    assert g.loc[2, "home_travel"] == 0
    assert g.loc[3, "away_travel"] == pytest.approx(190, rel=0.05)


def test_travel_rejects_unknown_teams():
    with pytest.raises(ValueError, match="SEA"):
        add_travel(_games([("1", "2023-24", "2024-01-01", "SEA", "BOS")]))


def _pg(rows):
    return pd.DataFrame(rows, columns=["game_id", "season", "date", "team", "player_id", "minutes"]).assign(
        date=lambda d: pd.to_datetime(d["date"])
    )


def test_missing_minutes_count_who_sat_out():
    from nba_analyzer.features import add_availability

    season = "2023-24"
    days = ["2024-01-01", "2024-01-03", "2024-01-05", "2024-01-07"]
    rows = []
    for g, day in enumerate(days, start=1):
        rows.append((str(g), season, day, "BOS", 2, 12.0))  # bench player, every game
        if g != 2 and g != 4:
            rows.append((str(g), season, day, "BOS", 1, 36.0))  # star sits games 2 and 4
        rows.append((str(g), season, day, "NYK", 3, 30.0))
    schedule = [(str(g), season, d, "BOS", "NYK") for g, d in enumerate(days, start=1)]
    games = _games([*schedule, ("9", season, "2024-01-09", "BOS", "NYK")])
    out = add_availability(games, _pg(rows))
    # game 1: no history. game 2: star expected 36, sits. game 3: he plays.
    # game 4: expected (36 + 0 + 36) / 3 = 24, sits. game 9: no player data at all.
    assert out["home_missing"].tolist()[:4] == [0.0, 36.0, 0.0, 24.0]
    assert out["away_missing"].tolist()[:4] == [0.0, 0.0, 0.0, 0.0]
    assert np.isnan(out.loc[4, "home_missing"])


def test_missing_minutes_reset_each_season():
    from nba_analyzer.features import add_availability

    rows = [
        ("1", "2022-23", "2023-04-01", "BOS", 1, 36.0),
        ("2", "2023-24", "2023-10-25", "BOS", 2, 30.0),  # star gone over the summer
    ]
    games = _games(
        [
            ("1", "2022-23", "2023-04-01", "BOS", "NYK"),
            ("2", "2023-24", "2023-10-25", "BOS", "NYK"),
        ]
    )
    out = add_availability(games, _pg(rows))
    assert out["home_missing"].tolist() == [0.0, 0.0]  # not counted as missing in the new season
