"""The paper-trading record in markdown (predictions/RECORD.md): the scores so far, the comparison
with the betting market and paper bets, the latest results and the picks still to be played."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

from nba_analyzer.betting import EDGE, paper_bets, with_market
from nba_analyzer.evaluate import accuracy, brier, log_loss
from nba_analyzer.live import LOCK_HOURS, grade


def markdown(df: pd.DataFrame) -> str:
    """A plain markdown table (avoids a dependency on tabulate)."""
    cells = [list(map(str, df.columns)), *df.astype(str).values.tolist()]
    rows = ["| " + " | ".join(r) + " |" for r in cells]
    return "\n".join([rows[0], "|" + "---|" * len(df.columns), *rows[1:]])


def with_pick(df: pd.DataFrame) -> pd.DataFrame:
    home_fav = df["p_home"] >= 0.5
    return df.assign(
        pick=df["home"].where(home_fav, df["away"]),
        confidence=df["p_home"].where(home_fav, 1 - df["p_home"]).map("{:.0%}".format),
    )


def market_lines(graded: pd.DataFrame, market: pd.DataFrame) -> list[str]:
    """Record sections comparing the model with the betting market, and the paper bets."""
    both = with_market(graded, market)
    if both.empty:
        return []
    y = both["home_win"].to_numpy()
    rows = []
    for name, col, sub in (("Model", "p_home", both), ("Elo only", "p_elo", both),
                           ("Market when the pick was locked", "p_pick", both),
                           ("Market at close", "p_close", both.dropna(subset=["p_close"])),
                           ("Model, same games as the close", "p_home", both.dropna(subset=["p_close"])),
                           ):  # fmt: skip
        if len(sub):
            ys = sub["home_win"].to_numpy() if sub is not both else y
            p = sub[col].to_numpy()
            rows.append({"": name, "games": len(sub), "accuracy": f"{accuracy(p, ys):.1%}",
                         "log loss": f"{log_loss(p, ys):.4f}"})  # fmt: skip
    lines = ["## Against the betting market", "",
             "DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.", "",
             markdown(pd.DataFrame(rows)), ""]  # fmt: skip
    bets = paper_bets(graded, market)
    rule = (
        f"Paper bets: 1 unit wherever the model's chance beats the market's by {EDGE:.0%} or more, at the "
        "line when the pick was locked. The backtest found no edge, so expect a slow loss."
    )
    if bets.empty:
        return [*lines, rule, ""]
    won = int(bets["won"].sum())
    closed = bets.dropna(subset=["beat_close"])
    beat = f"{int(closed['beat_close'].sum())} of {len(closed)}" if len(closed) else "-"
    lines += [rule, "", markdown(pd.DataFrame([{
        "bets": len(bets), "won-lost": f"{won}-{len(bets) - won}", "units": f"{bets['profit'].sum():+.2f}",
        "return": f"{bets['profit'].sum() / len(bets):+.1%}",
        "beat the closing line": beat,
    }])), ""]  # fmt: skip
    return lines


def write_record(
    log: pd.DataFrame, games: pd.DataFrame, path: Path, now: datetime, market: pd.DataFrame | None = None
) -> None:
    graded = grade(log, games)
    lines = [
        "# Paper-trading record",
        "",
        f"Updated {now:%Y-%m-%d %H:%M} ET. Each game is predicted in the {LOCK_HOURS:g} hours before "
        "tip-off, with the latest injury report, and committed to this repository before it starts; the "
        "commit history is the timestamp.",
        "",
    ]
    if len(graded):
        y = graded["home_win"].to_numpy()
        summary = []
        for name, col in (("Model (Elo + lineups)", "p_home"), ("Elo only", "p_elo")):
            p = graded[col].to_numpy()
            summary.append({"model": name, "games": len(graded), "accuracy": f"{accuracy(p, y):.1%}",
                            "log loss": f"{log_loss(p, y):.4f}", "Brier": f"{brier(p, y):.4f}"})  # fmt: skip
        recent = with_pick(graded.sort_values(["date", "game_id"]).tail(15))
        recent["score"] = recent["home_pts"].astype(str) + "-" + recent["away_pts"].astype(str)
        recent["correct"] = ((recent["p_home"] >= 0.5) == (recent["home_win"] == 1)).map(
            {True: "yes", False: "no"}
        )
        columns = ["date", "home", "away", "pick", "confidence", "score", "correct"]
        lines += ["## So far", "", markdown(pd.DataFrame(summary)), ""]
        if market is not None:
            lines += market_lines(graded, market)
        lines += ["## Latest results", "", markdown(recent[columns]), ""]
    pending = log[~log["game_id"].astype(str).isin(graded["game_id"])].sort_values(["date", "game_id"])
    if len(pending):
        lines += [
            "## Upcoming",
            "",
            markdown(with_pick(pending)[["date", "home", "away", "pick", "confidence"]]),
            "",
        ]
    path.write_text("\n".join(lines))
