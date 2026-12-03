"""Build the time machine page (docs/timemachine.html) from the backtest predictions.

Usage:  python scripts/evaluate.py --odds data/odds.csv   # writes data/model_predictions.csv
        python scripts/build_timemachine.py

The page is static: re-run this after re-evaluating the model. The hourly job leaves it alone.
"""

import argparse
from pathlib import Path

import pandas as pd

from nba_analyzer.timemachine import render_time_machine


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--predictions", default="data/model_predictions.csv")
    ap.add_argument("--out", default="docs/timemachine.html")
    ap.add_argument("--start", default="2024-12-30", help="the night the page opens on")
    args = ap.parse_args()
    pred = pd.read_csv(args.predictions, dtype={"game_id": str}, parse_dates=["date"])
    html = render_time_machine(pred, args.start)
    Path(args.out).write_text(html, encoding="utf-8")
    print(f"Wrote {args.out} ({len(html) / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
