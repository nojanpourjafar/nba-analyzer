"""The live market comparison: the market's price for each game, and paper bets against it.

Two snapshots of the betting market are kept for every game, append-only like the predictions:
"at_pick", taken when the model's prediction is locked, and "closing", the last line in the hour
before tip-off. The paper-bet rule is fixed in advance: 1 unit on any side where the model's
chance is at least EDGE above the market's (margin removed), at the moneyline available when the
pick was locked. The backtest found no edge over the market, so these bets are expected to lose
slowly; they are here to measure that honestly, not to recommend betting.
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

MARKET_COLUMNS = [
    "game_id",
    "kind",
    "captured_at",
    "provider",
    "home_ml",
    "away_ml",
    "home_spread",
    "p_market",
]
EDGE = 0.05  # bet when the model's chance beats the market's by at least 5 points


def log_market(rows: pd.DataFrame, kind: str, path: str | Path) -> pd.DataFrame:
    """Append market snapshots of `kind` for games that don't have one yet. Returns rows added."""
    path = Path(path)
    logged = (
        pd.read_csv(path, dtype={"game_id": str}) if path.exists() else pd.DataFrame(columns=MARKET_COLUMNS)
    )
    have = set(logged.loc[logged["kind"] == kind, "game_id"].astype(str))
    new = rows[~rows["game_id"].astype(str).isin(have)].assign(kind=kind)
    new = new.drop_duplicates("game_id")
    if new.empty:
        return new
    new["captured_at"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.parent.mkdir(parents=True, exist_ok=True)
    new[MARKET_COLUMNS].to_csv(path, mode="a", header=not path.exists(), index=False)
    return new


def _payout(ml: np.ndarray) -> np.ndarray:
    """Profit per unit staked on a winning bet at American odds `ml`."""
    return np.where(ml > 0, ml / 100, 100 / np.abs(ml))


def with_market(graded: pd.DataFrame, market: pd.DataFrame) -> pd.DataFrame:
    """Graded predictions joined with the market at pick time (p_pick, *_ml) and at close (p_close)."""
    m = market.assign(game_id=market["game_id"].astype(str))
    pick = m[m["kind"] == "at_pick"].drop_duplicates("game_id")
    close = m[m["kind"] == "closing"].drop_duplicates("game_id")
    at_pick = pick[["game_id", "p_market", "home_ml", "away_ml"]].rename(columns={"p_market": "p_pick"})
    out = graded.merge(at_pick, on="game_id", how="inner")
    return out.merge(
        close[["game_id", "p_market"]].rename(columns={"p_market": "p_close"}), on="game_id", how="left"
    )


def paper_bets(graded: pd.DataFrame, market: pd.DataFrame, edge: float = EDGE) -> pd.DataFrame:
    """One row per paper bet: the side, its odds, the edge, the result and the profit in units.

    beat_close is whether the market moved toward the bet by tip-off (the bet side's closing
    chance is above its chance at pick time): the usual early sign of a real edge, since final
    scores are mostly noise over small samples.
    """
    g = with_market(graded, market)
    if g.empty:
        return pd.DataFrame(columns=["game_id", "date", "team", "ml", "edge", "won", "profit", "beat_close"])
    home_edge = g["p_home"] - g["p_pick"]
    home = home_edge >= edge
    away = -home_edge >= edge
    bets = g[home | away].copy()
    on_home = home[home | away].to_numpy()
    bets["team"] = np.where(on_home, bets["home"], bets["away"])
    bets["ml"] = np.where(on_home, bets["home_ml"], bets["away_ml"])
    bets["edge"] = np.abs(home_edge[home | away].to_numpy())
    bets["won"] = np.where(on_home, bets["home_win"] == 1, bets["home_win"] == 0)
    bets["profit"] = np.where(bets["won"], _payout(bets["ml"].to_numpy(float)), -1.0)
    moved = np.where(on_home, bets["p_close"] - bets["p_pick"], bets["p_pick"] - bets["p_close"])
    bets["beat_close"] = np.where(bets["p_close"].isna(), np.nan, moved > 0)
    return bets[["game_id", "date", "team", "ml", "edge", "won", "profit", "beat_close"]].reset_index(
        drop=True
    )
