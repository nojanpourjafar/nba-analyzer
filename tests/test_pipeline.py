"""Offline tests: reshaping logic plus an Elo sanity check on simulated seasons."""

import numpy as np
import pandas as pd
import pytest

from nba_analyzer.data import fetch_with_retry, season_label, to_games
from nba_analyzer.elo import EloModel, run_elo
from nba_analyzer.evaluate import summarize
from nba_analyzer.features import add_rest_days
from nba_analyzer.simulate import simulate_seasons


def test_to_games_pairs_home_and_away():
    raw = pd.DataFrame(
        {
            "GAME_ID": ["001", "001", "002", "002"],
            "GAME_DATE": ["2024-01-02", "2024-01-02", "2024-01-01", "2024-01-01"],
            "TEAM_ABBREVIATION": ["BOS", "NYK", "LAL", "GSW"],
            "MATCHUP": ["BOS vs. NYK", "NYK @ BOS", "LAL @ GSW", "GSW vs. LAL"],
            "PTS": [110, 102, 99, 120],
        }
    )
    g = to_games(raw, "2023-24")
    assert list(g["game_id"]) == ["002", "001"]  # sorted by date
    assert g.iloc[1][["home", "away", "home_pts", "away_pts"]].tolist() == ["BOS", "NYK", 110, 102]
    assert g.iloc[0][["home", "away"]].tolist() == ["GSW", "LAL"]


def test_season_label():
    assert season_label(2023) == "2023-24"
    assert season_label(1999) == "1999-00"


def test_elo_update_is_zero_sum_and_rewards_winner():
    m = EloModel()
    p = m.update("A", "B", 110, 100)
    assert 0.5 < p < 1  # home advantage makes the home team the favourite
    assert m.rating("A") > m.mean > m.rating("B")
    assert abs(m.rating("A") + m.rating("B") - 2 * m.mean) < 1e-9


def test_elo_beats_baseline_on_simulated_data():
    games = simulate_seasons()
    results, _ = run_elo(games)
    scored = results[results["season"] != results["season"].iloc[0]]
    s = summarize(scored)
    assert s["brier"] < s["baseline_brier"]
    assert s["accuracy"] > 0.6


def test_to_games_drops_unplayed_rows():
    raw = pd.DataFrame(
        {
            "GAME_ID": ["001", "001"],
            "GAME_DATE": ["2024-01-02", "2024-01-02"],
            "TEAM_ABBREVIATION": ["BOS", "NYK"],
            "MATCHUP": ["BOS vs. NYK", "NYK @ BOS"],
            "PTS": [None, None],
        }
    )
    assert to_games(raw, "2023-24").empty


def test_new_season_regresses_toward_mean():
    m = EloModel(carryover=0.5)
    m.ratings = {"A": 1605.0, "B": 1405.0}
    m.new_season()
    assert m.ratings == {"A": 1555.0, "B": 1455.0}


def test_run_elo_uses_only_pregame_information():
    games = simulate_seasons(seasons=1, teams=4, games_per_team=10)
    full, _ = run_elo(games)
    first_half, _ = run_elo(games.iloc[: len(games) // 2])
    # Appending later games must not change earlier predictions.
    assert full["p_home"].iloc[: len(first_half)].tolist() == first_half["p_home"].tolist()


def test_fetch_with_retry_recovers_from_transient_errors(monkeypatch):
    monkeypatch.setattr("nba_analyzer.data.time.sleep", lambda s: None)
    calls = []

    def flaky(season):
        calls.append(season)
        if len(calls) < 3:
            raise TimeoutError("throttled")
        return pd.DataFrame({"ok": [1]})

    assert fetch_with_retry("2023-24", fetch=flaky)["ok"].tolist() == [1]
    assert len(calls) == 3


def test_fetch_with_retry_gives_up(monkeypatch):
    monkeypatch.setattr("nba_analyzer.data.time.sleep", lambda s: None)

    def broken(season):
        raise TimeoutError("down")

    with pytest.raises(RuntimeError, match="after 3 attempts"):
        fetch_with_retry("2023-24", retries=2, fetch=broken)


def test_home_k_zero_keeps_home_advantage_fixed():
    m = EloModel(home_k=0)
    m.update("A", "B", 90, 110)
    assert m.home_adv == 60.0


def test_learned_home_advantage_tracks_a_vanishing_home_edge():
    # Two normal seasons, then two "bubble" seasons with no home edge at all.
    games = simulate_seasons(seasons=4, home_edge=[3, 3, 0, 0], seed=2)
    fixed, _ = run_elo(games, EloModel(home_adv=80, home_k=0))
    learned, model = run_elo(games, EloModel(home_adv=80, home_k=0.5))
    assert model.home_adv < 40  # it noticed home teams stopped over-performing
    bubble = fixed["season"].isin(["2017-18", "2018-19"])
    assert summarize(learned[bubble])["log_loss"] < summarize(fixed[bubble])["log_loss"]


def test_simulate_needs_one_home_edge_per_season():
    with pytest.raises(ValueError):
        simulate_seasons(seasons=3, home_edge=[3, 0])


def test_simulated_back_to_back_penalty_shows_up_in_results():
    games = add_rest_days(simulate_seasons(seasons=4, b2b_penalty=4, seed=5))
    home_wins = games["home_pts"] > games["away_pts"]
    tired_home = (games["home_b2b"] == 1) & (games["away_b2b"] == 0)
    rested_home = (games["home_b2b"] == 0) & (games["away_b2b"] == 1)
    assert home_wins[tired_home].mean() < home_wins[rested_home].mean() - 0.1


def test_b2b_penalty_lowers_a_tired_teams_chances():
    m = EloModel(b2b_penalty=50)
    assert m.win_prob("A", "B", home_b2b=1) < m.win_prob("A", "B") < m.win_prob("A", "B", away_b2b=1)
    assert m.win_prob("A", "B", home_b2b=1, away_b2b=1) == m.win_prob("A", "B")


def test_elo_with_b2b_penalty_beats_ignoring_fatigue():
    games = simulate_seasons(seasons=4, b2b_penalty=3, seed=6)  # ~85 Elo points
    tired = add_rest_days(games)
    tired = tired["home_b2b"] != tired["away_b2b"]
    plain, _ = run_elo(games, EloModel(home_adv=80, b2b_penalty=0))
    aware, _ = run_elo(games, EloModel(home_adv=80, b2b_penalty=80))
    later = plain["season"] != "2015-16"
    assert summarize(aware[later & tired])["log_loss"] < summarize(plain[later & tired])["log_loss"]


def test_travel_penalty_lowers_the_chances_of_the_team_that_flew_further():
    m = EloModel(travel_penalty=20)
    assert m.win_prob("A", "B", home_travel=0, away_travel=2500) > m.win_prob("A", "B")
    assert m.win_prob("A", "B", home_travel=2500, away_travel=0) < m.win_prob("A", "B")
    assert EloModel().win_prob("A", "B", home_travel=2500) == EloModel().win_prob("A", "B")


def test_elo_with_travel_penalty_beats_ignoring_travel():
    games = simulate_seasons(seasons=4, travel_penalty=3, seed=8)  # 3 points per 1,000 miles
    plain, _ = run_elo(games, EloModel(home_adv=80))
    aware, _ = run_elo(games, EloModel(home_adv=80, travel_penalty=80))
    later = plain["season"] != "2015-16"
    assert summarize(aware[later])["log_loss"] < summarize(plain[later])["log_loss"]


def test_spread_matches_rating_gap():
    m = EloModel(home_adv=56)
    m.ratings = {"A": 1561.0, "B": 1505.0}
    assert m.spread("A", "B") == pytest.approx(4.0)  # (56 + 56) / 28
    assert m.spread("B", "A") == pytest.approx(0.0)


def test_predicted_spread_beats_average_margin_on_simulated_data():
    from nba_analyzer.evaluate import margin_errors

    games = simulate_seasons(seasons=3, seed=11)
    results, _ = run_elo(games)
    later = results[results["season"] != "2015-16"]
    m = margin_errors(later)
    assert m["margin_mae"] < m["baseline_margin_mae"]
    assert 8 < m["margin_mae"] < 12  # the simulator's noise is 12 points
    # Spread uses only pre-game information: adding later games can't change it.
    first, _ = run_elo(games.iloc[:500])
    assert results["spread"].iloc[:500].tolist() == first["spread"].tolist()


def _player_raw():
    return pd.DataFrame(
        {
            "GAME_ID": ["0021500001", "0021500001", "0021500001"],
            "GAME_DATE": ["2015-10-27"] * 3,
            "TEAM_ABBREVIATION": ["BOS", "BOS", "NYK"],
            "PLAYER_ID": [1, 2, 3],
            "PLAYER_NAME": ["A", "B", "C"],
            "MIN": ["34:30", "0:00", 28],  # text, did-not-play, numeric
            "PLUS_MINUS": [5, None, -3],
            "PTS": [20, 0, 11],
        }
    )


def test_to_player_games_parses_minutes_and_drops_non_players():
    from nba_analyzer.data import to_player_games

    p = to_player_games(_player_raw(), "2015-16")
    assert p["player"].tolist() == ["A", "C"]  # B never got on the floor
    assert p["minutes"].tolist() == [34.5, 28.0]
    assert p["game_id"].tolist() == ["0021500001"] * 2  # leading zeros kept


def test_fetch_player_seasons_uses_retries(monkeypatch):
    from nba_analyzer.data import fetch_player_seasons

    monkeypatch.setattr("nba_analyzer.data.time.sleep", lambda s: None)
    calls = []

    def flaky(season):
        calls.append(season)
        if len(calls) == 1:
            raise TimeoutError("throttled")
        return _player_raw()

    p = fetch_player_seasons(["2015-16", "2016-17"], fetch=flaky)
    assert calls == ["2015-16", "2015-16", "2016-17"]
    assert p["season"].tolist() == ["2015-16", "2015-16", "2016-17", "2016-17"]


def _games_with_absences(seed, cost_per_minute):
    """Simulated games where each missing rotation minute costs `cost_per_minute` points."""
    rng = np.random.default_rng(seed)
    games = simulate_seasons(seasons=4, seed=seed)
    home_missing = rng.choice([0, 0, 0, 12, 24, 36], len(games)).astype(float)
    away_missing = rng.choice([0, 0, 0, 12, 24, 36], len(games)).astype(float)
    margin = games["home_pts"] - games["away_pts"] - np.round(cost_per_minute * (home_missing - away_missing))
    margin = margin.where(margin != 0, 1)
    return games.assign(
        home_pts=105 + margin.clip(lower=0),
        away_pts=105 + (-margin).clip(lower=0),
        home_missing=home_missing,
        away_missing=away_missing,
    )


def test_missing_penalty_helps_when_absences_matter():
    games = _games_with_absences(seed=31, cost_per_minute=0.12)  # a 36-minute star ~ 4 points
    plain, _ = run_elo(games, EloModel(missing_penalty=0))
    aware, _ = run_elo(games, EloModel(missing_penalty=3))  # 3 Elo/min ~ 0.11 points/min
    later = plain["season"] != "2015-16"
    assert summarize(aware[later])["log_loss"] < summarize(plain[later])["log_loss"] - 0.005


def test_missing_penalty_needs_player_data():
    with pytest.raises(ValueError, match="add_availability"):
        run_elo(simulate_seasons(seasons=1), EloModel(missing_penalty=2))


def test_unknown_absences_count_as_nobody_missing():
    games = _games_with_absences(seed=32, cost_per_minute=0)
    games.loc[games.index[:100], ["home_missing", "away_missing"]] = np.nan
    results, _ = run_elo(games, EloModel(missing_penalty=2))
    assert results["p_home"].notna().all()


def test_to_games_keeps_neutral_site_games():
    raw = pd.DataFrame(
        {
            "GAME_ID": ["001", "001", "002", "002"],
            "GAME_DATE": ["2024-11-02"] * 2 + ["2024-11-03"] * 2,
            "TEAM_ABBREVIATION": ["WAS", "MIA", "BOS", "NYK"],
            "MATCHUP": ["WAS @ MIA", "MIA @ WAS", "BOS vs. NYK", "NYK @ BOS"],  # 001: Mexico City
            "PTS": [98, 118, 110, 100],
        }
    )
    g = to_games(raw, "2024-25").set_index("game_id")
    cols = ["home", "away", "home_pts", "away_pts", "neutral"]
    assert g.loc["001", cols].tolist() == ["WAS", "MIA", 98, 118, 1]  # nominal home: later name
    assert g.loc["002", ["home", "away", "neutral"]].tolist() == ["BOS", "NYK", 0]


def test_neutral_games_get_no_home_advantage():
    m = EloModel(home_adv=60, home_k=1.0)
    assert m.win_prob("A", "B", neutral=1) == 0.5
    assert m.win_prob("A", "B") > 0.5
    m.update("A", "B", 90, 110, neutral=1)
    assert m.home_adv == 60  # a neutral-site result says nothing about home court


def test_home_edge_learning_waits_until_the_next_day():
    games = pd.DataFrame(
        {
            "game_id": ["1", "2", "3"],
            "season": "2023-24",
            "date": pd.to_datetime(["2024-01-01", "2024-01-01", "2024-01-02"]),
            "home": ["A", "C", "E"],
            "away": ["B", "D", "F"],
            "home_pts": [130, 100, 100],
            "away_pts": [100, 101, 101],
        }
    )
    results, model = run_elo(games, EloModel(home_adv=60, home_k=5.0, b2b_penalty=0))
    p = results["p_home"].tolist()
    assert p[0] == p[1]  # same day: game 2 can't use game 1's result (all teams are new)
    assert p[2] != p[0]  # next day: the home edge has moved
    assert model.home_adv != 60
