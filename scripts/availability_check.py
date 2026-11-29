"""Do missing players explain what Elo (and the market) get wrong?

Usage:  python scripts/availability_check.py [--odds data/odds.csv]

Needs data/games.csv (fetch.py) and data/player_games.csv (fetch_players.py). For every game it
works out how many rotation minutes each team was without, then checks whether the side missing
more minutes did worse than Elo's spread expected, and, with --odds, than the market's spread.
"""

import argparse

import pandas as pd

from nba_analyzer.elo import run_elo
from nba_analyzer.evaluate import availability_effect
from nba_analyzer.features import add_availability
from nba_analyzer.market import attach_market, load_odds


def report(name: str, e: dict) -> None:
    print(f"\nAgainst {name} ({e['games']} games):")
    print(
        f"  each starter's worth of missing minutes (36) moves the result by "
        f"{e['per_starter']:+.2f} points (+/- {2 * e['se_per_starter']:.2f})"
    )
    print(e["table"].to_string())


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", default="data/games.csv")
    ap.add_argument("--players", default="data/player_games.csv")
    ap.add_argument("--odds", help="also check against the market's spread")
    ap.add_argument("--burn-in", type=int, default=1)
    args = ap.parse_args()

    games = pd.read_csv(args.games, parse_dates=["date"], dtype={"game_id": str})
    players = pd.read_csv(args.players, parse_dates=["date"], dtype={"game_id": str})
    results, _ = run_elo(games)
    results = add_availability(results, players)
    if args.odds:
        results = attach_market(results, load_odds(args.odds))
    seasons = sorted(results["season"].unique())
    scored = results[results["season"].isin(seasons[args.burn_in :])]

    covered = scored["home_missing"].notna().mean()
    both = pd.concat([scored["home_missing"], scored["away_missing"]]).dropna()
    print(
        f"Player data for {covered:.1%} of games; a team is missing {both.mean():.1f} "
        f"expected minutes on average (median {both.median():.1f})"
    )
    report("Elo's spread", availability_effect(scored))
    if "market_spread" in scored:
        report("the market's spread", availability_effect(scored, "market_spread"))
    print("\nNegative numbers: the side missing more minutes did worse than that spread expected.")
    print("Clearly negative against Elo but near zero against the market = the market already prices it.")


if __name__ == "__main__":
    main()
