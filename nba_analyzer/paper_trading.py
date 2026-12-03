"""Paper trading, one run of the hourly job: grade finished games, predict games about to tip off,
record the betting market's price, and rebuild the record and the live site.

run() does it all. Its inputs (game logs, player logs, injury reports, schedule, possessions) come
from sportsdataverse by default; tests pass their own. Live extras (the NBA's injury PDFs, ESPN's
odds and same-night scores) are fetched here and never stop the run when they fail.
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from nba_analyzer import espn, notify, official, season, sources
from nba_analyzer.betting import log_market
from nba_analyzer.data import season_label
from nba_analyzer.live import (
    LOCK_HOURS,
    fit_live_model,
    log_predictions,
    log_reasons,
    matchup_data,
    power_rankings,
    predict_upcoming,
)
from nba_analyzer.record import write_record
from nba_analyzer.season import log_projections
from nba_analyzer.site import write_site

log = logging.getLogger(__name__)
EASTERN = ZoneInfo("America/New_York")
EARLIEST_TIPOFF = pd.Timedelta(hours=12)  # noon ET: no regular-season game starts earlier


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


def current_season(today: pd.Timestamp) -> str:
    return season_label(today.year if today.month >= 9 else today.year - 1)


def load_inputs(
    seasons: list[str], current: str, cache: str, refresh: bool = True
) -> dict[str, pd.DataFrame]:
    """Every input from sportsdataverse, re-downloading the current season (it changes daily)."""
    if refresh:
        for dataset in ("team_game_logs", "player_game_logs", "injury_report", "schedule", "possessions"):
            sources.download(dataset, current, cache, refresh=True)
    return {
        "games": sources.load_games(seasons, cache),
        "players": sources.load_player_games(seasons, cache),
        "injuries": sources.load_injuries(seasons, cache),
        "schedule": sources.load_schedule(current, cache),
        "possessions": sources.load_possessions(seasons, cache),
    }


def run(
    now: datetime | None = None,
    cache: str = "data/raw",
    log_path: str | Path = "predictions/paper_log.csv",
    page_path: str | Path = "docs/index.html",
    lock_hours: float = LOCK_HOURS,
    first_season: int = 2015,
    inputs: dict[str, pd.DataFrame] | None = None,
) -> dict:
    """One run of the job. Returns counts of what it did (predictions, market snapshots, finals)."""
    now = now or datetime.now(EASTERN)
    today = pd.Timestamp(now.date())
    current = current_season(today)
    seasons = [season_label(y) for y in range(first_season, int(current[:4]) + 1)]
    inputs = inputs or load_inputs(seasons, current, cache)
    as_of = pd.Timestamp(now.replace(tzinfo=None))
    games = inputs["games"][inputs["games"]["date"] < today]  # only games completed before today
    players = inputs["players"][inputs["players"]["date"] < today]
    injuries = inputs["injuries"][inputs["injuries"]["report_time"] <= as_of]
    schedule = inputs["schedule"]
    window = schedule[(schedule["date"] >= today) & (schedule["date"] < today + pd.Timedelta(days=2))]
    upcoming = window[~window["played"]]
    tipoffs = injuries.groupby("game_id")["tipoff"].min()
    live, tipoffs = official_reports(as_of, schedule, players, tipoffs, lock_hours)
    injuries = pd.concat([injuries, live[injuries.columns]], ignore_index=True)
    odds = market_odds(today, schedule)
    espn_times = pd.to_datetime(odds.set_index("game_id")["tipoff"])
    tipoffs = pd.to_datetime(tipoffs).combine_first(espn_times)  # official times first
    upcoming = upcoming[due(upcoming, tipoffs, as_of, lock_hours)]

    log_path = Path(log_path)
    possessions = inputs["possessions"][inputs["possessions"]["game_id"].isin(games["game_id"])]
    model = fit_live_model(games, players, injuries, possessions, current)
    predictions = predict_upcoming(games, players, injuries, possessions, upcoming, as_of, model)
    added = log_predictions(predictions, log_path)
    new_ids = added["game_id"].astype(str)
    reasons_path = log_path.parent / "reasons.csv"
    log_reasons(predictions[predictions["game_id"].astype(str).isin(new_ids)], reasons_path)
    market_path = log_path.parent / "market_log.csv"
    at_pick = log_market(odds[odds["game_id"].isin(new_ids)], "at_pick", market_path)
    to_tip = odds["game_id"].map(tipoffs) - as_of
    closing = log_market(
        odds[(to_tip > pd.Timedelta(0)) & (to_tip <= pd.Timedelta(hours=1))], "closing", market_path
    )
    log.info(
        "Market: %d games with odds; logged %d at pick, %d closing", len(odds), len(at_pick), len(closing)
    )
    log.info(
        "Logged %d new predictions (%d games tipping off within %g hours)",
        len(added),
        len(upcoming),
        lock_hours,
    )
    finals = final_scores(today, schedule)
    results = with_finals(games, finals)  # for grading and standings only, never for the model
    log.info("Results: %d same-night finals not yet in the official data", len(results) - len(games))
    summary = {"predicted": len(added), "at_pick": len(at_pick), "closing": len(closing),
               "finals": len(results) - len(games), "added": added}  # fmt: skip
    if not log_path.exists():
        return summary
    log_now = pd.read_csv(log_path, dtype={"game_id": str})
    market = pd.read_csv(market_path, dtype={"game_id": str}) if market_path.exists() else None
    reasons = pd.read_csv(reasons_path, dtype={"game_id": str}) if reasons_path.exists() else None
    if len(added):
        summary["posted"] = notify.post_to_discord(notify.picks_message(added, reasons, market))
    write_record(log_now, results, log_path.parent / "RECORD.md", now, market)
    projections = project_season(model, results, schedule, today)
    history_path = log_path.parent / "projections_log.csv"
    if projections is not None:
        log_projections(projections, today, history_path)
    write_site(
        page_path, model, log_now, results, schedule[schedule["date"] == today], tipoffs.to_dict(), now,
        power_rankings(model, injuries, as_of), market, projections,
        reasons,
        matchup_data(model, injuries, as_of),
        pd.read_csv(history_path) if history_path.exists() else None,
        schedule,
    )  # fmt: skip
    log.info("Updated the record, %s, the players page, 30 team pages and the JSON feed", page_path)
    return summary
