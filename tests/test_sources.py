"""sportsdataverse loaders, tested on small local parquet files (no network)."""

import pandas as pd
import pytest

from nba_analyzer import sources


@pytest.fixture
def cache(tmp_path):
    team = pd.DataFrame(
        {
            "game_id": ["0022400001", "0022400001", "0042400001", "0042400001"],
            "game_date": ["2024-10-22"] * 2 + ["2025-04-20"] * 2,
            "team_abbreviation": ["BOS", "NYK", "BOS", "NYK"],
            "matchup": ["BOS vs. NYK", "NYK @ BOS", "BOS vs. NYK", "NYK @ BOS"],  # 004 = playoffs
            "pts": [132, 109, 100, 99],
        }
    )
    team.to_parquet(tmp_path / "team_game_logs_2025.parquet")
    player = pd.DataFrame(
        {
            "game_id": ["0022400001", "0022400001"],
            "game_date": ["2024-10-22"] * 2,
            "team_abbreviation": ["BOS", "NYK"],
            "player_id": [1627759, 1628973],
            "player_name": ["Jaylen Brown", "Jalen Brunson"],
            "min": [36, 38],
            "plus_minus": [20, -20],
            "pts": [23, 18],
        }
    )
    player.to_parquet(tmp_path / "player_game_logs_2025.parquet")
    injuries = pd.DataFrame(
        {
            "report_datetime": pd.to_datetime(["2024-10-21 17:30", "2024-10-22 17:30", "2024-10-22 17:30"]),
            "game_date": ["2024-10-22"] * 3,
            "game_time": ["07:30 (ET)"] * 3,
            "game_id": ["0022400001"] * 3,
            "team_id": [1610612738] * 3,
            "person_id": [204001.0, 204001.0, None],  # last row: "NOT YET SUBMITTED"
            "report_player_name": ["Porzingis, Kristaps", "Porzingis, Kristaps", None],
            "current_status": ["Out", "Out", None],
            "reason": ["Injury/Illness - Left Leg", "Injury/Illness - Left Leg", None],
        }
    )
    injuries.to_parquet(tmp_path / "injury_report_2025.parquet")
    return tmp_path


def test_load_games_keeps_regular_season_only(cache):
    g = sources.load_games(["2024-25"], cache)
    assert g[["game_id", "home", "away", "home_pts", "away_pts"]].values.tolist() == [
        ["0022400001", "BOS", "NYK", 132, 109]
    ]


def test_load_player_games(cache):
    p = sources.load_player_games(["2024-25"], cache)
    assert p["player"].tolist() == ["Jaylen Brown", "Jalen Brunson"]
    assert p["minutes"].tolist() == [36.0, 38.0]


def test_load_injuries_parses_tipoff_and_teams(cache):
    inj = sources.load_injuries(["2024-25"], cache)
    assert len(inj) == 2
    assert inj["team"].unique().tolist() == ["BOS"]
    assert inj["tipoff"].iloc[0] == pd.Timestamp("2024-10-22 19:30")
    assert inj["status"].tolist() == ["Out", "Out"]


def test_missing_seasons_are_skipped(cache, monkeypatch):
    monkeypatch.setattr(sources, "download", lambda dataset, season, cache_dir: None)
    assert sources.load_injuries(["2015-16"], cache).empty


def test_tipoff_handles_noon_games():
    t = sources._tipoff(pd.Series(["2025-01-01", "2025-01-01"]), pd.Series(["12:00 (ET)", "03:30 (ET)"]))
    assert t.dt.hour.tolist() == [12, 15]


def test_corrupt_cache_files_are_downloaded_again(tmp_path, monkeypatch):
    bad = tmp_path / "team_game_logs_2025.parquet"
    bad.write_text("Not Found")
    fetched = []

    def fake_retrieve(url, dest):
        fetched.append(url)
        pd.DataFrame({"x": [1]}).to_parquet(dest)

    monkeypatch.setattr(sources.urllib.request, "urlretrieve", fake_retrieve)
    path = sources.download("team_game_logs", "2024-25", tmp_path)
    assert fetched and path == bad
    assert sources._is_parquet(path)
