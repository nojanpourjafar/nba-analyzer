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

from nba_analyzer.paper_trading import LOCK_HOURS, run


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--first-season", type=int, default=2015)
    ap.add_argument("--cache", default="data/raw")
    ap.add_argument("--log", default="predictions/paper_log.csv")
    ap.add_argument("--page", default="docs/index.html", help="live page for GitHub Pages")
    ap.add_argument(
        "--lock-hours", type=float, default=LOCK_HOURS, help="predict games this close to tip-off"
    )
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    run(cache=args.cache, log_path=args.log, page_path=args.page, lock_hours=args.lock_hours,
        first_season=args.first_season)  # fmt: skip


if __name__ == "__main__":
    main()
