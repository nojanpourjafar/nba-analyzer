"""An RSS feed of the newest picks (docs/feed.xml), for news readers and Discord/Slack RSS bots.

Each item is one locked prediction: the game, the pick and its chance, the spread, and the
explanation. Items appear when a pick is locked, so a reader sees each one before tip-off.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape

import pandas as pd

from nba_analyzer.layout import SITE
from nba_analyzer.live import model_spread, spread_text


def _when(stamp) -> str:
    try:
        t = pd.Timestamp(stamp)
        t = t.tz_localize("UTC") if t.tzinfo is None else t
        return format_datetime(t.to_pydatetime())
    except (TypeError, ValueError):
        return format_datetime(datetime.now(timezone.utc))


def rss(log: pd.DataFrame, reasons: pd.DataFrame | None, now: datetime, limit: int = 40) -> str:
    why = {}
    if reasons is not None and len(reasons):
        why = reasons.assign(game_id=reasons["game_id"].astype(str)).set_index("game_id").to_dict("index")
    recent = log.assign(game_id=log["game_id"].astype(str))
    if "predicted_at" in recent:
        recent = recent.sort_values("predicted_at", ascending=False, na_position="last")
    items = []
    for r in recent.head(limit).itertuples(index=False):
        p = float(r.p_home)
        team, chance = (r.home, p) if p >= 0.5 else (r.away, 1 - p)
        title = f"{r.away} at {r.home}: {team} {chance:.0%} ({spread_text(r.home, r.away, model_spread(p))})"
        reason = why.get(r.game_id)
        elo = float(r.p_elo)
        text = (
            f"Game on {r.date}. The model gives {team} {chance:.0%}; Elo alone gave the home team {elo:.0%}."
        )
        if reason:
            steps = (
                f" Home team's chance: results and home court {reason['p_results']:.0%}, full rosters "
                f"{reason['p_rosters']:.0%}, with the injury report {reason['p_home']:.0%}."
            )
            out = "; ".join(
                str(reason[k])
                for k in ("home_out", "away_out")
                if isinstance(reason.get(k), str) and reason[k]
            )
            text += steps + (f" Out: {out}." if out else "")
        items.append(
            "<item>"
            f"<title>{escape(title)}</title><link>{SITE}</link>"
            f'<guid isPermaLink="false">nba-analyzer-{escape(r.game_id)}</guid>'
            f"<pubDate>{_when(getattr(r, 'predicted_at', None))}</pubDate>"
            f"<description>{escape(text)}</description>"
            "</item>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0"><channel>'
        "<title>NBA win probabilities: new picks</title>"
        f"<link>{SITE}</link>"
        "<description>Every NBA game predicted before tip-off, with the reasoning. "
        "Paper trading only.</description>"
        f"<lastBuildDate>{format_datetime(now.astimezone(timezone.utc))}</lastBuildDate>"
        f"{''.join(items)}</channel></rss>\n"
    )
