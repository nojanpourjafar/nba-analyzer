"""Download games, player game logs and injury reports from sportsdataverse (no stats.nba.com).

Usage:  python scripts/fetch_sdv.py --start 2015 --end 2026

Writes data/games.csv, data/player_games.csv and data/injuries.csv in the same formats as
fetch.py / fetch_players.py, so every other script works unchanged. Raw files are cached in
data/raw/. Data: sportsdataverse-data (https://github.com/sportsdataverse/sportsdataverse-data),
CC BY 4.0. The current season's files grow during the season; delete its data/raw/ files to
re-download them.
"""

import argparse
import logging
from pathlib import Path

from nba_analyzer import sources
from nba_analyzer.data import season_label


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=int, default=2015)
    ap.add_argument("--end", type=int, default=2026, help="start year of the last season (2026 = 2026-27)")
    ap.add_argument("--out-dir", default="data")
    ap.add_argument("--cache", default="data/raw")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    seasons = [season_label(y) for y in range(args.start, args.end + 1)]
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    print(f"Seasons {seasons[0]} .. {seasons[-1]}", flush=True)

    games = sources.load_games(seasons, args.cache)
    games.to_csv(out / "games.csv", index=False)
    print(f"games.csv: {len(games)} games ({int(games['neutral'].sum())} at neutral sites)", flush=True)

    players = sources.load_player_games(seasons, args.cache)
    players.to_csv(out / "player_games.csv", index=False)
    covered = games["game_id"].isin(players["game_id"]).mean()
    print(f"player_games.csv: {len(players)} player-games, covering {covered:.1%} of games", flush=True)

    injuries = sources.load_injuries(seasons, args.cache)
    injuries.to_csv(out / "injuries.csv", index=False)
    if len(injuries):
        print(
            f"injuries.csv: {len(injuries)} report rows for {injuries['game_id'].nunique()} games "
            f"({injuries['season'].min()} .. {injuries['season'].max()}; reports start in 2018-19)"
        )


if __name__ == "__main__":
    main()
