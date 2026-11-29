"""Fetch NBA game results with nba_api and reshape them to one row per game."""

from __future__ import annotations

import logging
import time

import pandas as pd

log = logging.getLogger(__name__)

GAME_COLUMNS = ["game_id", "season", "date", "home", "away", "home_pts", "away_pts"]


def fetch_season_raw(season: str, season_type: str = "Regular Season") -> pd.DataFrame:
    """Raw team-game rows for one season, e.g. season="2023-24".

    nba_api returns two rows per game (one per team).
    """
    from nba_api.stats.endpoints import leaguegamefinder  # imported lazily so tests don't need network

    finder = leaguegamefinder.LeagueGameFinder(
        season_nullable=season,
        league_id_nullable="00",  # NBA only
        season_type_nullable=season_type,
        timeout=60,
    )
    return finder.get_data_frames()[0]


def to_games(raw: pd.DataFrame, season: str) -> pd.DataFrame:
    """Collapse two team rows into one row per game with home/away columns.

    MATCHUP looks like "BOS vs. NYK" for the home team and "NYK @ BOS" for the away team.
    Neutral-site games (Mexico City, Paris, NBA Cup semifinals in Las Vegas) list both teams
    with "@". They are kept with neutral=1, the alphabetically later team as nominal home.
    """
    cols = ["GAME_ID", "GAME_DATE", "TEAM_ABBREVIATION", "MATCHUP", "PTS"]
    df = raw[cols].dropna(subset=["PTS"])
    home = df[df["MATCHUP"].str.contains(" vs. ", regex=False)]
    away = df[df["MATCHUP"].str.contains(" @ ", regex=False)]
    g = home.merge(away, on="GAME_ID", suffixes=("_home", "_away")).assign(neutral=0)

    # Neutral site: both rows say "@". Pair them up with a deterministic nominal home team.
    rest = away[~away["GAME_ID"].isin(g["GAME_ID"])].sort_values(["GAME_ID", "TEAM_ABBREVIATION"])
    pairs = rest.groupby("GAME_ID").filter(lambda x: len(x) == 2)
    if not pairs.empty:
        first = pairs.groupby("GAME_ID").nth(0).set_index("GAME_ID")
        second = pairs.groupby("GAME_ID").nth(1).set_index("GAME_ID")
        neutral = second.add_suffix("_home").join(first.add_suffix("_away")).reset_index()
        g = pd.concat([g, neutral.assign(neutral=1)], ignore_index=True)

    games = pd.DataFrame(
        {
            "game_id": g["GAME_ID"],
            "season": season,
            "date": pd.to_datetime(g["GAME_DATE_home"]),
            "home": g["TEAM_ABBREVIATION_home"],
            "away": g["TEAM_ABBREVIATION_away"],
            "home_pts": g["PTS_home"].astype(int),
            "away_pts": g["PTS_away"].astype(int),
            "neutral": g["neutral"].astype(int),
        }
    )
    return games.sort_values(["date", "game_id"]).reset_index(drop=True)


def fetch_with_retry(season: str, retries: int = 4, backoff: float = 5.0, fetch=None) -> pd.DataFrame:
    """Fetch one season, retrying with exponential backoff (5s, 10s, 20s, ...).

    stats.nba.com throttles and times out often; a short wait usually fixes it.
    """
    fetch = fetch or fetch_season_raw
    for attempt in range(retries + 1):
        try:
            return fetch(season)
        except Exception as exc:  # nba_api surfaces timeouts, connection and JSON errors
            if attempt == retries:
                raise RuntimeError(f"Failed to fetch {season} after {retries + 1} attempts") from exc
            wait = backoff * 2**attempt
            log.warning("Fetching %s failed (%s); retrying in %.0fs", season, exc, wait)
            time.sleep(wait)
    raise AssertionError("unreachable")


def fetch_seasons(seasons: list[str], pause: float = 1.5, **retry_kwargs) -> pd.DataFrame:
    """Fetch several seasons, pausing between requests so stats.nba.com doesn't throttle us."""
    frames = []
    for i, season in enumerate(seasons):
        if i:
            time.sleep(pause)
        frames.append(to_games(fetch_with_retry(season, **retry_kwargs), season))
    return pd.concat(frames, ignore_index=True)


def season_label(start_year: int) -> str:
    """2023 -> "2023-24"."""
    return f"{start_year}-{str(start_year + 1)[-2:]}"


BOX_COLUMNS = ["fga", "fta", "fg3m", "oreb", "dreb", "ast", "stl", "blk", "tov", "pf"]
PLAYER_COLUMNS = ["game_id", "season", "date", "team", "player_id", "player", "minutes", "plus_minus", "pts"]


def fetch_player_season_raw(season: str, season_type: str = "Regular Season") -> pd.DataFrame:
    """Every player's line in every game of one season: one request, ~26,000 rows."""
    from nba_api.stats.endpoints import leaguegamelog  # imported lazily so tests don't need network

    log = leaguegamelog.LeagueGameLog(
        season=season,
        season_type_all_star=season_type,
        player_or_team_abbreviation="P",  # P = one row per player per game
        timeout=60,
    )
    return log.get_data_frames()[0]


def _minutes(values: pd.Series) -> pd.Series:
    """Minutes as a number. Usually numeric already; some API versions send "MM:SS" text."""
    text = values.astype(str)
    clock = text.str.contains(":", regex=False)
    mins = pd.to_numeric(text.where(~clock), errors="coerce")
    parts = text[clock].str.split(":", expand=True)
    if not parts.empty:
        mins[clock] = pd.to_numeric(parts[0], errors="coerce") + pd.to_numeric(parts[1], errors="coerce") / 60
    return mins.fillna(0.0)


def to_player_games(raw: pd.DataFrame, season: str) -> pd.DataFrame:
    """Tidy one season of player game logs. Players who didn't play are simply absent."""
    out = pd.DataFrame(
        {
            "game_id": raw["GAME_ID"].astype(str),
            "season": season,
            "date": pd.to_datetime(raw["GAME_DATE"]),
            "team": raw["TEAM_ABBREVIATION"],
            "player_id": raw["PLAYER_ID"].astype(int),
            "player": raw["PLAYER_NAME"],
            "minutes": _minutes(raw["MIN"]).round(1),
            "plus_minus": pd.to_numeric(raw["PLUS_MINUS"], errors="coerce").fillna(0).astype(int),
            "pts": pd.to_numeric(raw["PTS"], errors="coerce").fillna(0).astype(int),
        }
    )
    for col in BOX_COLUMNS:  # box-score stats, for player ratings (both sources provide them)
        if col.upper() in raw:
            out[col] = pd.to_numeric(raw[col.upper()], errors="coerce").fillna(0).astype(int).to_numpy()
    out = out[out["minutes"] > 0]
    order = ["date", "game_id", "team", "minutes"]
    return out.sort_values(order, ascending=[True, True, True, False]).reset_index(drop=True)


def fetch_player_seasons(seasons: list[str], pause: float = 1.5, **retry_kwargs) -> pd.DataFrame:
    """Player game logs for several seasons, with the same pausing and retries as fetch_seasons."""
    fetch = retry_kwargs.pop("fetch", fetch_player_season_raw)
    frames = []
    for i, season in enumerate(seasons):
        if i:
            time.sleep(pause)
        raw = fetch_with_retry(season, fetch=fetch, **retry_kwargs)
        frames.append(to_player_games(raw, season))
    return pd.concat(frames, ignore_index=True)
