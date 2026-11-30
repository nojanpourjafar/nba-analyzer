"""Evaluate the full model (Elo + player-based lineup strength) season by season.

Usage:  python scripts/evaluate.py [--odds data/odds.csv]

Needs data/games.csv, data/player_games.csv and data/injuries.csv (fetch_sdv.py); play-by-play
possessions are downloaded into data/raw/ on first use. Every season
from 2019-20 on is predicted by a model fitted only on earlier seasons, using only what was public
before tip-off (the last injury report at least an hour before the game). With --odds, the model
is compared with the betting market on the same games. Predictions are saved for the report.
"""

import argparse

import pandas as pd

from nba_analyzer import sources
from nba_analyzer.evaluate import accuracy, blend_walk_forward, brier, calibration_table, log_loss
from nba_analyzer.market import attach_market, load_odds
from nba_analyzer.model import predict_walk_forward, prepare


def scores(df: pd.DataFrame, columns: dict[str, str]) -> pd.DataFrame:
    y = df["home_win"].to_numpy()
    table = pd.DataFrame(
        {
            name: {
                "games": len(df),
                "accuracy": accuracy(df[col].to_numpy(), y),
                "brier": brier(df[col].to_numpy(), y),
                "log_loss": log_loss(df[col].to_numpy(), y),
            }
            for name, col in columns.items()
        }
    ).T
    table["games"] = table["games"].astype(int)
    return table


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", default="data")
    ap.add_argument("--odds", help="data/odds.csv (import_odds.py) to compare with the market")
    ap.add_argument("--out", default="data/model_predictions.csv")
    ap.add_argument("--cache", default="data/raw", help="where play-by-play files are cached")
    args = ap.parse_args()

    read = dict(dtype={"game_id": str})
    games = pd.read_csv(f"{args.data}/games.csv", parse_dates=["date"], **read)
    players = pd.read_csv(f"{args.data}/player_games.csv", parse_dates=["date"], **read)
    injuries = pd.read_csv(f"{args.data}/injuries.csv", parse_dates=["report_time", "tipoff"], **read)

    possessions = sources.load_possessions(sorted(games["season"].unique()), args.cache)
    results, weights = predict_walk_forward(prepare(games, players, injuries, possessions))
    if args.odds:
        results = attach_market(results, load_odds(args.odds))
    results.to_csv(args.out, index=False)
    predicted = results.dropna(subset=["p_model"])
    print(
        f"Predicted {len(predicted)} games ({predicted['season'].min()} .. {predicted['season'].max()}), "
        f"each by a model fitted only on earlier seasons. Saved to {args.out}\n"
    )

    columns = {"Elo only": "p_home", "Elo + lineups": "p_model"}
    if "p_market" in results:
        same = predicted.dropna(subset=["p_market"])
        print(f"On the {len(same)} games that also have market prices:")
        print(scores(same, {**columns, "Market": "p_market"}).to_string(float_format="%.4f"))
    print("\nAll predicted games:")
    print(scores(predicted, columns).to_string(float_format="%.4f"))

    print("\nLog loss by season (lower is better):")
    rows = []
    for season, sea in predicted.groupby("season"):
        y = sea["home_win"].to_numpy()
        row = {"season": season, "games": len(sea), "elo": log_loss(sea["p_home"].to_numpy(), y),
               "model": log_loss(sea["p_model"].to_numpy(), y)}  # fmt: skip
        priced = sea.dropna(subset=["p_market"]) if "p_market" in sea else sea.iloc[:0]
        if len(priced):
            row["market"] = log_loss(priced["p_market"].to_numpy(), priced["home_win"].to_numpy())
        rows.append(row)
    print(pd.DataFrame(rows).to_string(index=False, float_format="%.4f", na_rep="-"))

    print("\nCalibration of the model (predicted vs actual home-win rate):")
    print(calibration_table(predicted["p_model"].to_numpy(), predicted["home_win"].to_numpy()).to_string())
    latest = {k: float(v) for k, v in weights[max(weights)].items()}
    print(f"\nWeights fitted for {max(weights)}: {latest}")

    if "p_market" in results:
        blend = blend_walk_forward(predicted.dropna(subset=["p_market"]).assign(p_home=predicted["p_model"]))
        print(
            f"\nDoes the model add anything to the market? A market + model blend, fitted on past seasons, "
            f"beat the market in {(blend['gain'] > 0).sum()} of {len(blend)} seasons "
            f"(average gain {blend['gain'].mean():+.4f})."
        )


if __name__ == "__main__":
    main()
