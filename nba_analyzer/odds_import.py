"""Import historical NBA moneylines from the OddsData.sqlite file of the public
kyleskom/NBA-Machine-Learning-Sports-Betting project into the odds CSV format.

The file has one table per season. Older seasons exist twice: "odds_2015-16" (dates are
broken, e.g. "2015-16-0101") and "odds_2015-16_new" (proper dates). Recent seasons are
named just "2023-24". For each season the table with the most usable rows is used.
Playoff games are included in the source; they simply won't match regular-season games.

Spreads: up to 2021-22 the source stores only the size of the spread, not who is favoured, so
the sign is taken from the moneylines (the shorter price is the favourite). Values over 25
points are other numbers in the wrong column and are dropped.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from nba_analyzer.market import ODDS_COLUMNS, OPTIONAL_ODDS_COLUMNS
from nba_analyzer.teams import normalize_teams

SOURCE_URL = "https://raw.githubusercontent.com/kyleskom/NBA-Machine-Learning-Sports-Betting/master/Data/OddsData.sqlite"


def _candidates(season: str) -> list[str]:
    return [f"odds_{season}_new", season, f"odds_{season}"]


def _read_table(con: sqlite3.Connection, table: str) -> pd.DataFrame | None:
    cols = {r[1] for r in con.execute(f'pragma table_info("{table}")')}
    if not {"Date", "Home", "Away", "ML_Home", "ML_Away"} <= cols:
        return None
    spread = "Spread" if "Spread" in cols else "NULL AS Spread"
    df = pd.read_sql_query(f'select Date, Home, Away, ML_Home, ML_Away, {spread} from "{table}"', con)
    df["Date"] = pd.to_datetime(df["Date"], format="%Y-%m-%d", errors="coerce")
    for col in ("ML_Home", "ML_Away", "Spread"):  # some rows hold text instead of numbers
        df[col] = pd.to_numeric(df[col], errors="coerce")
    size = df["Spread"].abs().where(df["Spread"].abs() <= 25)
    df["home_spread"] = size * np.sign(df["ML_Away"] - df["ML_Home"])
    usable = df["Date"].notna() & (df["ML_Home"].abs() >= 100) & (df["ML_Away"].abs() >= 100)
    return df[usable]


def read_odds_sqlite(path: str | Path, seasons: list[str]) -> pd.DataFrame:
    """Moneylines for the given seasons (e.g. ["2023-24"]) as date, home, away, home_ml, away_ml."""
    con = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)  # never modify it
    frames, missing = [], []
    try:
        for season in seasons:
            options = [df for t in _candidates(season) if (df := _read_table(con, t)) is not None]
            if not options or max(len(df) for df in options) == 0:
                missing.append(season)
                continue
            frames.append(max(options, key=len))
    finally:
        con.close()
    if missing:
        print(f"No usable odds for: {', '.join(missing)}")
    if not frames:
        raise ValueError("No usable odds found for any requested season")
    odds = pd.concat(frames, ignore_index=True).rename(
        columns={"Date": "date", "Home": "home", "Away": "away", "ML_Home": "home_ml", "ML_Away": "away_ml"}
    )
    odds["home"] = normalize_teams(odds["home"])
    odds["away"] = normalize_teams(odds["away"])
    odds = odds.drop_duplicates(["date", "home", "away"], keep="first")
    odds[["home_ml", "away_ml"]] = odds[["home_ml", "away_ml"]].astype(int)
    return odds[ODDS_COLUMNS + OPTIONAL_ODDS_COLUMNS].sort_values(["date", "home"]).reset_index(drop=True)
