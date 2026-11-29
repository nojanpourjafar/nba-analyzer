"""Download every player's minutes in every regular-season game to data/player_games.csv.

Usage:  python scripts/fetch_players.py --start 2015 --end 2024

One request per season to stats.nba.com (about 26,000 rows each). Retries on its own if the
site is slow. Prints a check against data/games.csv when that file exists.
"""

import argparse
import logging
from pathlib import Path

import pandas as pd

from nba_analyzer.data import fetch_player_seasons, season_label


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=int, default=2015)
    ap.add_argument("--end", type=int, default=2024, help="start year of the last season (2024 = 2024-25)")
    ap.add_argument("--out", default="data/player_games.csv")
    ap.add_argument("--games", default="data/games.csv", help="checked for coverage if present")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    seasons = [season_label(y) for y in range(args.start, args.end + 1)]
    print(f"Fetching player game logs {seasons[0]} .. {seasons[-1]}", flush=True)
    players = fetch_player_seasons(seasons)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    players.to_csv(out, index=False)
    print(f"Saved {len(players)} player-games ({players['player_id'].nunique()} players) to {out}")

    if Path(args.games).exists():
        games = pd.read_csv(args.games, dtype={"game_id": str})
        games = games[games["season"].isin(seasons)]
        per_team = players.groupby(["game_id", "team"])["minutes"].sum()
        covered = games["game_id"].isin(players["game_id"]).mean()
        print(
            f"Check: {covered:.1%} of games in {args.games} have player data; "
            f"median team minutes per game {per_team.median():.0f} (240 = 5 players x 48 min)"
        )


if __name__ == "__main__":
    main()
