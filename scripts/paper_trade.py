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
import json
import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from nba_analyzer import api, dashboard, espn, official, playerpage, season, sources, teampage
from nba_analyzer.betting import EDGE, log_market, paper_bets, with_market
from nba_analyzer.data import season_label
from nba_analyzer.evaluate import accuracy, brier, log_loss
from nba_analyzer.live import (
    fit_live_model,
    grade,
    log_predictions,
    log_reasons,
    matchup_data,
    power_rankings,
    predict_upcoming,
)
from nba_analyzer.season import log_projections

EASTERN = ZoneInfo("America/New_York")
log = logging.getLogger(__name__)


EARLIEST_TIPOFF = pd.Timedelta(hours=12)  # noon ET: no regular-season game starts earlier
LOCK_HOURS = 3.0  # predict a game once it is this close to tip-off


def due(
    upcoming: pd.DataFrame, tipoffs: pd.Series, as_of: pd.Timestamp, hours: float = LOCK_HOURS
) -> pd.Series:
    """Which upcoming games tip off after `as_of` but within `hours` of it (Eastern time).

    Predicting close to tip-off uses nearly the injury news the backtest uses (the last report an
    hour before the game); reports from a day earlier cost about 0.005 log loss. `tipoffs` maps
    game_id to tip-off time, from the injury reports. A game with no time yet is assumed to start
    at noon on its date, so a run never logs a game that may already be under way.
    """
    times = upcoming["game_id"].map(tipoffs).fillna(upcoming["date"] + EARLIEST_TIPOFF)
    return (times > as_of) & (times <= as_of + pd.Timedelta(hours=hours))


def official_reports(
    as_of: pd.Timestamp, schedule: pd.DataFrame, players: pd.DataFrame, tipoffs: pd.Series, hours: float
) -> tuple[pd.DataFrame, pd.Series]:
    """Injury rows from the NBA's own PDFs, and tip-off times updated from them.

    The newest report gives every game's tip-off. Each game about to be predicted also gets the
    newest report from at least an hour before its tip-off, the same rule the backtest uses.
    Failures (site down, a PDF that won't parse) fall back to the daily data with a warning.
    """
    rows, tipoffs = [], tipoffs.copy()
    try:
        pages = official.fetch_report(as_of.to_pydatetime())
        if pages is None:
            log.warning("No official injury report found; using the daily data only")
            return pd.DataFrame(columns=sources.INJURY_COLUMNS), tipoffs
        listed, games = official.parse_report(pages)
        rows.append(official.to_injuries(listed, schedule, players))
        times = games.merge(
            schedule.assign(date=schedule["date"].dt.normalize()), on=["date", "home", "away"]
        )
        tipoffs = pd.concat([tipoffs, times.set_index("game_id")["tipoff"]]).groupby(level=0).last()
        upcoming = schedule[~schedule["played"]]
        soon = upcoming[due(upcoming, tipoffs, as_of, hours)]
        cutoffs = {
            official._slot(min(as_of, t - pd.Timedelta(hours=1))) for t in soon["game_id"].map(tipoffs)
        }
        for cutoff in sorted(cutoffs - {official._slot(as_of)}):
            if (earlier := official.fetch_report(cutoff.to_pydatetime())) is not None:
                rows.append(official.to_injuries(official.parse_report(earlier)[0], schedule, players))
    except Exception as err:  # live data must never stop the job; the daily data is the fallback
        log.warning("Official injury report failed (%s); using the daily data only", err)
    out = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=sources.INJURY_COLUMNS)
    return out, tipoffs


def market_odds(today: pd.Timestamp, schedule: pd.DataFrame) -> pd.DataFrame:
    """Today's and tomorrow's pre-game odds from ESPN, matched to schedule game IDs.

    A failure leaves the market out of this run, nothing more.
    """
    empty = pd.DataFrame(columns=["game_id", *espn.ODDS_COLUMNS])
    frames = []
    for day in (today, today + pd.Timedelta(days=1)):
        try:
            frames.append(espn.fetch_odds(day.date()))
        except Exception as err:  # odds are an extra; they must never stop the predictions
            log.warning("Betting odds for %s unavailable (%s)", day.date(), err)
    frames = [f for f in frames if len(f)]
    if not frames:
        return empty
    try:
        odds = pd.concat(frames, ignore_index=True)
        odds["date"] = pd.to_datetime(odds["date"]).astype("datetime64[ns]")
        sched = schedule.assign(date=schedule["date"].dt.normalize().astype("datetime64[ns]"))
        return odds.merge(sched[["game_id", "date", "home", "away"]], on=["date", "home", "away"])
    except Exception as err:
        log.warning("Betting odds could not be matched to the schedule (%s)", err)
        return empty


def final_scores(today: pd.Timestamp, schedule: pd.DataFrame) -> pd.DataFrame:
    """Yesterday's and today's final scores from ESPN, matched to schedule game IDs.

    Used only to grade predictions and update standings the same night; the model learns from the
    official data, which arrives about a day later. Failures just mean no early results.
    """
    columns = ["game_id", "season", "home", "away", "home_pts", "away_pts"]
    frames = []
    for day in (today - pd.Timedelta(days=1), today):
        try:
            frames.append(espn.fetch_finals(day.date()))
        except Exception as err:
            log.warning("Final scores for %s unavailable (%s)", day.date(), err)
    frames = [f for f in frames if len(f)]
    if not frames:
        return pd.DataFrame(columns=columns)
    sched = schedule.assign(date=schedule["date"].dt.normalize().astype("datetime64[ns]"))
    finals = pd.concat(frames, ignore_index=True).merge(
        sched[["game_id", "season", "date", "home", "away"]], on=["date", "home", "away"]
    )
    return finals[columns]


def with_finals(games: pd.DataFrame, finals: pd.DataFrame) -> pd.DataFrame:
    """Official results plus same-night finals for games the official data doesn't have yet."""
    extra = finals[~finals["game_id"].isin(games["game_id"])]
    return pd.concat([games, extra], ignore_index=True) if len(extra) else games


def project_season(
    model, results: pd.DataFrame, schedule: pd.DataFrame, today: pd.Timestamp
) -> pd.DataFrame | None:
    """The rest of this season simulated from the model's current team strengths.

    `results` may include same-night finals: those games count as played.
    """
    try:
        played = results[results["season"] == model.season]
        played = played.assign(home_win=(played["home_pts"] > played["away_pts"]).astype(int))
        remaining = schedule[(schedule["date"] >= today) & ~schedule["game_id"].isin(played["game_id"])]
        strength, home_const = season.team_strengths(model)
        return season.simulate(strength, home_const, played, remaining)
    except Exception as err:  # an extra: never stop the predictions
        log.warning("Season projection failed (%s)", err)
        return None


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


def current_season(today: pd.Timestamp) -> str:
    return season_label(today.year if today.month >= 9 else today.year - 1)


def markdown(df: pd.DataFrame) -> str:
    """A plain markdown table (avoids a dependency on tabulate)."""
    cells = [list(map(str, df.columns)), *df.astype(str).values.tolist()]
    rows = ["| " + " | ".join(r) + " |" for r in cells]
    return "\n".join([rows[0], "|" + "---|" * len(df.columns), *rows[1:]])


def with_pick(df: pd.DataFrame) -> pd.DataFrame:
    home_fav = df["p_home"] >= 0.5
    return df.assign(
        pick=df["home"].where(home_fav, df["away"]),
        confidence=df["p_home"].where(home_fav, 1 - df["p_home"]).map("{:.0%}".format),
    )


def market_lines(graded: pd.DataFrame, market: pd.DataFrame) -> list[str]:
    """Record sections comparing the model with the betting market, and the paper bets."""
    both = with_market(graded, market)
    if both.empty:
        return []
    y = both["home_win"].to_numpy()
    rows = []
    for name, col, sub in (("Model", "p_home", both), ("Elo only", "p_elo", both),
                           ("Market when the pick was locked", "p_pick", both),
                           ("Market at close", "p_close", both.dropna(subset=["p_close"])),
                           ("Model, same games as the close", "p_home", both.dropna(subset=["p_close"])),
                           ):  # fmt: skip
        if len(sub):
            ys = sub["home_win"].to_numpy() if sub is not both else y
            p = sub[col].to_numpy()
            rows.append({"": name, "games": len(sub), "accuracy": f"{accuracy(p, ys):.1%}",
                         "log loss": f"{log_loss(p, ys):.4f}"})  # fmt: skip
    lines = ["## Against the betting market", "",
             "DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.", "",
             markdown(pd.DataFrame(rows)), ""]  # fmt: skip
    bets = paper_bets(graded, market)
    rule = (
        f"Paper bets: 1 unit wherever the model's chance beats the market's by {EDGE:.0%} or more, at the "
        "line when the pick was locked. The backtest found no edge, so expect a slow loss."
    )
    if bets.empty:
        return [*lines, rule, ""]
    won = int(bets["won"].sum())
    closed = bets.dropna(subset=["beat_close"])
    beat = f"{int(closed['beat_close'].sum())} of {len(closed)}" if len(closed) else "-"
    lines += [rule, "", markdown(pd.DataFrame([{
        "bets": len(bets), "won-lost": f"{won}-{len(bets) - won}", "units": f"{bets['profit'].sum():+.2f}",
        "return": f"{bets['profit'].sum() / len(bets):+.1%}",
        "beat the closing line": beat,
    }])), ""]  # fmt: skip
    return lines


def write_record(
    log: pd.DataFrame, games: pd.DataFrame, path: Path, now: datetime, market: pd.DataFrame | None = None
) -> None:
    graded = grade(log, games)
    lines = [
        "# Paper-trading record",
        "",
        f"Updated {now:%Y-%m-%d %H:%M} ET. Each game is predicted in the {LOCK_HOURS:g} hours before "
        "tip-off, with the latest injury report, and committed to this repository before it starts; the "
        "commit history is the timestamp.",
        "",
    ]
    if len(graded):
        y = graded["home_win"].to_numpy()
        summary = []
        for name, col in (("Model (Elo + lineups)", "p_home"), ("Elo only", "p_elo")):
            p = graded[col].to_numpy()
            summary.append({"model": name, "games": len(graded), "accuracy": f"{accuracy(p, y):.1%}",
                            "log loss": f"{log_loss(p, y):.4f}", "Brier": f"{brier(p, y):.4f}"})  # fmt: skip
        recent = with_pick(graded.sort_values(["date", "game_id"]).tail(15))
        recent["score"] = recent["home_pts"].astype(str) + "-" + recent["away_pts"].astype(str)
        recent["correct"] = ((recent["p_home"] >= 0.5) == (recent["home_win"] == 1)).map(
            {True: "yes", False: "no"}
        )
        columns = ["date", "home", "away", "pick", "confidence", "score", "correct"]
        lines += ["## So far", "", markdown(pd.DataFrame(summary)), ""]
        if market is not None:
            lines += market_lines(graded, market)
        lines += ["## Latest results", "", markdown(recent[columns]), ""]
    pending = log[~log["game_id"].astype(str).isin(graded["game_id"])].sort_values(["date", "game_id"])
    if len(pending):
        lines += [
            "## Upcoming",
            "",
            markdown(with_pick(pending)[["date", "home", "away", "pick", "confidence"]]),
            "",
        ]
    path.write_text("\n".join(lines))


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

    now = datetime.now(EASTERN)
    today = pd.Timestamp(now.date())
    season = current_season(today)
    seasons = [season_label(y) for y in range(args.first_season, int(season[:4]) + 1)]
    for dataset in ("team_game_logs", "player_game_logs", "injury_report", "schedule", "possessions"):
        sources.download(dataset, season, args.cache, refresh=True)  # current season changes daily

    games = sources.load_games(seasons, args.cache)
    games = games[games["date"] < today]  # only games completed before today
    players = sources.load_player_games(seasons, args.cache)
    players = players[players["date"] < today]
    injuries = sources.load_injuries(seasons, args.cache)
    as_of = pd.Timestamp(now.replace(tzinfo=None))
    injuries = injuries[injuries["report_time"] <= as_of]

    schedule = sources.load_schedule(season, args.cache)
    window = schedule[(schedule["date"] >= today) & (schedule["date"] < today + pd.Timedelta(days=2))]
    upcoming = window[~window["played"]]
    tipoffs = injuries.groupby("game_id")["tipoff"].min()
    live, tipoffs = official_reports(as_of, schedule, players, tipoffs, args.lock_hours)
    injuries = pd.concat([injuries, live[injuries.columns]], ignore_index=True)
    odds = market_odds(today, schedule)
    tipoffs = tipoffs.combine_first(odds.set_index("game_id")["tipoff"])  # official times first
    upcoming = upcoming[due(upcoming, tipoffs, as_of, args.lock_hours)]

    log_path = Path(args.log)
    possessions = sources.load_possessions(seasons, args.cache)
    possessions = possessions[possessions["game_id"].isin(games["game_id"])]  # completed games only
    model = fit_live_model(games, players, injuries, possessions, season)
    predictions = predict_upcoming(games, players, injuries, possessions, upcoming, as_of, model)
    added = log_predictions(predictions, log_path)
    reasons_path = log_path.parent / "reasons.csv"
    log_reasons(
        predictions[predictions["game_id"].astype(str).isin(added["game_id"].astype(str))], reasons_path
    )
    market_path = log_path.parent / "market_log.csv"
    at_pick = log_market(odds[odds["game_id"].isin(added["game_id"].astype(str))], "at_pick", market_path)
    to_tip = odds["game_id"].map(tipoffs) - as_of
    closing = log_market(
        odds[(to_tip > pd.Timedelta(0)) & (to_tip <= pd.Timedelta(hours=1))], "closing", market_path
    )
    print(f"Market: {len(odds)} games with odds; logged {len(at_pick)} at pick, {len(closing)} closing")
    market = pd.read_csv(market_path, dtype={"game_id": str}) if market_path.exists() else None
    print(
        f"Logged {len(added)} new predictions "
        f"({len(upcoming)} games tipping off within {args.lock_hours:g} hours)"
    )
    finals = final_scores(today, schedule)
    results = with_finals(games, finals)  # for grading and standings only, never for the model
    print(f"Results: {len(results) - len(games)} same-night finals not yet in the official data")
    if log_path.exists():
        log_now = pd.read_csv(log_path, dtype={"game_id": str})
        write_record(log_now, results, log_path.parent / "RECORD.md", now, market)
        print(f"Updated {log_path.parent / 'RECORD.md'}")
        rankings = power_rankings(model, injuries, as_of)
        projections = project_season(model, results, schedule, today)
        reasons = pd.read_csv(reasons_path, dtype={"game_id": str}) if reasons_path.exists() else None
        matchup = matchup_data(model, injuries, as_of)
        today_games = schedule[schedule["date"] == today]
        page = dashboard.render(log_now, results, today_games, tipoffs.to_dict(), now, rankings, market,
                                projections, reasons, matchup)  # fmt: skip
        site = Path(args.page).parent
        site.mkdir(parents=True, exist_ok=True)
        Path(args.page).write_text(page)
        history_path = log_path.parent / "projections_log.csv"
        if projections is not None:
            log_projections(projections, today, history_path)
        odds = pd.read_csv(history_path) if history_path.exists() else None
        write_team_pages(site / "teams", model, log_now, results, rankings, projections, matchup, now, odds)
        (site / "players.html").write_text(playerpage.render_players(playerpage.player_table(model), now))
        (site / "api").mkdir(exist_ok=True)
        feeds = {"today.json": api.today_feed(log_now, today_games, tipoffs.to_dict(), market, reasons, now),
                 "teams.json": api.teams_feed(rankings, projections, now)}  # fmt: skip
        for name, feed in feeds.items():
            text = json.dumps(feed, indent=1, default=str, ensure_ascii=False)
            (site / "api" / name).write_text(text + "\n", encoding="utf-8")
        print(f"Updated {args.page}, the players page, 30 team pages and the JSON feed")


if __name__ == "__main__":
    main()
