"""The live website (docs/): the main page, one page per team, the players page and the JSON feed."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd

from nba_analyzer import api, casestudy, dashboard, playerpage, teampage
from nba_analyzer.live import grade


def write_team_pages(folder: Path, model, log: pd.DataFrame, results: pd.DataFrame, rankings, projections,
                     matchup: dict, now: datetime, odds: pd.DataFrame | None = None) -> None:  # fmt: skip
    """One page per team: Elo through the season, rotation, projection and the model's picks."""
    folder.mkdir(parents=True, exist_ok=True)
    graded = grade(log, results)
    pending = log[~log["game_id"].isin(graded["game_id"])]
    ranks = {}
    if rankings is not None:
        for i, r in enumerate(rankings.itertuples(index=False), start=1):
            ranks[r.team] = {"rank": i, "chance": r.chance}
    proj = {} if projections is None else projections.set_index("team").to_dict("index")
    history = model.history if model.history is not None else pd.DataFrame(columns=["team"])
    for team in sorted(matchup["teams"]):
        involved = lambda d, t=team: d[(d["home"] == t) | (d["away"] == t)]  # noqa: E731
        html = teampage.render_team(
            team,
            history[history["team"] == team],
            model.elo.rating(team),
            matchup["teams"][team]["players"],
            involved(graded),
            involved(pending),
            now,
            ranks.get(team),
            proj.get(team),
            None if odds is None else odds[odds["team"] == team],
        )
        (folder / f"{team}.html").write_text(html)


def write_site(page_path: Path, model, log: pd.DataFrame, results: pd.DataFrame, today_games: pd.DataFrame,
               tipoffs: dict, now: datetime, rankings, market, projections, reasons, matchup,
               odds_history: pd.DataFrame | None) -> None:  # fmt: skip
    """Write every page and feed of the live site in the folder of page_path (docs/)."""
    site = Path(page_path).parent
    site.mkdir(parents=True, exist_ok=True)
    pages = dashboard.render_pages(
        log, results, today_games, tipoffs, now, rankings, market, projections, reasons, matchup
    )
    pages["about.html"] = casestudy.render_case_study(log, results, now)
    for name, html in pages.items():
        (site / name).write_text(html)
    write_team_pages(site / "teams", model, log, results, rankings, projections, matchup, now, odds_history)
    (site / "players.html").write_text(playerpage.render_players(playerpage.player_table(model), now))
    (site / "api").mkdir(exist_ok=True)
    feeds = {"today.json": api.today_feed(log, today_games, tipoffs, market, reasons, now),
             "teams.json": api.teams_feed(rankings, projections, now)}  # fmt: skip
    for name, feed in feeds.items():
        text = json.dumps(feed, indent=1, default=str, ensure_ascii=False)
        (site / "api" / name).write_text(text + "\n", encoding="utf-8")
