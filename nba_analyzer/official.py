"""The NBA's official injury report, read live from the league's PDFs.

The historical reports used for the backtest come from sportsdataverse, which republishes the
same official reports but only once a day, so its newest report is often from the night before.
For live predictions this module fetches the PDF itself: the league posts a new one every 15-30
minutes on game days at ak-static.cms.nba.com. It returns rows in the same format as
sources.load_injuries, so live predictions see the same kind of report the backtest did, from
about the same time before tip-off.
"""

from __future__ import annotations

import io
import logging
import re
import unicodedata
import urllib.error
import urllib.request
from datetime import datetime, timedelta

import pandas as pd

from nba_analyzer.sources import INJURY_COLUMNS, _tipoff

log = logging.getLogger(__name__)

BASE = "https://ak-static.cms.nba.com/referee/injury/Injury-Report_{t:%Y-%m-%d}_{t:%I_%M%p}.pdf"
STATUSES = ("Out", "Doubtful", "Questionable", "Probable", "Available")
_HEADER = re.compile(r"Injury Report:\s*(\d{2}/\d{2}/\d{2})\s+(\d{2}:\d{2})\s*([AP]M)")
_DATE = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")
_TIME = re.compile(r"\b(\d{2}:\d{2})\s*\(ET\)")
_MATCHUP = re.compile(r"\b([A-Z]{2,3})@([A-Z]{2,3})\b")
_PLAYER = re.compile(r"(\S+,\S+)\s+(" + "|".join(STATUSES) + r")(?=\s|$)")


def _nicknames() -> dict[str, str]:
    """'TrailBlazers' -> 'POR': team names in the PDF lose their spaces."""
    from nba_api.stats.static import teams  # bundled with nba_api: no network

    return {t["nickname"].replace(" ", ""): t["abbreviation"] for t in teams.get_teams()}


def parse_report(pages: list[str]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Text of each PDF page -> (players, games).

    players: report_time, date, tipoff, away, home, team, player, status (one row per listed
    player). games: report_time, date, tipoff, away, home for every game in the report, including
    games whose teams have not submitted their list yet. Date, time, game and team are printed
    only when they change, so each line inherits them from the lines above, across pages too.
    """
    nicknames = _nicknames()
    header = _HEADER.search(pages[0]) if pages else None
    if header is None:
        raise ValueError("not an NBA injury report: no 'Injury Report: <date> <time>' header")
    report_time = pd.to_datetime(" ".join(header.groups()), format="%m/%d/%y %I:%M %p")

    players, games = [], {}
    date = time = away = home = team = None
    for line in (ln for page in pages for ln in page.splitlines()):
        if m := _DATE.search(line):
            date = pd.to_datetime(m.group(1), format="%m/%d/%Y")
        if m := _TIME.search(line):
            time = m.group(1)
        if m := _MATCHUP.search(line):
            away, home, team = m.group(1), m.group(2), None
            games[(date, away, home)] = time
        for token in line.split():
            for nickname, abbr in nicknames.items():
                if token.endswith(nickname) and "," not in token and abbr in (away, home):
                    team = abbr
        for name, status in _PLAYER.findall(line):
            if None not in (date, time, away, home, team):
                players.append((date, time, away, home, team, name, status))

    def frame(rows, columns):
        df = pd.DataFrame(rows, columns=columns)
        df.insert(0, "report_time", report_time)
        df["tipoff"] = _tipoff(df["date"], df.pop("time")) if len(df) else pd.Series(dtype="datetime64[ns]")
        return df

    game_rows = [(d, t, a, h) for (d, a, h), t in games.items() if d is not None and t is not None]
    return (
        frame(players, ["date", "time", "away", "home", "team", "player", "status"]),
        frame(game_rows, ["date", "time", "away", "home"]),
    )


def _key(name: str) -> str:
    """Comparable form of a name: 'PorterJr.,Kevin' and 'Kevin Porter Jr.' both -> 'kevinporterjr'."""
    if "," in name:
        last, first = name.split(",", 1)
        name = first + last
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", plain.lower())


def to_injuries(players: pd.DataFrame, schedule: pd.DataFrame, player_games: pd.DataFrame) -> pd.DataFrame:
    """Parsed report rows -> rows like sources.load_injuries (game_id, player_id, ...).

    Games are matched to the schedule by date and teams. Players are matched by name, first
    among those who have played for that team, then among everyone; players who have never
    played an NBA game have no rating, so dropping the few that don't match changes nothing.
    """
    if players.empty:
        return pd.DataFrame(columns=INJURY_COLUMNS)
    sched = schedule.assign(date=pd.to_datetime(schedule["date"]).dt.normalize())
    out = players.merge(sched[["game_id", "season", "date", "home", "away"]], on=["date", "home", "away"])
    recent = player_games.sort_values("date").assign(key=lambda d: d["player"].map(_key))
    by_team = recent.drop_duplicates(["team", "key"], keep="last").set_index(["team", "key"])["player_id"]
    anyone = recent.drop_duplicates("key", keep="last").set_index("key")["player_id"]
    keys = out["player"].map(_key)
    ids = [by_team.get((t, k), anyone.get(k)) for t, k in zip(out["team"], keys, strict=True)]
    out = out.assign(player_id=ids, reason=None)
    unmatched = out["player_id"].isna()
    if unmatched.any():
        log.info("Official report: %d listed players matched no NBA player", int(unmatched.sum()))
    out = out[~unmatched].assign(player_id=lambda d: d["player_id"].astype(int))
    return out[INJURY_COLUMNS].reset_index(drop=True)


def _slot(at: datetime) -> datetime:
    return at.replace(minute=at.minute - at.minute % 15, second=0, microsecond=0)


def fetch_report(at: datetime, lookback_hours: float = 4.0, timeout: float = 20.0) -> list[str] | None:
    """Text of the newest official report published at or before `at` (Eastern), or None.

    Reports are posted at quarter-hour marks; missing slots return 403/404 and are skipped.
    """
    import pdfplumber

    slot = _slot(at)
    for _ in range(int(lookback_hours * 4) + 1):
        url = BASE.format(t=slot)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "nba-analyzer"}),
                                        timeout=timeout) as resp:  # fmt: skip
                data = resp.read()
            if data.startswith(b"%PDF"):
                with pdfplumber.open(io.BytesIO(data)) as pdf:
                    return [page.extract_text() or "" for page in pdf.pages]
        except urllib.error.HTTPError as err:
            if err.code not in (403, 404):
                log.warning("Official injury report %s: HTTP %s", url, err.code)
        slot -= timedelta(minutes=15)
    return None
