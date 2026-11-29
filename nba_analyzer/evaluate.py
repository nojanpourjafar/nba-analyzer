"""Score probabilistic predictions: accuracy, Brier score, log loss, calibration."""

from __future__ import annotations

import numpy as np
import pandas as pd


def brier(p: np.ndarray, y: np.ndarray) -> float:
    """Mean squared error of probabilities. Lower is better; a coin flip scores 0.25."""
    return float(np.mean((p - y) ** 2))


def log_loss(p: np.ndarray, y: np.ndarray, eps: float = 1e-12) -> float:
    """Lower is better; a coin flip scores ~0.693."""
    p = np.clip(p, eps, 1 - eps)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def accuracy(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean((p >= 0.5) == (y == 1)))


def calibration_table(p: np.ndarray, y: np.ndarray, bins: int = 10) -> pd.DataFrame:
    """Group predictions into probability buckets and compare to how often the home team won.

    A well-calibrated model has predicted ~= actual in every bucket.
    """
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, bins - 1)
    df = pd.DataFrame({"bucket": idx, "p": p, "y": y})
    table = df.groupby("bucket").agg(games=("y", "size"), predicted=("p", "mean"), actual=("y", "mean"))
    table.index = [f"{edges[i]:.1f}-{edges[i + 1]:.1f}" for i in table.index]
    return table.round(3)


def summarize(results: pd.DataFrame) -> dict[str, float]:
    """Compare the model to a naive baseline that always predicts the league home-win rate."""
    p = results["p_home"].to_numpy()
    y = results["home_win"].to_numpy()
    base = np.full_like(p, y.mean(), dtype=float)
    return {
        "games": len(y),
        "accuracy": accuracy(p, y),
        "brier": brier(p, y),
        "log_loss": log_loss(p, y),
        "baseline_brier": brier(base, y),
        "baseline_log_loss": log_loss(base, y),
        "home_win_rate": float(y.mean()),
    }


def compare_to_market(results: pd.DataFrame) -> pd.DataFrame:
    """Score the model and the market side by side, on only the games that have a market price.

    Needs columns p_home, p_market and home_win. Lower Brier / log loss wins.
    """
    priced = results.dropna(subset=["p_market"])
    if priced.empty:
        raise ValueError("No games have a market price to compare against")
    y = priced["home_win"].to_numpy()
    rows = {}
    for name, col in [("model", "p_home"), ("market", "p_market")]:
        p = priced[col].to_numpy()
        rows[name] = {
            "games": len(y),
            "accuracy": accuracy(p, y),
            "brier": brier(p, y),
            "log_loss": log_loss(p, y),
        }
    table = pd.DataFrame(rows).T
    table["games"] = table["games"].astype(int)
    return table


def margin_errors(results: pd.DataFrame) -> dict[str, float]:
    """How far the predicted home margin (`spread`) misses the actual one, in points.

    Compared with always predicting the average home margin. NBA margins are noisy: even
    good spreads miss by about 10 points on average.
    """
    actual = (results["home_pts"] - results["away_pts"]).to_numpy(dtype=float)
    pred = results["spread"].to_numpy(dtype=float)
    base = np.full_like(actual, actual.mean())
    return {
        "margin_mae": float(np.mean(np.abs(pred - actual))),
        "margin_rmse": float(np.sqrt(np.mean((pred - actual) ** 2))),
        "baseline_margin_mae": float(np.mean(np.abs(base - actual))),
    }


SPREAD_BREAKEVEN = 110 / 210  # win rate needed to break even on standard -110 spread bets


def against_the_spread(results: pd.DataFrame, edges=(0, 2, 4)) -> pd.DataFrame:
    """Compare the model's spread with the market's, and simulate betting where they disagree.

    Needs spread (model), market_spread and the final score. For each edge, a bet is placed on
    every game where the model's expected margin differs from the market's by at least that
    many points, on the side the model prefers. A margin exactly on the line is a push (no
    bet). At standard -110 prices a bettor needs to win 52.4% of bets to break even.
    """
    d = results.dropna(subset=["market_spread"])
    if d.empty:
        raise ValueError("No games have a market spread to compare against")
    margin = d["home_pts"] - d["away_pts"]
    gap = d["spread"] - d["market_spread"]  # > 0: model likes home more than the market does
    rows = []
    for edge in edges:
        bet = (gap.abs() >= edge) & (gap != 0) & (margin != d["market_spread"])
        home_covers = margin > d["market_spread"]
        won = (home_covers == (gap > 0))[bet]
        rows.append(
            {
                "edge": edge,
                "bets": int(bet.sum()),
                "won": int(won.sum()),
                "win_rate": float(won.mean()) if len(won) else float("nan"),
            }
        )
    return pd.DataFrame(rows)


def spread_errors(results: pd.DataFrame) -> dict[str, float]:
    """Mean absolute miss (points) of the model's and the market's spreads on the same games."""
    d = results.dropna(subset=["market_spread"])
    margin = d["home_pts"] - d["away_pts"]
    return {
        "games": len(d),
        "model_mae": float((d["spread"] - margin).abs().mean()),
        "market_mae": float((d["market_spread"] - margin).abs().mean()),
    }


def availability_effect(results: pd.DataFrame, spread_col: str = "spread") -> dict:
    """How much missing players explain what a spread got wrong.

    Regresses the spread's miss (actual home margin minus `spread_col`) on the missing-minutes
    gap (home_missing - away_missing). A clearly negative slope means teams missing more
    minutes do worse than that spread expected, i.e. the spread ignores who is out.
    Returns the slope in points per missing minute and per 36 missing minutes (about one
    starter), its standard error, and the average miss by size of the gap.
    """
    d = results.dropna(subset=["home_missing", "away_missing", spread_col])
    gap = (d["home_missing"] - d["away_missing"]).to_numpy(dtype=float)
    miss = (d["home_pts"] - d["away_pts"] - d[spread_col]).to_numpy(dtype=float)
    gap_c = gap - gap.mean()
    slope = float(gap_c @ (miss - miss.mean()) / (gap_c @ gap_c))
    resid = miss - miss.mean() - slope * gap_c
    se = float(np.sqrt(resid @ resid / (len(d) - 2) / (gap_c @ gap_c)))
    bins = [-np.inf, -30, -10, 10, 30, np.inf]
    labels = [
        "away missing 30+ more",
        "away 10-30 more",
        "within 10",
        "home 10-30 more",
        "home missing 30+ more",
    ]
    table = (
        pd.DataFrame({"gap": pd.cut(gap, bins, labels=labels), "miss": miss})
        .groupby("gap", observed=False)["miss"]
        .agg(games="size", avg_miss="mean")
        .round(2)
    )
    return {
        "games": len(d),
        "slope": slope,
        "per_starter": 36 * slope,
        "se_per_starter": 36 * se,
        "table": table,
    }


def _fit_logistic(X: np.ndarray, y: np.ndarray, iters: int = 50) -> np.ndarray:
    """Plain logistic regression by Newton's method (with a tiny ridge for stability)."""
    w = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ w))
        H = X.T @ (X * (p * (1 - p))[:, None]) + 1e-6 * np.eye(len(w))
        w -= np.linalg.solve(H, X.T @ (p - y))
    return w


def _logit(p) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def blend_walk_forward(
    results: pd.DataFrame, extra: tuple[str, ...] = ("model",), min_train: int = 2
) -> pd.DataFrame:
    """Can anything improve on the market? Fit a blend on past seasons, score the next one.

    The blend is a logistic regression of the home win on logit(p_market) plus `extra` inputs:
    "model" (logit of p_home) and/or "missing" (missing-minutes gap per 36 minutes). For each
    season after the first `min_train`, it is fitted on earlier seasons only and compared with
    the market alone. A blend that keeps beating the market is evidence of an edge; weights near
    zero on the extras mean the market already has that information.
    """
    d = results.dropna(subset=["p_market"])
    if "missing" in extra:
        d = d.dropna(subset=["home_missing", "away_missing"])
    columns = {
        "model": lambda df: _logit(df["p_home"]),
        "missing": lambda df: ((df["home_missing"] - df["away_missing"]) / 36).to_numpy(dtype=float),
    }

    def design(df):
        return np.column_stack([np.ones(len(df)), _logit(df["p_market"])] + [columns[c](df) for c in extra])

    seasons = sorted(d["season"].unique())
    rows = []
    for i in range(min_train, len(seasons)):
        train, test = d[d["season"].isin(seasons[:i])], d[d["season"] == seasons[i]]
        w = _fit_logistic(design(train), train["home_win"].to_numpy())
        p_blend = 1 / (1 + np.exp(-design(test) @ w))
        y = test["home_win"].to_numpy()
        row = {"season": seasons[i], "w_market": w[1]}
        row.update({f"w_{c}": w[2 + j] for j, c in enumerate(extra)})
        row.update({"market": log_loss(test["p_market"].to_numpy(), y), "blend": log_loss(p_blend, y)})
        rows.append(row)
    table = pd.DataFrame(rows)
    table["gain"] = table["market"] - table["blend"]
    return table


def ats_record(results: pd.DataFrame, bet: pd.Series, pick_home: pd.Series) -> dict:
    """Record of betting against the market's spread on games where `bet` is True.

    `pick_home` says which side each bet takes. Pushes (margin exactly on the line) don't count.
    Also returns how many standard errors the win rate sits above break-even at -110 prices
    (around +2 or more is needed before taking it seriously).
    """
    margin = results["home_pts"] - results["away_pts"]
    line = results["market_spread"]
    placed = bet & line.notna() & (margin != line)
    won = ((margin > line) == pick_home)[placed]
    n = int(placed.sum())
    rate = float(won.mean()) if n else float("nan")
    se = np.sqrt(SPREAD_BREAKEVEN * (1 - SPREAD_BREAKEVEN) / n) if n else float("nan")
    return {
        "bets": n,
        "won": int(won.sum()),
        "win_rate": rate,
        "z_vs_breakeven": (rate - SPREAD_BREAKEVEN) / se,
    }
