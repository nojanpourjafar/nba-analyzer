"""Live predictions must match the evaluated model, and the paper log must be append-only."""

import pandas as pd
import pytest

from nba_analyzer.features import add_lineup_strength
from nba_analyzer.live import LOG_COLUMNS, log_predictions, team_lineup_now
from nba_analyzer.players import BOX_STATS, rate_players


def _rated():
    rows = []
    for g, day in enumerate(pd.date_range("2024-01-01", periods=6, freq="2D"), start=1):
        for pid, mins, pts in ((1, 36.0, 30), (2, 30.0, 8), (3, 12.0, 4)):
            if not (pid == 1 and g == 3):  # the star sits game 3
                rows.append((str(g), "2023-24", day, "BOS", pid, mins, pts, 5))
    df = pd.DataFrame(
        rows, columns=["game_id", "season", "date", "team", "player_id", "minutes", "pts", "plus_minus"]
    )
    for col in BOX_STATS:
        if col not in df:
            df[col] = 0
    weights = pd.Series(0.0, index=["const", *BOX_STATS])
    weights["pts"] = 0.4
    return rate_players(df, weights)


def test_live_lineup_matches_the_backtest_feature():
    rated = _rated()
    games = pd.DataFrame({"game_id": ["6"], "home": ["BOS"], "away": ["NYK"]})
    pregame = pd.DataFrame({"game_id": ["6"], "player_id": [2], "p_sit": [0.5]})
    backtest = add_lineup_strength(games, rated, pregame, replacement=-1.0).iloc[0]
    full, loss = team_lineup_now(rated[rated["game_id"] != "6"], "BOS", "2023-24", {2: 0.5}, replacement=-1.0)
    assert full == backtest["home_full"]
    assert loss == backtest["home_loss"]


def test_new_season_starts_empty():
    assert team_lineup_now(_rated(), "BOS", "2024-25", {}) == (0.0, 0.0)


def test_paper_log_locks_the_first_prediction(tmp_path):
    path = tmp_path / "log.csv"
    first = pd.DataFrame([{c: 0 for c in LOG_COLUMNS} | {"game_id": "1", "p_home": 0.6}])
    assert len(log_predictions(first, path)) == 1
    changed = first.assign(p_home=0.9)
    second = pd.concat([changed, changed.assign(game_id="2")])
    added = log_predictions(second, path)
    assert added["game_id"].tolist() == ["2"]  # game 1 not overwritten or duplicated
    log = pd.read_csv(path, dtype={"game_id": str})
    assert log.set_index("game_id").loc["1", "p_home"] == 0.6
    assert len(log) == 2


def test_unrated_injured_player_counts_as_replacement_level():
    # Player 4 played only garbage time, so he has minutes but no rating. Him being on the
    # injury report must not blank the lineup, live or in the backtest.
    rated = _rated()
    extra = rated[rated["player_id"] == 3].assign(player_id=4, minutes=2.0, rating_after=float("nan"))
    rated = pd.concat([rated, extra], ignore_index=True)
    games = pd.DataFrame({"game_id": ["6"], "home": ["BOS"], "away": ["NYK"]})
    pregame = pd.DataFrame({"game_id": ["6"], "player_id": [4], "p_sit": [1.0]})
    backtest = add_lineup_strength(games, rated, pregame, replacement=-1.0).iloc[0]
    full, loss = team_lineup_now(rated[rated["game_id"] != "6"], "BOS", "2023-24", {4: 1.0}, replacement=-1.0)
    assert loss == backtest["home_loss"] == 0.0
    assert full == backtest["home_full"]


def test_paper_log_skips_games_without_a_model_probability(tmp_path):
    path = tmp_path / "log.csv"
    rows = pd.DataFrame(
        [{c: 0 for c in LOG_COLUMNS} | {"game_id": g, "p_home": p} for g, p in (("1", 0.6), ("2", None))]
    )
    assert log_predictions(rows, path)["game_id"].tolist() == ["1"]
    # Game 2 is still open, so a later run with a real probability can log it.
    assert log_predictions(rows.assign(p_home=0.7), path)["game_id"].tolist() == ["2"]


def _live_model():
    import numpy as np

    from nba_analyzer.elo import EloModel
    from nba_analyzer.live import LiveModel

    bos = _rated().assign(player="x")
    bos["player"] = bos["player_id"].map({1: "Star Player", 2: "Second Guy", 3: "Bench Guy"})
    nyk = bos.assign(team="NYK", player_id=bos["player_id"] + 10, rating_after=bos["rating_after"] - 3)
    rated = pd.concat([bos, nyk], ignore_index=True)
    elo = EloModel(ratings={"BOS": 1550.0, "NYK": 1460.0})
    last = pd.Series({"BOS": rated["date"].max(), "NYK": rated["date"].max()})
    return LiveModel(elo, rated, np.array([0.1, 0.65, 0.17]), "2023-24", last)


def test_power_rankings_rank_teams_and_list_who_is_out():
    from nba_analyzer.live import power_rankings

    model = _live_model()
    as_of = pd.Timestamp("2024-01-12 18:00")
    report = pd.DataFrame(
        {"team": ["BOS"], "player_id": [1], "status": ["Out"], "report_time": [as_of - pd.Timedelta(hours=2)]}
    )
    healthy = power_rankings(model, report.iloc[:0], as_of)
    hurt = power_rankings(model, report, as_of)
    assert healthy["team"].tolist() == ["BOS", "NYK"]
    assert healthy["chance"].iloc[0] > 0.5 > healthy["chance"].iloc[1]
    bos = hurt.set_index("team").loc["BOS"]
    assert bos["lost"] > 0 and bos["out"][0][0] == "Star Player"
    assert bos["chance"] < healthy.set_index("team").loc["BOS", "chance"]  # losing the star costs BOS
    # A report older than a few days is ignored.
    stale = report.assign(report_time=as_of - pd.Timedelta(days=5))
    assert power_rankings(model, stale, as_of).set_index("team").loc["BOS", "lost"] == 0


def test_explanation_ends_exactly_at_the_models_prediction():
    import numpy as np

    from nba_analyzer.live import FEATURE_SET, explain
    from nba_analyzer.model import _design

    weights = np.array([0.12, 0.65, 0.17])
    spread, home_full, home_loss, away_full, away_loss = -2.3, 9.0, 0.04, 11.2, 6.8
    frame = pd.DataFrame({"spread": [spread], "home_lineup": [home_full - home_loss],
                          "away_lineup": [away_full - away_loss]})  # fmt: skip
    p_model = float(1 / (1 + np.exp(-_design(frame, FEATURE_SET) @ weights))[0])
    p_results, p_rosters, p_final = explain(weights, spread, home_full, home_loss, away_full, away_loss)
    assert p_final == pytest.approx(p_model)
    assert p_results < 0.5 and p_rosters < p_results  # the away team looks better on both counts...
    assert p_final > 0.5  # ...until its injuries flip the pick


def test_who_is_out_lists_the_costliest_absences_first():
    from nba_analyzer.live import who_is_out

    values = pd.Series({1: 1.7, 2: 2.9, 3: 0.2, 4: 1.0})
    names = pd.Series({1: "Luka Doncic", 2: "Kyrie Irving", 3: "Bench Guy", 4: "Maybe Guy"})
    text = who_is_out(values, {1: 1.0, 2: 1.0, 3: 1.0, 4: 0.5}, names)
    minus = chr(0x2212)  # the page shows a true minus sign
    assert text == f"Kyrie Irving {minus}2.9; Luka Doncic {minus}1.7; Maybe Guy (questionable) {minus}0.5"


def test_reason_log_keeps_the_first_explanation(tmp_path):
    from nba_analyzer.live import REASON_COLUMNS, log_reasons

    path = tmp_path / "reasons.csv"
    row = pd.DataFrame([{c: "" for c in REASON_COLUMNS} | {"game_id": "1", "p_home": 0.6}])
    assert len(log_reasons(row, path)) == 1
    assert log_reasons(row.assign(p_home=0.9), path).empty
    assert pd.read_csv(path, dtype={"game_id": str}).loc[0, "p_home"] == 0.6
