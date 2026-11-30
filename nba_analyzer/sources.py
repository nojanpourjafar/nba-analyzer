"""Download NBA data from sportsdataverse's public releases instead of stats.nba.com.

sportsdataverse (https://github.com/sportsdataverse/sportsdataverse-data, CC BY 4.0) republishes
stats.nba.com's game logs and the NBA's official injury reports as parquet files on GitHub. Same
data, same game and player IDs, but no throttling and reachable from anywhere (stats.nba.com
blocks many cloud servers). Files are cached under data/raw/ so each season downloads once.

Seasons are named like everywhere else in this project ("2024-25"); the release files are named
by the year a season ends (player_game_logs_2025.parquet).
"""

from __future__ import annotations

import logging
import time
import urllib.request
from pathlib import Path

import pandas as pd

from nba_analyzer.data import to_games, to_player_games

log = logging.getLogger(__name__)

BASE = "https://github.com/sportsdataverse/sportsdataverse-data/releases/download"
DATASETS = {
    "team_game_logs": "nba_stats_team_game_logs/team_game_logs_{end}.parquet",
    "player_game_logs": "nba_stats_player_game_logs/player_game_logs_{end}.parquet",
    "injury_report": "nba_stats_injury_report/injury_report_{end}.parquet",
    "schedule": "nba_stats_schedules/nba_schedule_{end}.parquet",
    "possessions": "nba_stats_possessions/nba_possessions_{end}.parquet",
}
OFFENSE = [f"off_player_{i}" for i in range(1, 6)]
DEFENSE = [f"def_player_{i}" for i in range(1, 6)]
REGULAR_SEASON = "002"  # game IDs starting 002 are regular-season games


def season_end(season: str) -> int:
    """'2024-25' -> 2025."""
    return int(season[:4]) + 1


def download(
    dataset: str, season: str, cache_dir: str | Path = "data/raw", retries: int = 3, refresh: bool = False
) -> Path | None:
    """Path to the cached parquet file for one season, downloading it if needed.

    refresh=True downloads again even if cached (the current season's files grow daily).
    Returns None when sportsdataverse has no file for that season (e.g. injury reports before
    2018-19). Other failures are retried with a short backoff, then raised.
    """
    path = Path(cache_dir) / DATASETS[dataset].split("/")[1].format(end=season_end(season))
    if path.exists() and _is_parquet(path) and not refresh:
        return path
    url = f"{BASE}/{DATASETS[dataset].format(end=season_end(season))}"
    path.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries + 1):
        try:
            tmp = path.with_suffix(".part")
            urllib.request.urlretrieve(url, tmp)
            if not _is_parquet(tmp):
                raise OSError(f"{url} did not return a parquet file")
            tmp.replace(path)
            return path
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            if attempt == retries:
                raise
        except OSError:
            if attempt == retries:
                raise
        log.warning("Download of %s failed; retrying", url)
        time.sleep(5 * 2**attempt)
    return None


def _is_parquet(path: Path) -> bool:
    """Parquet files start and end with b"PAR1"; anything else is a failed or partial download."""
    with open(path, "rb") as f:
        head = f.read(4)
        f.seek(-4, 2) if path.stat().st_size >= 8 else None
        tail = f.read(4)
    return head == tail == b"PAR1"


def _regular_season(raw: pd.DataFrame) -> pd.DataFrame:
    raw = raw.rename(columns=str.upper)
    return raw[raw["GAME_ID"].astype(str).str.startswith(REGULAR_SEASON)]


def load_games(seasons: list[str], cache_dir="data/raw") -> pd.DataFrame:
    """Regular-season results, one row per game, in the same format as data/games.csv."""
    frames = []
    for season in seasons:
        path = download("team_game_logs", season, cache_dir)
        if path is None:
            log.warning("No team game logs for %s", season)
            continue
        frames.append(to_games(_regular_season(pd.read_parquet(path)), season))
    return pd.concat(frames, ignore_index=True)


def load_player_games(seasons: list[str], cache_dir="data/raw") -> pd.DataFrame:
    """Every player's regular-season games, in the same format as data/player_games.csv."""
    frames = []
    for season in seasons:
        path = download("player_game_logs", season, cache_dir)
        if path is None:
            log.warning("No player game logs for %s", season)
            continue
        frames.append(to_player_games(_regular_season(pd.read_parquet(path)), season))
    return pd.concat(frames, ignore_index=True)


INJURY_COLUMNS = [
    "game_id", "season", "report_time", "tipoff", "team", "player_id", "player", "status", "reason",
]  # fmt: skip


def _tipoff(game_date: pd.Series, game_time: pd.Series) -> pd.Series:
    """'2024-10-22' + '07:30 (ET)' -> 2024-10-22 19:30 (Eastern). Listed times are PM."""
    clock = game_time.astype(str).str.extract(r"(\d{1,2}):(\d{2})")
    hour = pd.to_numeric(clock[0], errors="coerce") % 12 + 12
    minute = pd.to_numeric(clock[1], errors="coerce")
    return pd.to_datetime(game_date) + pd.to_timedelta(hour, unit="h") + pd.to_timedelta(minute, unit="m")


def load_injuries(seasons: list[str], cache_dir="data/raw") -> pd.DataFrame:
    """The NBA's official injury reports: every listed player in every snapshot.

    report_time and tipoff are both US Eastern. Rows with no player ("NOT YET SUBMITTED") are
    dropped. Use features.pregame_injuries to pick, for each game, the last report before tip-off.
    """
    frames = []
    for season in seasons:
        path = download("injury_report", season, cache_dir)
        if path is None:
            log.warning("No injury reports for %s (they start in 2018-19)", season)
            continue
        raw = pd.read_parquet(path)
        keep = raw["game_id"].astype(str).str.startswith(REGULAR_SEASON)
        raw = raw[keep & raw["person_id"].notna() & raw["team_id"].notna()]  # a handful lack a team
        frames.append(
            pd.DataFrame(
                {
                    "game_id": raw["game_id"].astype(str),
                    "season": season,
                    "report_time": pd.to_datetime(raw["report_datetime"]),
                    "tipoff": _tipoff(raw["game_date"], raw["game_time"]),
                    "team_id": raw["team_id"].astype(int),
                    "player_id": raw["person_id"].astype(int),
                    "player": raw["report_player_name"],
                    "status": raw["current_status"],
                    "reason": raw["reason"],
                }
            )
        )
    if not frames:
        return pd.DataFrame(columns=INJURY_COLUMNS)
    out = pd.concat(frames, ignore_index=True)
    from nba_api.stats.static import teams  # bundled with nba_api: no network

    abbr = {t["id"]: t["abbreviation"] for t in teams.get_teams()}
    out["team"] = out.pop("team_id").map(abbr)
    return out[INJURY_COLUMNS].sort_values(["tipoff", "game_id", "report_time"]).reset_index(drop=True)


def load_schedule(season: str, cache_dir="data/raw", refresh: bool = False) -> pd.DataFrame:
    """Regular-season schedule: game_id, season, date, home, away, played (has a final score)."""
    path = download("schedule", season, cache_dir, refresh=refresh)
    if path is None:
        return pd.DataFrame(columns=["game_id", "season", "date", "home", "away", "played"])
    raw = pd.read_parquet(path)
    raw = raw[raw["game_id"].astype(str).str.startswith(REGULAR_SEASON)]
    return (
        pd.DataFrame(
            {
                "game_id": raw["game_id"].astype(str),
                "season": season,
                "date": pd.to_datetime(raw["game_date"]),
                "home": raw["home_team_abbreviation"],
                "away": raw["away_team_abbreviation"],
                "played": raw["home_pts"].notna(),
            }
        )
        .sort_values(["date", "game_id"])
        .reset_index(drop=True)
    )


def load_possessions(seasons: list[str], cache_dir="data/raw", refresh: bool = False) -> pd.DataFrame:
    """Every regular-season possession: game_id, points, and the five players on offense and on defense.

    Garbage-time possessions (flagged in the source) and the rare ones without a full lineup are dropped.
    """
    frames = []
    for season in seasons:
        path = download("possessions", season, cache_dir, refresh=refresh)
        if path is None:
            log.warning("No possession data for %s", season)
            continue
        raw = pd.read_parquet(path, columns=["game_id", "points", "is_garbage_time", *OFFENSE, *DEFENSE])
        keep = raw["game_id"].astype(str).str.startswith(REGULAR_SEASON) & ~raw["is_garbage_time"].astype(
            bool
        )
        raw = raw[keep].dropna(subset=OFFENSE + DEFENSE)
        frames.append(raw.drop(columns="is_garbage_time").astype({c: int for c in OFFENSE + DEFENSE}))
    columns = ["game_id", "points", *OFFENSE, *DEFENSE]
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=columns)
