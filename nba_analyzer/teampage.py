"""One page per team on the live site (docs/teams/TEAM.html).

Each page shows the team's Elo rating through the season (hover for each game), its record and
season projection, its rotation with each player's lineup value and injury status, and every
prediction the model has logged for its games, with the result.
"""

from __future__ import annotations

from datetime import datetime
from html import escape

import pandas as pd

from nba_analyzer import layout
from nba_analyzer.charts import CHART_JS, line_chart

TEAM_JS = CHART_JS


def _elo_chart(history: pd.DataFrame, elo_now: float, wins: int, losses: int) -> str:
    labels = [f"{r.date:%b %-d}: {'vs' if r.home else '@'} {r.opponent}, {'won' if r.won else 'lost'}"
              for r in history.itertuples(index=False)]  # fmt: skip
    values = [*history["elo"], elo_now]
    labels = [*labels, f"Now: after {wins}-{losses}"]
    lo = 50 * (min(min(values), 1500) - 20) // 50
    hi = 50 * ((max(max(values), 1500) + 20) // 50 + 1)
    series = [
        {"name": "Elo", "values": values, "color": "var(--series-1)", "text": [f"{v:.0f}" for v in values]}
    ]
    return line_chart(series, labels, lo, hi, list(range(int(lo), int(hi) + 1, 50)), lambda t: f"{t:.0f}",
                       (1500, "league average 1500"),
                       f"Elo rating through the season, from {values[0]:.0f} to {values[-1]:.0f}")  # fmt: skip


def _odds_chart(odds: pd.DataFrame) -> str:
    """Playoff and title chances by day, from the daily projection log."""
    labels = [
        f"{pd.Timestamp(d):%b %-d}: projected {w:.0f} wins"
        for d, w in zip(odds["date"], odds["proj_wins"], strict=True)
    ]
    series = [
        {"name": "playoffs", "values": list(odds["p_playoffs"]), "color": "var(--series-1)",
         "text": [f"{v:.0%}" for v in odds["p_playoffs"]]},
        {"name": "title", "values": list(odds["p_title"]), "color": "var(--series-3)",
         "text": [f"{v:.0%}" for v in odds["p_title"]]},
    ]  # fmt: skip
    return line_chart(series, labels, 0, 1, [0, 0.25, 0.5, 0.75, 1], lambda t: f"{t:.0%}", None,
                       "Chances of making the playoffs and of winning the title, by day")  # fmt: skip


def _pct(p) -> str:
    return (
        "&mdash;"
        if p is None or pd.isna(p)
        else "&lt;1%"
        if 0 < p < 0.005
        else ">99%"
        if 0.995 <= p < 1
        else f"{p:.0%}"
    )


def render_team(
    team: str,
    history: pd.DataFrame,
    elo_now: float,
    roster: list[dict],
    graded: pd.DataFrame,
    pending: pd.DataFrame,
    now: datetime,
    ranking: dict | None = None,
    projection: dict | None = None,
    odds: pd.DataFrame | None = None,
    upcoming: pd.DataFrame | None = None,
) -> str:
    """The team's page. history: this season's games (date, opponent, home, won, elo going in);
    roster: [{name, value, sit}]; graded / pending: logged predictions involving the team
    (graded with home_pts / away_pts); ranking: {rank, chance}; projection: a season.simulate row;
    odds: this team's rows of the daily projection log (date, proj_wins, p_playoffs, p_title);
    upcoming: its next games with the model's chance (site.upcoming_chances)."""
    h = history.sort_values(["date", "game_id"])
    wins, losses = int(h["won"].sum()), int((~h["won"]).sum())
    elo_html = _elo_chart(h, elo_now, wins, losses)

    tiles = [("Record", f"{wins}-{losses}", ""), ("Elo now", f"{elo_now:.0f}", "1500 is league average")]
    if ranking:
        tiles.append(("Power ranking", f"#{ranking['rank']}", f"{ranking['chance']:.0%} vs an average team"))
    if projection:
        tiles.append(("Projected record", f"{projection['proj_wins']:.0f}-{projection['proj_losses']:.0f}",
                      f"playoffs {_pct(projection['p_playoffs'])} &middot; title {_pct(projection['p_title'])}"))  # fmt: skip
    tile_html = "".join(
        f"<div class='tile'><div class='label'>{label}</div><div class='value'>{value}</div>"
        f"<div class='delta'>{delta}</div></div>"
        for label, value, delta in tiles
    )

    rows = []
    for p in roster:
        status = "out on the report" if p["sit"] >= 0.95 else f"{p['sit']:.0%} to sit" if p["sit"] > 0 else ""
        rows.append(
            f"<tr><td>{escape(p['name'])}</td><td class='num'>{p['value']:.1f}</td><td class='note'>{status}</td></tr>"
        )
    roster_html = (
        "<div class='scroll'><table><tr><th>Player</th><th class='num'>Lineup value</th><th>Injury report</th></tr>"
        f"{''.join(rows)}</table></div>"
        if rows
        else "<p class='note'>No rotation yet.</p>"
    )

    def chance(r):
        return r["p_home"] if r["home"] == team else 1 - r["p_home"]

    def opponent(r):
        return f"vs {escape(r['away'])}" if r["home"] == team else f"@ {escape(r['home'])}"

    picks = []
    for _, r in pending.sort_values("date").iterrows():
        picks.append(f"<tr><td>{escape(str(r['date']))}</td><td>{opponent(r)}</td><td class='num'>{chance(r):.0%}</td>"
                     "<td class='note'>to play</td></tr>")  # fmt: skip
    for _, r in graded.sort_values(["date", "game_id"], ascending=False).iterrows():
        own, other = (r["home_pts"], r["away_pts"]) if r["home"] == team else (r["away_pts"], r["home_pts"])
        won = own > other
        right = (chance(r) >= 0.5) == won
        mark = (
            "<span class='ok'>&#10003; right</span>" if right else "<span class='miss'>&#10007; wrong</span>"
        )
        picks.append(
            f"<tr><td>{escape(str(r['date']))}</td><td>{opponent(r)}</td><td class='num'>{chance(r):.0%}</td>"
            f"<td>{'W' if won else 'L'} {int(own)}-{int(other)} &middot; {mark}</td></tr>"
        )
    picks_html = (
        "<div class='scroll'><table><tr><th>Date</th><th>Game</th><th class='num'>Model's chance</th><th>Result</th></tr>"
        f"{''.join(picks)}</table></div>"
        if picks
        else "<p class='note'>No live predictions for this team yet.</p>"
    )
    if odds is not None and len(odds) >= 2:
        odds_html = (
            "<div class='legend'><span><span class='key' style='background:var(--series-1)'></span>Playoffs</span>"
            "<span><span class='key' style='background:var(--series-3)'></span>Title</span></div>"
            + _odds_chart(odds)
        )
    else:
        odds_html = (
            "<p class='note'>Tracked daily from December 2, 2026; the chart appears after the second day.</p>"
        )
    name = escape(team)
    if upcoming is not None and len(upcoming):
        rows = "".join(
            f"<tr><td>{pd.Timestamp(g.date):%a %b %-d}</td><td>{'vs' if g.home else '@'} "
            f"<a class='team' href='{escape(g.opponent)}.html'>{escape(g.opponent)}</a></td>"
            f"<td><div class='meter'><div class='track'><div class='fill' style='width:{g.chance:.0%}'></div></div>"
            f"<span>{g.chance:.0%}</span></div></td></tr>"
            for g in upcoming.itertuples(index=False)
        )
        next_html = (
            "<div class='scroll'><table><tr><th>Date</th><th>Game</th><th>Chance to win</th></tr>"
            f"{rows}</table></div><p class='note'>Both teams at full strength. The pick itself is made in the "
            "3 hours before tip-off, with the injury report.</p>"
        )
    else:
        next_html = "<p class='note'>No games scheduled.</p>"
    body = f"""<section class="hero"><div class="kicker"><a href="../teams.html">All teams</a></div>
<h1>{name}</h1>
<div class="tiles">{tile_html}</div></section>
<section class="card"><h2>Elo rating this season</h2>
{elo_html}
<p class="note">Elo rises with wins and falls with losses, more for bigger margins and surprises. Hover for each game.</p>
</section>
<section class="card"><h2>Next games</h2>{next_html}</section>
<section class="card"><h2>Playoff and title chances over time</h2>{odds_html}</section>
<section class="card"><h2>Rotation</h2>
<p class="note">Each player's expected contribution to the next game, in points of lineup value: recent minutes times his
play-by-play rating above a replacement player.</p>{roster_html}</section>
<section class="card"><h2>The model's picks for {name}</h2>{picks_html}</section>"""
    return layout.page(f"{team}: NBA win probabilities", body, "teams.html", root="../", now=now,
                       scripts=f"<script>{TEAM_JS}</script>")  # fmt: skip
