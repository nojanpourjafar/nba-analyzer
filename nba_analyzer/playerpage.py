"""The players page on the live site (docs/players.html): every player the model rates.

Rating is the play-by-play (RAPM) rating the model uses, in points per 100 possessions compared
with an average player, as of the latest game. Lineup value is what he is expected to add to his
team's next game (recent minutes x rating above a replacement player), the number the model sums
into lineup strength.
"""

from __future__ import annotations

from datetime import datetime
from html import escape

import pandas as pd

from nba_analyzer.dashboard import REPO, STYLE
from nba_analyzer.live import LiveModel, player_values

PLAYERS_JS = """
(() => {
  const table = document.getElementById("players"), search = document.getElementById("player-search");
  const rows = Array.from(table.tBodies[0].rows);
  search.addEventListener("input", () => {
    const q = search.value.toLowerCase();
    rows.forEach((r) => { r.style.display = r.dataset.search.includes(q) ? "" : "none"; });
  });
  table.tHead.querySelectorAll("th[data-key]").forEach((th) => {
    th.addEventListener("click", () => {
      const key = th.dataset.key, down = th.dataset.dir !== "desc";
      th.dataset.dir = down ? "desc" : "asc";
      const value = (r) => { const v = r.dataset[key]; return isNaN(v) ? v : Number(v); };
      rows.sort((a, b) => (value(a) > value(b) ? 1 : -1) * (down ? -1 : 1));
      rows.forEach((r) => table.tBodies[0].append(r));
    });
  });
})();
"""


def player_table(model: LiveModel, min_minutes: float = 150) -> pd.DataFrame:
    """This season's players: team, rating (per 100 vs average), lineup value, minutes, games."""
    season = model.rated[model.rated["season"] == model.season].sort_values(["date", "game_id"])
    if season.empty:
        return pd.DataFrame(columns=["player", "team", "rating", "value", "mpg", "games"])
    totals = season.groupby("player_id").agg(
        player=("player", "last"),
        team=("team", "last"),
        minutes=("minutes", "sum"),
        games=("game_id", "nunique"),
    )
    rating = model.rated.dropna(subset=["rating_after"]).groupby("player_id")["rating_after"].last()
    values = pd.concat([player_values(model.rated, t, model.season) for t in totals["team"].unique()])
    values = values[~values.index.duplicated(keep="last")]
    out = totals.assign(
        rating=rating.reindex(totals.index),
        value=values.reindex(totals.index).fillna(0.0),
        mpg=totals["minutes"] / totals["games"],
    )
    out = out[(out["minutes"] >= min_minutes) & out["rating"].notna()]
    return out.sort_values("rating", ascending=False).reset_index(drop=True)[
        ["player", "team", "rating", "value", "mpg", "games"]
    ]


def render_players(table: pd.DataFrame, now: datetime) -> str:
    rows = []
    for i, r in enumerate(table.itertuples(index=False), start=1):
        rows.append(
            f"<tr data-rank='{i}' data-player='{escape(r.player.lower())}' data-team='{escape(r.team)}' "
            f"data-rating='{r.rating:.2f}' data-value='{r.value:.2f}' data-mpg='{r.mpg:.1f}' "
            f"data-search='{escape((r.player + ' ' + r.team).lower())}'>"
            f"<td class='num'>{i}</td><td>{escape(r.player)}</td>"
            f"<td><a class='team' href='teams/{escape(r.team)}.html'>{escape(r.team)}</a></td>"
            f"<td class='num'>{r.rating:+.1f}</td><td class='num'>{r.value:.1f}</td>"
            f"<td class='num'>{r.mpg:.0f}</td><td class='num'>{r.games}</td></tr>"
        )
    head = (
        "<thead><tr><th class='num' data-key='rank'>#</th><th data-key='player'>Player</th><th data-key='team'>Team</th>"
        "<th class='num' data-key='rating'>Rating</th><th class='num' data-key='value'>Lineup value</th>"
        "<th class='num' data-key='mpg'>Minutes</th><th class='num' data-key='games'>Games</th></tr></thead>"
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Player ratings: NBA win probabilities</title>
<style>{STYLE}
th[data-key] {{ cursor: pointer; }}
#player-search {{ font: inherit; padding: 6px 10px; border-radius: 8px; border: 1px solid var(--border);
  background: var(--surface-1); color: var(--text-primary); width: min(320px, 100%); margin-bottom: 12px; }}
</style>
</head>
<body>
<div class="viz-root"><main>
<p class="note"><a href="index.html">&larr; All games and teams</a></p>
<h1>Player ratings</h1>
<p class="sub">All {len(table)} players with at least 150 minutes this season: the play-by-play rating the model uses
(points per 100 possessions compared with an average player, from every possession since 2015-16 with recent
games counting most) and his lineup value, what he adds to his team's next game in points. Click a column to sort.</p>
<p class="note">Updated {now:%Y-%m-%d %H:%M} ET</p>
<section class="card">
<input id="player-search" type="search" placeholder="Search a player or team" aria-label="Search a player or team">
<div class="scroll"><table id="players">{head}<tbody>{"".join(rows)}</tbody></table></div>
</section>
<p class="note" style="margin-top:20px">How the ratings work: <a href="{REPO}#how-it-works">README</a>.</p>
</main></div>
<script>{PLAYERS_JS}</script>
</body>
</html>
"""
