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

from nba_analyzer import sources
from nba_analyzer.elo import EloModel, run_elo
from nba_analyzer.evaluate import calibration_table, log_loss
from nba_analyzer.model import player_ratings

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


def top_players(rated: pd.DataFrame, t: dict, path: Path, n: int = 12) -> None:
    season = rated["season"].max()
    current = rated[rated["season"] == season]
    played = current.groupby("player_id")["minutes"].sum()
    latest = rated.dropna(subset=["rating_after"]).sort_values("date").groupby("player_id").tail(1)
    latest = latest.set_index("player_id")
    top = latest.loc[latest.index.intersection(played[played >= 200].index)].nlargest(n, "rating_after")[::-1]
    fig, ax = plt.subplots(figsize=(7.5, 5.2), dpi=150)
    fig.subplots_adjust(top=0.76, left=0.28, right=0.93, bottom=0.08)
    styled(ax, t, f"The model's current player ratings ({season} players)",
           "Net points per 100 possessions vs an average player, from play-by-play (RAPM),\n"
           "shrunk toward box-score ratings. Older games fade out over about two years.")  # fmt: skip
    ax.grid(axis="y", visible=False)
    ax.grid(axis="x", color=t["grid"], linewidth=0.8)
    ax.barh(top["player"], top["rating_after"], color=t["model"], height=0.62)
    for y, v in enumerate(top["rating_after"]):
        ax.text(v + 0.1, y, f"{v:+.1f}", va="center", color=t["text"], fontsize=9)
    ax.tick_params(axis="y", labelcolor=t["text"], labelsize=10)
    fig.savefig(path, facecolor=t["surface"])
    plt.close(fig)


def race_keyframes(games: pd.DataFrame, season: str, step: int = 2) -> list[dict]:
    """Elo ratings and win-loss records after every `step` game days of a season."""
    played = games[games["season"] <= season]
    current = played[played["season"] == season]
    days = sorted(current["date"].unique())
    days = days[::step] + ([days[-1]] if (len(days) - 1) % step else [])
    teams = sorted(set(current["home"]) | set(current["away"]))
    keys = []
    for day in days:
        _, model = run_elo(played[played["date"] <= day], EloModel(home_adv=40.0))
        so_far = current[current["date"] <= day]
        home_won = so_far["home_pts"] > so_far["away_pts"]
        wins = pd.concat([so_far.loc[home_won, "home"], so_far.loc[~home_won, "away"]]).value_counts()
        losses = pd.concat([so_far.loc[~home_won, "home"], so_far.loc[home_won, "away"]]).value_counts()
        ratings = pd.Series({t: model.ratings[t] for t in teams})
        keys.append({"day": pd.Timestamp(day), "ratings": ratings, "rank": ratings.rank(ascending=False) - 1,
                     "wins": wins.reindex(teams, fill_value=0), "losses": losses.reindex(teams, fill_value=0),
                     "progress": len(so_far) / len(current)})  # fmt: skip
    return keys


def elo_race(
    keys: list[dict], season: str, t: dict, path: Path, n: int = 12, sub: int = 4, fps: int = 15
) -> None:
    """A smooth bar-chart race of the top `n` teams' Elo ratings through a season."""
    glide: dict = {}
    frames = [(i, j / sub) for i in range(len(keys) - 1) for j in range(sub)] + [
        (len(keys) - 1, 0.0)
    ] * fps * 3
    top_values = pd.concat([k["ratings"][k["rank"] < n] for k in keys])
    lo, hi = top_values.min() - 70, top_values.max() + 95
    fig, ax = plt.subplots(figsize=(8, 5.4), dpi=100)
    fig.subplots_adjust(top=0.8, left=0.1, right=0.97, bottom=0.05)

    def draw(frame):
        i, frac = frames[frame]
        a, b = keys[i], keys[min(i + 1, len(keys) - 1)]
        e = frac  # constant speed between snapshots: no stop-start pulsing
        value = a["ratings"] + (b["ratings"] - a["ratings"]) * e
        # Slot = order by the rating shown right now; each bar glides toward its slot over a few
        # frames, so only teams actually passing each other overlap, and only briefly.
        if "order" not in glide or frame == 0:
            glide["order"] = list(value.sort_values(ascending=False).index)
        order = glide["order"]
        margin = 0.0 if i == len(keys) - 1 else 5.0  # 5 Elo is noise; final standings exact
        swapped = True
        while swapped:  # a team passes another only once clearly ahead: near-ties don't flicker
            swapped = False
            for k in range(len(order) - 1):
                if value[order[k + 1]] > value[order[k]] + margin:
                    order[k], order[k + 1] = order[k + 1], order[k]
                    swapped = True
        target = pd.Series(range(len(order)), index=order, dtype=float)[value.index]
        if "y" not in glide or frame == 0:
            glide["y"] = target.copy()
        glide["y"] = glide["y"] + 0.5 * (target - glide["y"])
        rank = glide["y"]
        later = b if frac >= 0.5 else a
        ax.clear()
        for txt in fig.texts[:]:
            txt.remove()
        for line in fig.lines[:]:
            line.remove()
        styled(ax, t, f"The {season} NBA season in Elo ratings",
               f"Top {n} teams, re-ranked as they pass each other. Record = wins-losses so far.")  # fmt: skip
        progress = a["progress"] + (b["progress"] - a["progress"]) * e
        fig.add_artist(plt.Line2D([0.02, 0.98], [0.845, 0.845], color=t["grid"], linewidth=3))
        fig.add_artist(
            plt.Line2D([0.02, 0.02 + 0.96 * progress], [0.845, 0.845], color=t["model"], linewidth=3)
        )
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=t["grid"], linewidth=0.8)
        shown = rank[rank < n + 0.5].sort_values()  # includes the team sliding in from below
        y = n - 1 - shown
        # A ring in the surface colour keeps bars distinct while they pass each other.
        ax.barh(y, value[shown.index] - lo, left=lo, color=t["model"], height=0.74,
                edgecolor=t["surface"], linewidth=2)  # fmt: skip
        for team in shown.index[shown <= n - 0.75]:  # only bars fully on screen
            row = n - 1 - shown[team]
            moving = abs(glide["y"][team] - target[team])
            if moving > 0.35:
                continue  # mid-pass (bars on top of each other, ~0.15 s): no labels to collide
            label = dict(va="center", color=t["text"], fontweight="bold")
            ax.text(lo - 6, row, team, ha="right", fontsize=11, **label)
            if moving > 0.2:
                continue  # numbers reappear once the bar has settled
            record = f"{later['wins'][team]}-{later['losses'][team]}"
            ax.text(value[team] + 6, row, f"{value[team]:.0f}", ha="left", va="center", color=t["text"],
                    fontsize=10, fontweight="bold")  # fmt: skip
            ax.text(value[team] + 46, row, record, ha="left", va="center", color=t["muted"], fontsize=9.5)
        day = a["day"] + (b["day"] - a["day"]) * e
        ax.text(0.985, 0.04, f"{day:%b %d}", transform=ax.transAxes, ha="right", va="bottom",
                color=t["muted"], fontsize=28, fontweight="bold", alpha=0.55)  # fmt: skip
        ax.set_xlim(lo, hi)
        ax.set_ylim(-0.55, n - 0.4)
        ax.set_yticks([])
        ax.tick_params(axis="x", labelbottom=False)  # values are on the bars
        ax.spines["bottom"].set_visible(False)

    anim = animation.FuncAnimation(fig, draw, frames=len(frames))
    anim.save(path, writer=animation.PillowWriter(fps=fps), savefig_kwargs={"facecolor": t["surface"]})
    plt.close(fig)
    shrink_gif(path, fps)


def shrink_gif(path: Path, fps: int, colors: int = 32) -> None:
    """Re-encode with one small shared palette: a much smaller file, visually the same."""
    from PIL import Image, ImageSequence

    with Image.open(path) as gif:
        frames = [f.convert("RGB") for f in ImageSequence.Iterator(gif)]
    palette = frames[len(frames) // 2].quantize(colors=colors, method=Image.Quantize.MEDIANCUT)
    small = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    small[0].save(
        path, save_all=True, append_images=small[1:], duration=round(1000 / fps), loop=0, optimize=True
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--out", default="docs/figures")
    ap.add_argument("--race-season", default="2025-26", help="season for the animated rating race")
    ap.add_argument("--cache", default="data/raw", help="where play-by-play files are cached")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    read = dict(dtype={"game_id": str})
    pred = pd.read_csv(f"{args.data}/model_predictions.csv", parse_dates=["date"], **read)
    pred = pred.dropna(subset=["p_model"])
    games = pd.read_csv(f"{args.data}/games.csv", parse_dates=["date"], **read)
    players = pd.read_csv(f"{args.data}/player_games.csv", parse_dates=["date"], **read)
    keys = race_keyframes(games, args.race_season, step=3)
    possessions = sources.load_possessions(sorted(games["season"].unique()), args.cache)
    rated = player_ratings(games, players, possessions)
    for mode, t in THEMES.items():
        log_loss_by_season(pred, t, out / f"log_loss_by_season_{mode}.png")
        calibration(pred, t, out / f"calibration_{mode}.png")
        top_players(rated, t, out / f"top_players_{mode}.png")
        elo_race(keys, args.race_season, t, out / f"elo_race_{mode}.gif")
        print(f"{mode}: 4 figures written to {out}")


if __name__ == "__main__":
    main()
