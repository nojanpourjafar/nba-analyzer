"""Reading the NBA's official injury report PDFs (as text, so no network is needed)."""

import pandas as pd

from nba_analyzer.official import _key, parse_report, to_injuries

# Text as pdfplumber extracts it from a real report: spaces inside names and team names are
# lost, reasons wrap onto extra lines, and date / time / game / team print only when they change.
PAGES = [
    """Injury Report: 11/30/26 06:30 PM
GameDate GameTime Matchup Team PlayerName CurrentStatus Reason
11/30/2026 07:00(ET) DEN@DET DenverNuggets Braun,Christian Out Injury/Illness-Illness
DeRozan,DeMar Out Injury/Illness-LowBackSpasms
Injury/Illness-LeftKneeInjury
Gordon,Aaron Out
Management
DetroitPistons Cunningham,Cade Questionable Injury/Illness-RightKnee
Page1of2""",
    """PorterJr.,Kevin Probable Injury/Illness-Rest
07:30(ET) OKC@BKN OklahomaCityThunder NOTYETSUBMITTED
BrooklynNets NOTYETSUBMITTED
12/01/2026 07:00(ET) WAS@CHA CharlotteHornets Schröder,Dennis Doubtful Injury/Illness-Ankle
Page2of2""",
]


def test_parse_report_carries_game_and_team_down_and_across_pages():
    players, games = parse_report(PAGES)
    assert (players["report_time"] == pd.Timestamp("2026-11-30 18:30")).all()
    got = list(zip(players["team"], players["player"], players["status"], strict=True))
    assert got == [
        ("DEN", "Braun,Christian", "Out"),
        ("DEN", "DeRozan,DeMar", "Out"),
        ("DEN", "Gordon,Aaron", "Out"),
        ("DET", "Cunningham,Cade", "Questionable"),
        ("DET", "PorterJr.,Kevin", "Probable"),  # continues the Pistons list onto page 2
        ("CHA", "Schröder,Dennis", "Doubtful"),
    ]
    assert players.iloc[0]["tipoff"] == pd.Timestamp("2026-11-30 19:00")
    assert players.iloc[-1]["tipoff"] == pd.Timestamp("2026-12-01 19:00")
    # A game whose teams haven't submitted a list still gives its tip-off time.
    okc = games[(games["away"] == "OKC") & (games["home"] == "BKN")].iloc[0]
    assert okc["tipoff"] == pd.Timestamp("2026-11-30 19:30")


def test_names_match_across_formats():
    assert _key("PorterJr.,Kevin") == _key("Kevin Porter Jr.") == "kevinporterjr"
    assert _key("Schröder,Dennis") == _key("Dennis Schroder")


def test_to_injuries_matches_games_and_players():
    players, _ = parse_report(PAGES)
    schedule = pd.DataFrame(
        {
            "game_id": ["g1", "g2"],
            "season": "2026-27",
            "date": pd.to_datetime(["2026-11-30", "2026-12-01"]),
            "home": ["DET", "CHA"],
            "away": ["DEN", "WAS"],
        }
    )
    logs = pd.DataFrame(
        {
            "date": pd.to_datetime(["2026-11-01"] * 3),
            "team": ["DEN", "DET", "CHA"],
            "player_id": [1, 2, 3],
            "player": ["Christian Braun", "Kevin Porter Jr.", "Dennis Schröder"],
        }
    )
    rows = to_injuries(players, schedule, logs)
    got = list(zip(rows["game_id"], rows["player_id"], rows["status"], strict=True))
    # Players who never played an NBA game (no rating) are dropped.
    assert got == [("g1", 1, "Out"), ("g1", 2, "Probable"), ("g2", 3, "Doubtful")]
