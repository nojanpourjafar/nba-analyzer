"""Optional Discord post when new picks are locked.

Set a repository secret DISCORD_WEBHOOK_URL (a Discord channel's webhook link) and the hourly job
posts each new batch of picks with their reasoning to that channel. Without it nothing is sent.
A failed post is logged and never stops the job.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request

import pandas as pd

from nba_analyzer.live import model_spread, spread_text

log = logging.getLogger(__name__)
SITE = "https://nojanpourjafar.github.io/nba-analyzer/"
LIMIT = 1900  # Discord allows 2,000 characters per message


def picks_message(added: pd.DataFrame, reasons: pd.DataFrame | None, market: pd.DataFrame | None) -> str:
    """A short, readable post: one line per pick, its chance, spread and the market's chance."""
    why = {}
    if reasons is not None and len(reasons):
        why = reasons.assign(game_id=reasons["game_id"].astype(str)).set_index("game_id").to_dict("index")
    price = {}
    if market is not None and len(market):
        m = market[market["kind"] == "at_pick"]
        price = dict(zip(m["game_id"].astype(str), m["p_market"], strict=True))
    lines = ["**New NBA picks** (paper trading, locked before tip-off)"]
    for r in added.itertuples(index=False):
        gid, p = str(r.game_id), float(r.p_home)
        team, chance = (r.home, p) if p >= 0.5 else (r.away, 1 - p)
        line = (
            f"- {r.away} @ {r.home}: **{team} {chance:.0%}** ({spread_text(r.home, r.away, model_spread(p))})"
        )
        if gid in price and not pd.isna(price[gid]):
            m = price[gid] if team == r.home else 1 - price[gid]
            line += f", market {m:.0%}"
        reason = why.get(gid)
        out = [
            str(reason[k])
            for k in ("home_out", "away_out")
            if reason and isinstance(reason.get(k), str) and reason[k]
        ]
        if out:
            line += f". Out: {'; '.join(out)}"
        lines.append(line)
    lines.append(f"Why each pick, the record and more: {SITE}")
    text = "\n".join(lines)
    return text if len(text) <= LIMIT else text[: LIMIT - 1] + "\u2026"


def post_to_discord(text: str, url: str | None = None, timeout: float = 15.0) -> bool:
    """Post `text` to the webhook in DISCORD_WEBHOOK_URL (or `url`). Returns whether it was sent."""
    url = url or os.environ.get("DISCORD_WEBHOOK_URL", "")
    if not url:
        return False
    body = json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode()
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json",
                                                         "User-Agent": "nba-analyzer"})  # fmt: skip
    try:
        with urllib.request.urlopen(req, timeout=timeout):
            return True
    except Exception as err:  # a notification must never stop the job
        log.warning("Discord post failed (%s)", err)
        return False
