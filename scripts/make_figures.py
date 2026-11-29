"""Build the README figures (light and dark versions of each) into docs/figures/.

Usage:  python scripts/evaluate.py --odds data/odds.csv   # writes data/model_predictions.csv
        python scripts/make_figures.py

Needs the "report" extra: pip install -e ".[report]". Colours follow a validated categorical
palette (colour-blind safe for these three series); every line is also labelled directly.
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import animation

from nba_analyzer.elo import EloModel, run_elo
from nba_analyzer.evaluate import calibration_table, log_loss
from nba_analyzer.model import BOX_WEIGHT_SEASONS
from nba_analyzer.players import fit_box_weights, rate_players

THEMES = {
    "light": {"surface": "#ffffff", "text": "#191919", "muted": "#666666", "grid": "#e6e6e6",
              "model": "#257de0", "market": "#f47230", "elo": "#00b894"},
    "dark": {"surface": "#191919", "text": "#efefef", "muted": "#9c9c9c", "grid": "#333333",
             "model": "#338ced", "market": "#e76624", "elo": "#00a888"},
}  # fmt: skip


def styled(ax, t, title, subtitle):
    ax.set_facecolor(t["surface"])
    ax.figure.set_facecolor(t["surface"])
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(t["grid"])
    ax.tick_params(colors=t["muted"], labelsize=10, length=0)
    ax.grid(axis="y", color=t["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    ax.figure.text(0.02, 0.965, title, color=t["text"], fontsize=14, fontweight="bold", va="top")
    ax.figure.text(0.02, 0.905, subtitle, color=t["muted"], fontsize=10, va="top")


def log_loss_by_season(pred: pd.DataFrame, t: dict, path: Path) -> None:
    rows = []
    for season, s in pred.groupby("season"):
        y = s["home_win"].to_numpy()
        priced = s.dropna(subset=["p_market"])
        rows.append({"season": season + (" (so far)" if len(s) < 1000 else ""),
                     "Elo only": log_loss(s["p_home"].to_numpy(), y),
                     "Elo + lineups": log_loss(s["p_model"].to_numpy(), y),
                     "Market": log_loss(priced["p_market"].to_numpy(), priced["home_win"].to_numpy())
                     if len(priced) > 500 else np.nan})  # fmt: skip
    df = pd.DataFrame(rows)
    fig, ax = plt.subplots(figsize=(9, 4.8), dpi=150)
    fig.subplots_adjust(top=0.76, left=0.08, right=0.82, bottom=0.14)
    styled(
        ax,
        t,
        "The model vs plain Elo and the betting market",
        "Log loss per season, lower is better. Each season predicted using only earlier seasons.\n"
        "Market odds available through 2024-25.",
    )
    x = np.arange(len(df))
    for name, key in (("Elo only", "elo"), ("Elo + lineups", "model"), ("Market", "market")):
        ax.plot(x, df[name], color=t[key], linewidth=2, marker="o", markersize=6, label=name)
        last = df[name].last_valid_index()
        ax.annotate(name, (x[last], df[name][last]), xytext=(10, 0), textcoords="offset points",
                    color=t["text"], fontsize=10, va="center")  # fmt: skip
    ax.set_xticks(x, df["season"], rotation=0, fontsize=9)
    ax.set_ylabel("log loss", color=t["muted"], fontsize=10)
    leg = ax.legend(loc="lower left", frameon=False, fontsize=9, ncols=3, bbox_to_anchor=(0, -0.22))
    for text in leg.get_texts():
        text.set_color(t["text"])
    fig.savefig(path, facecolor=t["surface"])
    plt.close(fig)


def calibration(pred: pd.DataFrame, t: dict, path: Path) -> None:
    table = calibration_table(pred["p_model"].to_numpy(), pred["home_win"].to_numpy())
    table = table[table["games"] >= 50]
    fig, ax = plt.subplots(figsize=(5.6, 5.6), dpi=150)
    fig.subplots_adjust(top=0.82, left=0.14, right=0.95, bottom=0.12)
    styled(ax, t, "Calibration of the model", f"{int(table['games'].sum()):,} games, 2019-20 to now. "
           "On the line = says 70%, wins 70%.")  # fmt: skip
    ax.grid(axis="x", color=t["grid"], linewidth=0.8)
    ax.plot([0, 1], [0, 1], color=t["muted"], linewidth=1, linestyle=(0, (4, 4)))
    ax.plot(table["predicted"], table["actual"], color=t["model"], linewidth=2, marker="o", markersize=8,
            markeredgecolor=t["surface"], markeredgewidth=2)  # fmt: skip
    ax.annotate("perfect calibration", (0.66, 0.5), color=t["muted"], fontsize=9, rotation=45)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("predicted home-win chance", color=t["muted"], fontsize=10)
    ax.set_ylabel("actual home-win rate", color=t["muted"], fontsize=10)
    fig.savefig(path, facecolor=t["surface"])
    plt.close(fig)


def top_players(players: pd.DataFrame, t: dict, path: Path, n: int = 12) -> None:
    rated = rate_players(players, fit_box_weights(players, BOX_WEIGHT_SEASONS))
    season = rated["season"].max()
    current = rated[rated["season"] == season]
    played = current.groupby("player_id")["minutes"].sum()
    latest = rated.sort_values("date").groupby("player_id").tail(1).set_index("player_id")
    top = latest.loc[played[played >= 200].index].nlargest(n, "rating_after")[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 5.2), dpi=150)
    fig.subplots_adjust(top=0.76, left=0.28, right=0.93, bottom=0.08)
    styled(
        ax,
        t,
        f"Model's current player ratings ({season} players)",
        "Points per 48 min, from box scores. A fading average of recent games, so it still\n"
        "carries part of last season early on. Not a ranking of this season alone.",
    )
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=t["grid"], linewidth=0.8)
    ax.barh(top["player"], top["rating_after"], color=t["model"], height=0.62)
    for y, v in enumerate(top["rating_after"]):
        ax.text(v + 0.2, y, f"{v:.1f}", va="center", color=t["text"], fontsize=9)
    ax.tick_params(axis="y", labelcolor=t["text"], labelsize=10)
    fig.savefig(path, facecolor=t["surface"])
    plt.close(fig)


def elo_race(games: pd.DataFrame, season: str, t: dict, path: Path, n: int = 10) -> None:
    played = games[games["season"] <= season]
    days = pd.date_range(played[played["season"] == season]["date"].min(),
                         played[played["season"] == season]["date"].max(), freq="7D")  # fmt: skip
    frames = []
    for day in days:
        _, model = run_elo(played[played["date"] <= day], EloModel(home_adv=40.0))
        teams = set(played.loc[played["season"] == season, "home"])
        ratings = pd.Series({k: v for k, v in model.ratings.items() if k in teams})
        frames.append((day, ratings.nlargest(n)[::-1]))
    frames += [frames[-1]] * 8  # hold the final standings
    lo = min(r.min() for _, r in frames) - 40
    hi = max(r.max() for _, r in frames) + 25
    fig, ax = plt.subplots(figsize=(7.5, 5), dpi=100)
    fig.subplots_adjust(top=0.8, left=0.1, right=0.95, bottom=0.08)

    def draw(i):
        day, ratings = frames[i]
        ax.clear()
        for txt in fig.texts[:]:
            txt.remove()
        styled(ax, t, f"Top {n} teams by Elo rating, {season}", f"Week of {day:%b %d, %Y}")
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=t["grid"], linewidth=0.8)
        ax.barh(ratings.index, ratings.to_numpy() - lo, left=lo, color=t["model"], height=0.62)
        for y, v in enumerate(ratings.to_numpy()):
            ax.text(v + 4, y, f"{v:.0f}", va="center", color=t["text"], fontsize=9)
        ax.set_xlim(lo, hi)
        ax.tick_params(axis="y", labelcolor=t["text"], labelsize=11)

    anim = animation.FuncAnimation(fig, draw, frames=len(frames))
    anim.save(path, writer=animation.PillowWriter(fps=3), savefig_kwargs={"facecolor": t["surface"]})
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="docs/figures")
    ap.add_argument("--race-season", default="2025-26", help="season for the animated rating race")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    read = dict(dtype={"game_id": str})
    pred = pd.read_csv(f"{args.data}/model_predictions.csv", parse_dates=["date"], **read)
    pred = pred.dropna(subset=["p_model"])
    games = pd.read_csv(f"{args.data}/games.csv", parse_dates=["date"], **read)
    players = pd.read_csv(f"{args.data}/player_games.csv", parse_dates=["date"], **read)
    for mode, t in THEMES.items():
        log_loss_by_season(pred, t, out / f"log_loss_by_season_{mode}.png")
        calibration(pred, t, out / f"calibration_{mode}.png")
        top_players(players, t, out / f"top_players_{mode}.png")
        elo_race(games, args.race_season, t, out / f"elo_race_{mode}.gif")
        print(f"{mode}: 4 figures written to {out}")


if __name__ == "__main__":
    main()
