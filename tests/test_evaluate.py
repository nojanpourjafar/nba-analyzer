import numpy as np
import pandas as pd
import pytest

from nba_analyzer.evaluate import (
    accuracy,
    against_the_spread,
    brier,
    calibration_table,
    compare_to_market,
    log_loss,
    spread_errors,
)


def test_coin_flip_reference_scores():
    p = np.full(4, 0.5)
    y = np.array([1, 0, 1, 0])
    assert brier(p, y) == pytest.approx(0.25)
    assert log_loss(p, y) == pytest.approx(np.log(2))


def test_perfect_predictions():
    y = np.array([1, 0, 1])
    p = y.astype(float)
    assert brier(p, y) == 0
    assert log_loss(p, y) < 1e-9  # clipped, not infinite
    assert accuracy(p, y) == 1


def test_confident_miss_is_finite():
    assert np.isfinite(log_loss(np.array([0.0]), np.array([1])))


def test_calibration_table_buckets():
    p = np.array([0.05, 0.15, 0.95, 1.0])
    y = np.array([0, 0, 1, 1])
    t = calibration_table(p, y)
    assert list(t.index) == ["0.0-0.1", "0.1-0.2", "0.9-1.0"]  # 1.0 lands in the top bucket
    assert t.loc["0.9-1.0", "games"] == 2
    assert t.loc["0.9-1.0", "actual"] == 1.0


def test_compare_to_market_uses_only_priced_games():
    rng = np.random.default_rng(0)
    n = 4000
    truth = rng.uniform(0.2, 0.8, n)
    y = (rng.uniform(size=n) < truth).astype(int)
    model = np.clip(truth + rng.normal(0, 0.15, n), 0.01, 0.99)  # noisy view of the truth
    market = truth.copy()
    market[:500] = np.nan  # some games have no odds
    results = pd.DataFrame({"p_home": model, "p_market": market, "home_win": y})
    t = compare_to_market(results)
    assert list(t.index) == ["model", "market"]
    assert t.loc["model", "games"] == t.loc["market", "games"] == n - 500
    assert t.loc["market", "brier"] < t.loc["model", "brier"]
    assert t.loc["market", "log_loss"] < t.loc["model", "log_loss"]


def test_compare_to_market_needs_prices():
    results = pd.DataFrame({"p_home": [0.6], "p_market": [np.nan], "home_win": [1]})
    with pytest.raises(ValueError):
        compare_to_market(results)


def test_against_the_spread_counts_wins_losses_and_pushes():
    results = pd.DataFrame(
        {
            "spread": [8.0, 1.0, 5.0, 3.0, 2.0],  # model's expected home margin
            "market_spread": [5.0, 4.0, 5.0, 2.5, 6.0],
            "home_pts": [110, 100, 104, 100, 106],
            "away_pts": [100, 103, 100, 99, 100],  # margins 10, -3, 4, 1, 6
        }
    )
    t = against_the_spread(results, edges=(0, 3)).set_index("edge")
    # gap +3: home, covers (10 > 5) -> won. gap -3: away, home -3 < 4 -> won.
    # gap 0: no bet. gap +0.5: home, 1 < 2.5 -> lost. gap -4: margin 6 == line -> push, no bet.
    assert (t.loc[0, "bets"], t.loc[0, "won"]) == (3, 2)
    assert (t.loc[3, "bets"], t.loc[3, "won"]) == (2, 2)


def test_spread_errors():
    results = pd.DataFrame(
        {
            "spread": [4.0, -2.0],
            "market_spread": [3.0, np.nan],
            "home_pts": [110, 100],
            "away_pts": [100, 104],
        }
    )
    e = spread_errors(results)
    assert e == {"games": 1, "model_mae": 6.0, "market_mae": 7.0}


def test_availability_effect_recovers_a_known_slope():
    from nba_analyzer.evaluate import availability_effect

    rng = np.random.default_rng(0)
    n = 20000
    home_missing = rng.exponential(15, n)
    away_missing = rng.exponential(15, n)
    spread = rng.normal(2, 6, n)
    # Each missing minute costs 0.1 points that the spread doesn't know about.
    margin = np.round(spread - 0.1 * (home_missing - away_missing) + rng.normal(0, 12, n))
    results = pd.DataFrame(
        {
            "spread": spread,
            "home_missing": home_missing,
            "away_missing": away_missing,
            "home_pts": 100 + np.maximum(margin, 0),
            "away_pts": 100 + np.maximum(-margin, 0),
        }
    )
    e = availability_effect(results)
    assert e["slope"] == pytest.approx(-0.1, abs=0.02)
    assert e["per_starter"] == pytest.approx(-3.6, abs=0.7)
    t = e["table"]
    assert t.loc["home missing 30+ more", "avg_miss"] < 0 < t.loc["away missing 30+ more", "avg_miss"]


def _blend_data(model_knows_more, seed=0):
    rng = np.random.default_rng(seed)
    n_per, seasons = 3000, ["s1", "s2", "s3", "s4"]
    rows = []
    for s in seasons:
        signal_a = rng.normal(0, 0.8, n_per)  # what the market knows
        signal_b = rng.normal(0, 0.5, n_per)  # extra information
        truth = 1 / (1 + np.exp(-(signal_a + signal_b)))
        y = (rng.uniform(size=n_per) < truth).astype(int)
        market = 1 / (1 + np.exp(-(signal_a + signal_b if not model_knows_more else signal_a)))
        model = 1 / (1 + np.exp(-(0.5 * signal_a + (signal_b if model_knows_more else 0))))
        rows.append(pd.DataFrame({"season": s, "p_market": market, "p_home": model, "home_win": y}))
    return pd.concat(rows, ignore_index=True)


def test_blend_finds_no_edge_when_the_market_knows_everything():
    from nba_analyzer.evaluate import blend_walk_forward

    t = blend_walk_forward(_blend_data(model_knows_more=False))
    assert t["season"].tolist() == ["s3", "s4"]
    assert t["gain"].mean() < 0.002  # weights are noisy (model overlaps the market); gain is what counts


def test_blend_finds_an_edge_when_the_model_knows_more():
    from nba_analyzer.evaluate import blend_walk_forward

    t = blend_walk_forward(_blend_data(model_knows_more=True))
    assert (t["w_model"] > 0.5).all()
    assert (t["gain"] > 0.01).all()


def test_ats_record_counts_and_scores():
    from nba_analyzer.evaluate import ats_record

    results = pd.DataFrame(
        {
            "home_pts": [110, 100, 104, 100],
            "away_pts": [100, 103, 100, 99],  # margins 10, -3, 4, 1
            "market_spread": [5.0, 4.0, 4.0, np.nan],
        }
    )
    bet = pd.Series([True, True, True, True])
    pick_home = pd.Series([True, False, True, True])
    r = ats_record(results, bet, pick_home)
    # game 1: home covers -> won. game 2: away pick, home -3 < 4 -> won. game 3: push. game 4: no line.
    assert (r["bets"], r["won"], r["win_rate"]) == (2, 2, 1.0)
    assert r["z_vs_breakeven"] > 0
