"""Paper trading: grade past predictions, then predict games about to tip off.

Usage:  python scripts/paper_trade.py

Downloads fresh data from sportsdataverse (re-downloading the current season), appends
predictions to predictions/paper_log.csv for games that tip off within the next few hours (so
they use nearly the same injury news as the backtest), and rewrites predictions/RECORD.md with the
running record. A game's first prediction is never changed. Run hourly by
.github/workflows/paper_trade.yml, so each prediction's commit time is public proof that it was made
before the game.
"""

import argparse
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from nba_analyzer import sources
from nba_analyzer.data import season_label
from nba_analyzer.evaluate import accuracy, brier, log_loss
from nba_analyzer.live import grade, log_predictions, predict_upcoming

EASTERN = ZoneInfo("America/New_York")


EARLIEST_TIPOFF = pd.Timedelta(hours=12)  # noon ET: no regular-season game starts earlier
LOCK_HOURS = 3.0  # predict a game once it is this close to tip-off


def due(
    upcoming: pd.DataFrame, injuries: pd.DataFrame, as_of: pd.Timestamp, hours: float = LOCK_HOURS
) -> pd.Series:
    """Which upcoming games tip off after `as_of` but within `hours` of it (Eastern time).

    Predicting close to tip-off uses nearly the injury news the backtest uses (the last report an
    hour before the game); reports from a day earlier cost about 0.005 log loss. Tip-off times come
    from the injury reports. A game with no report yet is assumed to start at noon on its date, so
    a run never logs a game that may already be under way.
    """
    tipoffs = upcoming["game_id"].map(injuries.groupby("game_id")["tipoff"].min())
    tipoffs = tipoffs.fillna(upcoming["date"] + EARLIEST_TIPOFF)
    return (tipoffs > as_of) & (tipoffs <= as_of + pd.Timedelta(hours=hours))


def current_season(today: pd.Timestamp) -> str:
    return season_label(today.year if today.month >= 9 else today.year - 1)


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


def write_record(log: pd.DataFrame, games: pd.DataFrame, path: Path, now: datetime) -> None:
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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--first-season", type=int, default=2015)
    ap.add_argument("--cache", default="data/raw")
    ap.add_argument("--log", default="predictions/paper_log.csv")
    ap.add_argument(
        "--lock-hours", type=float, default=LOCK_HOURS, help="predict games this close to tip-off"
    )
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    now = datetime.now(EASTERN)
    today = pd.Timestamp(now.date())
    season = current_season(today)
    seasons = [season_label(y) for y in range(args.first_season, int(season[:4]) + 1)]
    for dataset in ("team_game_logs", "player_game_logs", "injury_report", "schedule", "possessions"):
        sources.download(dataset, season, args.cache, refresh=True)  # current season changes daily

    games = sources.load_games(seasons, args.cache)
    games = games[games["date"] < today]  # only games completed before today
    players = sources.load_player_games(seasons, args.cache)
    players = players[players["date"] < today]
    injuries = sources.load_injuries(seasons, args.cache)
    as_of = pd.Timestamp(now.replace(tzinfo=None))
    injuries = injuries[injuries["report_time"] <= as_of]

    schedule = sources.load_schedule(season, args.cache)
    window = schedule[(schedule["date"] >= today) & (schedule["date"] < today + pd.Timedelta(days=2))]
    upcoming = window[~window["played"]]
    upcoming = upcoming[due(upcoming, injuries, as_of, args.lock_hours)]

    log_path = Path(args.log)
    possessions = sources.load_possessions(seasons, args.cache)
    possessions = possessions[possessions["game_id"].isin(games["game_id"])]  # completed games only
    added = log_predictions(
        predict_upcoming(games, players, injuries, possessions, upcoming, as_of), log_path
    )
    print(
        f"Logged {len(added)} new predictions "
        f"({len(upcoming)} games tipping off within {args.lock_hours:g} hours)"
    )
    if log_path.exists():
        write_record(pd.read_csv(log_path, dtype={"game_id": str}), games, log_path.parent / "RECORD.md", now)
        print(f"Updated {log_path.parent / 'RECORD.md'}")


if __name__ == "__main__":
    main()
