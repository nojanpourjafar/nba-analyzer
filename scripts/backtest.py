"""Run the Elo model over data/games.csv and report how good its probabilities are.

Usage:  python scripts/backtest.py [--burn-in 1] [--odds data/odds.csv]
The first --burn-in seasons are used only to warm up ratings and are left out of the scores.
With --odds, the model is also scored against the market on the games that have a price.
"""

import argparse

from nba_analyzer.elo import EloModel, run_elo
from nba_analyzer.evaluate import (
    SPREAD_BREAKEVEN,
    against_the_spread,
    calibration_table,
    compare_to_market,
    margin_errors,
    spread_errors,
    summarize,
)
from nba_analyzer.market import attach_market, load_odds
from nba_analyzer.tune import load_games


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default="data/games.csv")
    ap.add_argument("--burn-in", type=int, default=1)
    d = EloModel()  # defaults come from the model, so they can't drift apart
    ap.add_argument("--k", type=float, default=d.k)
    ap.add_argument("--home-adv", type=float, default=d.home_adv)
    ap.add_argument("--carryover", type=float, default=d.carryover)
    ap.add_argument("--home-k", type=float, default=d.home_k, help="home-edge learning rate (0 = fixed)")
    ap.add_argument("--b2b-penalty", type=float, default=d.b2b_penalty, help="Elo off on a back-to-back")
    ap.add_argument("--travel-penalty", type=float, default=d.travel_penalty, help="Elo per 1,000 extra mi")
    ap.add_argument("--missing-penalty", type=float, default=d.missing_penalty, help="Elo per missing minute")
    ap.add_argument("--players", help="data/player_games.csv, needed for --missing-penalty")
    ap.add_argument("--odds", help="odds CSV (date, home, away, home_ml, away_ml) to compare against")
    ap.add_argument("--out", default="data/predictions.csv")
    args = ap.parse_args()

    if args.missing_penalty and not args.players:
        ap.error("--missing-penalty needs --players data/player_games.csv")
    games = load_games(args.games, args.players)
    seasons = sorted(games["season"].unique())
    if not 0 <= args.burn_in < len(seasons):
        ap.error(f"--burn-in must be between 0 and {len(seasons) - 1} (data has {len(seasons)} seasons)")

    model = EloModel(
        k=args.k,
        home_adv=args.home_adv,
        carryover=args.carryover,
        home_k=args.home_k,
        b2b_penalty=args.b2b_penalty,
        travel_penalty=args.travel_penalty,
        missing_penalty=args.missing_penalty,
    )
    results, model = run_elo(games, model)
    if args.odds:
        results = attach_market(results, load_odds(args.odds))
    results.to_csv(args.out, index=False)

    scored = results[results["season"].isin(seasons[args.burn_in :])]

    print(f"Scored seasons: {seasons[args.burn_in]} .. {seasons[-1]}\n")
    for name, value in summarize(scored).items():
        print(f"  {name:<18} {value:.4f}" if isinstance(value, float) else f"  {name:<18} {value}")
    print("\nPredicted margin, in points (lower is better):")
    for name, value in margin_errors(scored).items():
        print(f"  {name:<20} {value:.2f}")
    print("\nCalibration (predicted vs actual home-win rate):")
    print(calibration_table(scored["p_home"].to_numpy(), scored["home_win"].to_numpy()).to_string())
    if args.odds:
        priced = int(scored["p_market"].notna().sum())
        print(f"\nModel vs market ({priced} of {len(scored)} scored games have odds):")
        if priced:
            print(compare_to_market(scored).to_string(float_format="%.4f"))
        if "market_spread" in scored and scored["market_spread"].notna().any():
            e = spread_errors(scored)
            print(
                f"\nPoint spread vs actual margin ({e['games']} games): model misses by "
                f"{e['model_mae']:.2f} points, market by {e['market_mae']:.2f}"
            )
            print(f"Betting the model's side against the line (break-even {SPREAD_BREAKEVEN:.1%}):")
            ats = against_the_spread(scored)
            for r in ats.itertuples():
                print(f"  disagree by >= {r.edge} pts: {r.won}/{r.bets} won ({r.win_rate:.1%})")
    if args.home_k:
        print(f"\nLearned home advantage now: {model.home_adv:.0f} Elo points (started at {args.home_adv:g})")
    print("\nTop 5 current ratings:")
    for team, r in sorted(model.ratings.items(), key=lambda kv: -kv[1])[:5]:
        print(f"  {team}  {r:.0f}")


if __name__ == "__main__":
    main()
