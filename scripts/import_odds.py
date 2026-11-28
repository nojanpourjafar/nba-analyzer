"""Build data/odds.csv from public historical NBA moneylines.

Usage:  python scripts/import_odds.py --start 2015 --end 2024

Downloads OddsData.sqlite (about 5 MB) from the public kyleskom/NBA-Machine-Learning-Sports-Betting
project into data/ the first time, then writes data/odds.csv for backtest.py --odds.
"""

import argparse
import urllib.request
from pathlib import Path

from nba_analyzer.data import season_label
from nba_analyzer.odds_import import SOURCE_URL, read_odds_sqlite


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=int, default=2015)
    ap.add_argument("--end", type=int, default=2024, help="start year of the last season (2024 = 2024-25)")
    ap.add_argument("--sqlite", default="data/OddsData.sqlite", help="downloaded here if missing")
    ap.add_argument("--out", default="data/odds.csv")
    args = ap.parse_args()

    db = Path(args.sqlite)
    if not db.exists():
        db.parent.mkdir(parents=True, exist_ok=True)
        print(f"Downloading {SOURCE_URL} ...")
        urllib.request.urlretrieve(SOURCE_URL, db)

    seasons = [season_label(y) for y in range(args.start, args.end + 1)]
    odds = read_odds_sqlite(db, seasons)
    odds.to_csv(args.out, index=False)
    print(f"Saved {len(odds)} games with moneylines ({seasons[0]} .. {seasons[-1]}) to {args.out}")


if __name__ == "__main__":
    main()
