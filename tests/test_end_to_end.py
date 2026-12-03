"""The whole hourly job, end to end, on small made-up data and with no network.

Two seasons for four teams (one long past, for the box-score weights, and the current one), with
game logs, player logs, possessions, injury reports, a schedule and betting odds. Three runs:
before tonight's games (both are predicted and every file is written), the same moment again
(nothing changes: the logs are append-only), and the next morning with final scores (graded).
"""

import json
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from nba_analyzer import espn, official, paper_trading
from nba_analyzer.players import BOX_STATS

TEAMS = ["BOS", "NYK", "DEN", "LAL"]
STRENGTH = {"BOS": 4.0, "NYK": 1.0, "DEN": 0.0, "LAL": -3.0}
TODAY = pd.Timestamp("2026-11-12")
EASTERN = ZoneInfo("America/New_York")


def _season(rng, season, start, days, rows, gid):
    for d in range(days):
        date = pd.Timestamp(start) + pd.Timedelta(days=d)
        pairs = [("BOS", "NYK"), ("DEN", "LAL")] if d % 2 == 0 else [("NYK", "DEN"), ("LAL", "BOS")]
        if d % 4 >= 2:
            pairs = [(a, h) for h, a in pairs]
        for home, away in pairs:
            gid += 1
            game_id = f"002{gid:07d}"
            rows["schedule"].append((game_id, season, date, home, away))
            if date >= TODAY:
                continue  # not played yet
            margin = STRENGTH[home] - STRENGTH[away] + 2 + rng.normal(0, 8)
            home_pts = round(110 + margin / 2)
            away_pts = round(110 - margin / 2)
            home_pts += home_pts == away_pts
            rows["games"].append((game_id, season, date, home, away, home_pts, away_pts, 0))
            lineups = {}
            for team, sign in ((home, 1), (away, -1)):
                ids = [1000 * (TEAMS.index(team) + 1) + k for k in range(5)]
                lineups[team] = ids
                for k, pid in enumerate(ids):
                    box = {s: int(rng.integers(0, 6)) for s in BOX_STATS}
                    box["pts"] = int(rng.integers(5, 30))
                    rows["players"].append(
                        {
                            "game_id": game_id,
                            "season": season,
                            "date": date,
                            "team": team,
                            "player_id": pid,
                            "player": f"{team} Player {k + 1}",
                            "minutes": [36, 32, 30, 26, 20][k],
                            "plus_minus": int(sign * (home_pts - away_pts) / 2),
                            **box,
                        }
                    )
            for i in range(40):
                off, dfn = (home, away) if i % 2 == 0 else (away, home)
                p_score = 0.5 + 0.02 * (STRENGTH[off] - STRENGTH[dfn])
                points = int(rng.random() < p_score) * int(rng.choice([2, 3]))
                rows["possessions"].append(
                    {
                        "game_id": game_id,
                        "points": points,
                        **{f"off_player_{j + 1}": lineups[off][j] for j in range(5)},
                        **{f"def_player_{j + 1}": lineups[dfn][j] for j in range(5)},
                    }
                )
    return gid


def _inputs():
    rng = np.random.default_rng(7)
    rows = {"games": [], "players": [], "possessions": [], "schedule": []}
    gid = _season(rng, "2017-18", "2017-10-20", 24, rows, 0)
    _season(rng, "2026-27", "2026-10-22", 22, rows, gid)  # runs through TODAY: two games tonight
    games = pd.DataFrame(
        rows["games"],
        columns=["game_id", "season", "date", "home", "away", "home_pts", "away_pts", "neutral"],
    )
    schedule = pd.DataFrame(rows["schedule"], columns=["game_id", "season", "date", "home", "away"])
    schedule = schedule[schedule["season"] == "2026-27"].assign(played=lambda d: d["date"] < TODAY)
    injuries = []
    for g in schedule.itertuples(index=False):  # one report per game, 5 PM, for a 7 PM tip-off
        listed = 1000 * (TEAMS.index(g.home) + 1)  # the home team's top player
        injuries.append(
            (
                g.game_id,
                g.season,
                g.date + pd.Timedelta(hours=17),
                g.date + pd.Timedelta(hours=19),
                g.home,
                listed,
                f"{g.home} Player 1",
                "Out",
                "Injury",
            )
        )
    injuries = pd.DataFrame(
        injuries,
        columns=[
            "game_id",
            "season",
            "report_time",
            "tipoff",
            "team",
            "player_id",
            "player",
            "status",
            "reason",
        ],
    )
    return {
        "games": games,
        "players": pd.DataFrame(rows["players"]),
        "injuries": injuries,
        "schedule": schedule.reset_index(drop=True),
        "possessions": pd.DataFrame(rows["possessions"]),
    }


def _odds(day):
    tonight = [("NYK", "DEN", -150, 130), ("LAL", "BOS", 220, -270)] if day == TODAY.date() else []
    rows = []
    for home, away, home_ml, away_ml in tonight:
        p_home = (abs(home_ml) / (abs(home_ml) + 100)) / (
            (abs(home_ml) / (abs(home_ml) + 100)) + 100 / (away_ml + 100)
        )
        rows.append(
            {
                "date": TODAY,
                "home": home,
                "away": away,
                "tipoff": TODAY + pd.Timedelta(hours=19),
                "provider": "Test",
                "home_ml": float(home_ml),
                "away_ml": float(away_ml),
                "home_spread": 4.0,
                "p_market": round(p_home, 4),
            }
        )
    out = pd.DataFrame(rows, columns=espn.ODDS_COLUMNS)
    return out.astype({"date": "datetime64[ns]", "tipoff": "datetime64[ns]"})


def test_the_hourly_job_end_to_end(tmp_path, monkeypatch):
    inputs = _inputs()
    finals = {}  # day -> final scores ESPN would show
    monkeypatch.setattr(official, "fetch_report", lambda *a, **k: None)  # NBA site "down": daily data only
    monkeypatch.setattr(espn, "fetch_odds", _odds)
    monkeypatch.setattr(
        espn, "fetch_finals", lambda day: finals.get(day, pd.DataFrame(columns=espn.FINAL_COLUMNS))
    )
    log_path, page = tmp_path / "predictions" / "paper_log.csv", tmp_path / "docs" / "index.html"

    def run(now):
        return paper_trading.run(now=now, log_path=log_path, page_path=page, first_season=2017, inputs=inputs)

    # 1. 5:30 PM: both 7 PM games are within 3 hours of tip-off.
    first = run(datetime(2026, 11, 12, 17, 30, tzinfo=EASTERN))
    assert first["predicted"] == 2 and first["at_pick"] == 2
    picks = pd.read_csv(log_path, dtype={"game_id": str})
    assert len(picks) == 2 and picks["p_home"].between(0.01, 0.99).all()
    reasons = pd.read_csv(log_path.parent / "reasons.csv", dtype={"game_id": str})
    assert np.allclose(reasons.set_index("game_id")["p_home"], picks.set_index("game_id")["p_home"])
    # Tonight's report has the Knicks' top player out, and he adds value: the injury step costs them.
    knicks = reasons.set_index("game_id").loc[picks.set_index("home").loc["NYK", "game_id"]]
    assert knicks["p_home"] < knicks["p_rosters"]
    site = page.parent
    for path in (
        "index.html",
        "players.html",
        "teams/BOS.html",
        "teams/LAL.html",
        "api/today.json",
        "api/teams.json",
    ):
        assert (site / path).exists(), path
    today = json.loads((site / "api" / "today.json").read_text())
    assert [g["status"] for g in today["games"]] == ["predicted", "predicted"]
    assert today["games"][0]["p_home"]["market_at_pick"] is not None
    assert "Try a matchup" in (site / "matchup.html").read_text()
    assert "Season projections" in (site / "rankings.html").read_text()
    assert "Can public data beat the betting market?" in (site / "about.html").read_text()
    assert "Today," in page.read_text() and "team-grid" in (site / "teams.html").read_text()
    assert "How the live picks are doing" in (site / "record.html").read_text()
    assert (log_path.parent / "projections_log.csv").exists()
    snapshot = {p.name: p.read_text() for p in log_path.parent.glob("*.csv")}

    # 2. Same moment again: nothing new is locked or overwritten.
    again = run(datetime(2026, 11, 12, 17, 30, tzinfo=EASTERN))
    assert again["predicted"] == 0 and again["at_pick"] == 0
    assert {p.name: p.read_text() for p in log_path.parent.glob("*.csv")} == snapshot

    # 3. The next morning, with tonight's final scores from ESPN: both games are graded.
    finals[TODAY.date()] = pd.DataFrame(
        {
            "date": [TODAY, TODAY],
            "home": ["NYK", "LAL"],
            "away": ["DEN", "BOS"],
            "home_pts": [120, 101],
            "away_pts": [104, 108],
        }
    ).astype({"date": "datetime64[ns]"})
    morning = run(datetime(2026, 11, 13, 9, 0, tzinfo=EASTERN))
    assert morning["finals"] == 2
    record = (log_path.parent / "RECORD.md").read_text()
    assert "## So far" in record and "| 2 |" in record
    assert "Against the betting market" in record
