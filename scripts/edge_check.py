"""Can the model (plus missing players) beat the betting market? Checked season by season.

Usage:  python scripts/edge_check.py --odds data/odds.csv --players data/player_games.csv

1. Blend: fit market + model (+ missing-minutes gap) on past seasons, score the next season.
   If the blend keeps beating the market alone, the model knows something the price doesn't.
2. Spread bets: back the side missing fewer minutes whenever the gap is large, and compare
   the win rate with the 52.4% needed to break even at -110.

Caveat: missing minutes come from box scores, so they include late scratches the closing line
may not have known about. A small edge here could be that rather than a market mistake.
"""

import argparse

from nba_analyzer.elo import EloModel, run_elo
from nba_analyzer.evaluate import SPREAD_BREAKEVEN, ats_record, blend_walk_forward
from nba_analyzer.market import attach_market, load_odds
from nba_analyzer.tune import load_games


def show_blend(title, table):
    print(f"\n{title}")
    print(table.to_string(index=False, float_format=lambda v: f"{v:.4f}"))
    wins = int((table["gain"] > 0).sum())
    print(f"  -> beat the market in {wins} of {len(table)} seasons; average gain {table['gain'].mean():+.4f}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", default="data/games.csv")
    ap.add_argument("--odds", default="data/odds.csv")
    ap.add_argument("--players", help="data/player_games.csv (adds the missing-players checks)")
    ap.add_argument("--missing-penalty", type=float, default=1.0, help="used when --players is given")
    ap.add_argument("--home-adv", type=float, default=40.0, help="what walk-forward chose lately")
    args = ap.parse_args()

    games = load_games(args.games, args.players)
    penalty = args.missing_penalty if args.players else 0.0
    results, _ = run_elo(games, EloModel(home_adv=args.home_adv, missing_penalty=penalty))
    results = attach_market(results, load_odds(args.odds))
    results = results[results["season"] != sorted(results["season"].unique())[0]]  # Elo warm-up
    priced = int(results["p_market"].notna().sum())
    print(f"{priced} games with market prices; Elo home_adv {args.home_adv:g}, missing_penalty {penalty:g}")

    show_blend(
        "1a. Market + model (season by season, fitted on earlier seasons only):",
        blend_walk_forward(results, extra=("model",)),
    )
    if args.players:
        show_blend(
            "1b. Market + model + missing-minutes gap:",
            blend_walk_forward(results, extra=("model", "missing")),
        )

    if args.players and "market_spread" in results:
        gap = results["home_missing"] - results["away_missing"]
        print(f"\n2. Back the side missing fewer minutes vs the spread (break-even {SPREAD_BREAKEVEN:.1%}):")
        for threshold in (20, 30, 45):
            r = ats_record(results, gap.abs() >= threshold, gap < 0)
            print(
                f"   gap >= {threshold} min: {r['won']}/{r['bets']} won ({r['win_rate']:.1%}), "
                f"{r['z_vs_breakeven']:+.1f} standard errors from break-even"
            )
    print(
        "\nAn edge worth chasing shows up as a blend that wins most seasons AND bets clearly above "
        "break-even (+2 standard errors or more). Remember the late-scratch caveat above."
    )


if __name__ == "__main__":
    main()
