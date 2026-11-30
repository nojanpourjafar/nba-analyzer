"""RAPM: recovers real impact, leans on the prior without data, and never uses later possessions."""

import numpy as np
import pandas as pd

from nba_analyzer import sources
from nba_analyzer.rapm import rapm_snapshots, rate_from_snapshots
from nba_analyzer.sources import DEFENSE, OFFENSE


def _possessions(days=30, per_day=300, star=1, star_edge=0.3, seed=0):
    """Ten-player pool; whenever player `star` is on offense a possession scores star_edge more."""
    rng = np.random.default_rng(seed)
    rows, dates = [], []
    for day in range(days):
        gid = f"0022300{day:03d}"
        dates.append((gid, pd.Timestamp("2024-01-01") + pd.Timedelta(days=day)))
        for _ in range(per_day):
            ten = rng.permutation(20)[:10] + 1
            points = rng.choice([0, 2, 3], p=[0.5, 0.35, 0.15]) + (star_edge if star in ten[:5] else 0)
            rows.append((gid, points, *ten))
    poss = pd.DataFrame(rows, columns=["game_id", "points", *OFFENSE, *DEFENSE])
    return poss, pd.DataFrame(dates, columns=["game_id", "date"])


def test_rapm_finds_the_player_who_moves_the_score():
    poss, dates = _possessions()
    snaps = rapm_snapshots(poss, dates, shrinkage=200.0, every=10)
    latest = snaps[max(snaps)]
    assert latest.idxmax() == 1
    # +30 per 100 on offense and nothing on defense: one net rating averages the two ends (~+15).
    assert 10 < latest[1] < 20


def test_players_without_data_fall_back_to_their_prior():
    poss, dates = _possessions(days=3, per_day=50)
    prior = pd.DataFrame({"date": [pd.Timestamp("2023-12-01")], "player_id": [5], "value": [8.0]})
    with_prior = rapm_snapshots(poss, dates, prior=prior, shrinkage=1e6, every=3)
    assert abs(with_prior[max(with_prior)][5] - 8.0) < 0.5  # huge shrinkage: the prior wins


def test_snapshots_never_use_later_possessions():
    poss, dates = _possessions(days=12, per_day=100)
    full = rapm_snapshots(poss, dates, every=3)
    early_ids = dates["game_id"][:6]
    early = rapm_snapshots(poss[poss["game_id"].isin(early_ids)], dates, every=3)
    for day in early:
        pd.testing.assert_series_equal(full[day].reindex(early[day].index), early[day])


def test_rate_from_snapshots_uses_the_latest_snapshot_so_far():
    snaps = {pd.Timestamp("2024-01-03"): pd.Series({1: 2.0}), pd.Timestamp("2024-01-06"): pd.Series({1: 5.0})}
    pg = pd.DataFrame({"game_id": ["a", "b", "c"], "player_id": 1,
                       "date": pd.to_datetime(["2024-01-02", "2024-01-04", "2024-01-06"])})  # fmt: skip
    rated = rate_from_snapshots(pg, snaps)
    assert rated["rating_after"].tolist()[1:] == [2.0, 5.0]
    assert np.isnan(rated["rating_after"].iloc[0])  # before any snapshot


def test_load_possessions_drops_garbage_time_and_other_game_types(tmp_path):
    raw = pd.DataFrame(
        {
            "game_id": ["0022400001", "0022400001", "0042400001"],
            "points": [2, 3, 1],
            "is_garbage_time": [False, True, False],
            **{c: [i, i, i] for i, c in enumerate(OFFENSE + DEFENSE, start=1)},
        }
    )
    raw.to_parquet(tmp_path / "nba_possessions_2025.parquet")
    poss = sources.load_possessions(["2024-25"], tmp_path)
    assert poss["points"].tolist() == [2]
