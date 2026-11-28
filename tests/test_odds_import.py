import sqlite3

import pandas as pd
import pytest

from nba_analyzer.odds_import import read_odds_sqlite


def _make_db(path):
    con = sqlite3.connect(path)
    cols = "Date TEXT, Home TEXT, Away TEXT, ML_Home INT, ML_Away INT"
    # Broken-date copy of 2015-16 (as in the real file) and the good "_new" one.
    con.execute(f'create table "odds_2015-16" ({cols})')
    row = 'insert into "{}" values (?, ?, ?, ?, ?)'
    con.execute(row.format("odds_2015-16"), ("2015-16-0101", "Boston Celtics", "NY", -150, 130))
    con.execute(f'create table "odds_2015-16_new" ({cols})')
    con.executemany(
        row.format("odds_2015-16_new"),
        [
            ("2015-10-27", "Boston Celtics", "New York Knicks", -150, 130),
            ("2015-10-27", "Boston Celtics", "New York Knicks", -150, 130),  # duplicate row
            ("2015-10-28", "Charlotte Bobcats", "LA Clippers", 120, -140),
            ("2015-10-29", "Miami Heat", "Orlando Magic", 0, 0),  # no line: dropped
        ],
    )
    # Recent seasons are named without the prefix.
    con.execute(f'create table "2024-25" ({cols})')
    con.execute(row.format("2024-25"), ("2024-10-22", "Golden State", "Suns", -110, -110))
    con.commit()
    con.close()


def test_reads_the_clean_table_for_each_season(tmp_path):
    db = tmp_path / "OddsData.sqlite"
    _make_db(db)
    odds = read_odds_sqlite(db, ["2015-16", "2024-25"])
    assert list(odds.columns) == ["date", "home", "away", "home_ml", "away_ml", "home_spread"]
    assert odds["home_spread"].isna().all()  # these tables have no Spread column
    assert odds[["home", "away"]].values.tolist() == [["BOS", "NYK"], ["CHA", "LAC"], ["GSW", "PHX"]]
    assert odds["date"].dt.strftime("%Y-%m-%d").tolist() == ["2015-10-27", "2015-10-28", "2024-10-22"]


def test_missing_seasons_are_reported_not_fatal(tmp_path, capsys):
    db = tmp_path / "OddsData.sqlite"
    _make_db(db)
    odds = read_odds_sqlite(db, ["2015-16", "2019-20"])
    assert len(odds) == 2
    assert "2019-20" in capsys.readouterr().out
    with pytest.raises(ValueError):
        read_odds_sqlite(db, ["2019-20"])


def test_spread_sign_comes_from_the_moneyline(tmp_path):
    db = tmp_path / "OddsData.sqlite"
    con = sqlite3.connect(db)
    con.execute('create table "odds_2016-17_new" (Date TEXT, Home TEXT, Away TEXT, ML_Home, ML_Away, Spread)')
    con.executemany(
        'insert into "odds_2016-17_new" values (?, ?, ?, ?, ?, ?)',
        [
            ("2016-10-25", "BOS", "NYK", -250, 205, 6.5),  # home favourite: +6.5
            ("2016-10-26", "MIA", "ORL", 180, -210, 5.0),  # stored unsigned; home underdog: -5
            ("2016-10-27", "DAL", "HOU", -110, -110, 0.0),  # pick'em
            ("2016-10-28", "UTA", "DEN", -150, 130, 210.5),  # a total in the wrong column
            ("2016-10-29", "PHI", "CHI", 150, -170, "4.5"),  # stored as text
        ],
    )
    con.commit()
    con.close()
    odds = read_odds_sqlite(db, ["2016-17"])
    spreads = odds.set_index("home")["home_spread"]
    assert spreads["BOS"] == 6.5
    assert spreads["MIA"] == -5.0
    assert spreads["DAL"] == 0.0
    assert pd.isna(spreads["UTA"])
    assert spreads["PHI"] == -4.5
