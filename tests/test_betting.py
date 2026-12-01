"""Live betting odds (ESPN), the append-only market log, and the paper-bet rule."""

import pandas as pd
import pytest

from nba_analyzer.betting import EDGE, log_market, paper_bets
from nba_analyzer.espn import parse_scoreboard


def _event(home, away, home_ml, away_ml, line, state="pre", when="2026-12-02T00:00Z"):
    side = lambda odds, **extra: {"close": {"odds": odds, **extra}}  # noqa: E731
    return {
        "date": when,
        "competitions": [
            {
                "status": {"type": {"state": state}},
                "competitors": [
                    {"homeAway": "home", "team": {"abbreviation": home}},
                    {"homeAway": "away", "team": {"abbreviation": away}},
                ],
                "odds": [
                    {
                        "provider": {"name": "DraftKings"},
                        "moneyline": {"home": side(home_ml), "away": side(away_ml)},
                        "pointSpread": {"home": side("-110", line=line)},
                    }
                ],
            }
        ],
    }


def test_parse_scoreboard_reads_pre_game_lines_only():
    data = {
        "events": [
            _event("GS", "UTAH", "-180", "+151", "-4.5"),  # ESPN codes -> NBA codes
            _event("NY", "WSH", "EVEN", "-120", "+1.5"),
            _event("CLE", "IND", "-158", "+133", "-3.5", state="in"),  # under way: skipped
        ]
    }
    odds = parse_scoreboard(data)
    assert odds[["home", "away"]].values.tolist() == [["GSW", "UTA"], ["NYK", "WAS"]]
    assert odds["home_ml"].tolist() == [-180.0, 100.0]
    assert odds["home_spread"].tolist() == [4.5, -1.5]  # expected home margin
    gsw = odds.iloc[0]
    assert gsw["p_market"] == pytest.approx((180 / 280) / (180 / 280 + 100 / 251), abs=1e-4)
    assert gsw["tipoff"] == pd.Timestamp("2026-12-01 19:00")  # 00:00 UTC is 7 PM Eastern
    assert gsw["date"] == pd.Timestamp("2026-12-01")


def test_market_log_keeps_one_snapshot_per_game_and_kind(tmp_path):
    path = tmp_path / "market.csv"
    row = pd.DataFrame([{"game_id": "1", "provider": "DK", "home_ml": -150, "away_ml": 130,
                         "home_spread": 3.5, "p_market": 0.58}])  # fmt: skip
    assert len(log_market(row, "at_pick", path)) == 1
    assert log_market(row.assign(p_market=0.70), "at_pick", path).empty  # locked: never overwritten
    assert len(log_market(row.assign(p_market=0.61), "closing", path)) == 1
    log = pd.read_csv(path, dtype={"game_id": str}).set_index("kind")
    assert log.loc["at_pick", "p_market"] == 0.58 and log.loc["closing", "p_market"] == 0.61


def test_paper_bets_follow_the_rule():
    graded = pd.DataFrame(
        {
            "game_id": ["a", "b", "c"],
            "date": "2026-12-01",
            "home": ["H1", "H2", "H3"],
            "away": ["A1", "A2", "A3"],
            "p_home": [0.70, 0.40, 0.52],
            "home_win": [1, 1, 0],
        }
    )
    market = pd.DataFrame(
        {
            "game_id": ["a", "b", "c", "a", "b"],
            "kind": ["at_pick", "at_pick", "at_pick", "closing", "closing"],
            "p_market": [0.60, 0.50, 0.50, 0.64, 0.47],
            "home_ml": [-150, 100, -105, -170, 110],
            "away_ml": [130, -120, -115, 150, -130],
        }
    )
    bets = paper_bets(graded, market).set_index("game_id")
    assert list(bets.index) == ["a", "b"]  # c: a 2-point edge is below the 5-point rule
    assert EDGE == 0.05
    assert bets.loc["a", "team"] == "H1" and bets.loc["a", "won"]
    assert bets.loc["a", "profit"] == pytest.approx(100 / 150)  # won at -150
    assert bets.loc["b", "team"] == "A2" and not bets.loc["b", "won"]
    assert bets.loc["b", "profit"] == -1.0
    assert bets.loc["a", "beat_close"] == 1  # market moved toward H1 (0.60 -> 0.64)
    assert bets.loc["b", "beat_close"] == 1  # and toward A2 (home 0.50 -> 0.47)


def test_parse_finals_keeps_completed_games_only():
    from nba_analyzer.espn import parse_finals

    def event(name, completed, home_score, away_score, when="2026-12-01T03:30Z"):
        return {
            "date": when,
            "competitions": [
                {
                    "status": {"type": {"name": name, "completed": completed}},
                    "competitors": [
                        {"homeAway": "home", "team": {"abbreviation": "SAC"}, "score": home_score},
                        {"homeAway": "away", "team": {"abbreviation": "NO"}, "score": away_score},
                    ],
                }
            ],
        }

    data = {
        "events": [
            event("STATUS_FINAL", True, "118", "121"),
            event("STATUS_IN_PROGRESS", False, "60", "58"),
            event("STATUS_POSTPONED", True, "0", "0"),
        ]
    }
    finals = parse_finals(data)
    assert finals.values.tolist() == [[pd.Timestamp("2026-11-30"), "SAC", "NOP", 118, 121]]  # 10:30 PM ET
