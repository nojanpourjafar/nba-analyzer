"""One page per team on the live site (docs/teams/TEAM.html).

Each page shows the team's Elo rating through the season (hover for each game), its record and
season projection, its rotation with each player's lineup value and injury status, and every
prediction the model has logged for its games, with the result.
"""

from __future__ import annotations

import json
from datetime import datetime
from html import escape

import pandas as pd

from nba_analyzer.dashboard import REPO, STYLE

TEAM_JS = """
(() => {
  const data = JSON.parse(document.getElementById("elo-data").textContent);
  const svg = document.getElementById("elo-chart"), tip = document.getElementById("elo-tip");
  const line = document.getElementById("elo-cross");
  if (!svg || !data.x.length) return;
  svg.addEventListener("pointermove", (evt) => {
    const box = svg.getBoundingClientRect();
    const sx = (evt.clientX - box.left) * (data.width / box.width);
    let i = 0;
    data.x.forEach((x, j) => { if (Math.abs(x - sx) < Math.abs(data.x[i] - sx)) i = j; });
    line.setAttribute("x1", data.x[i]); line.setAttribute("x2", data.x[i]); line.style.display = "";
    tip.replaceChildren();
    const value = document.createElement("b"); value.textContent = "Elo " + data.elo[i];
    const label = document.createElement("div"); label.textContent = data.label[i];
    tip.append(value, label);
    tip.style.display = "block";
    tip.style.left = Math.min(data.x[i] * box.width / data.width + 12, box.width - tip.offsetWidth) + "px";
    tip.style.top = "8px";
  });
  svg.addEventListener("pointerleave", () => { tip.style.display = "none"; line.style.display = "none"; });
})();
"""


def _elo_chart(points: pd.DataFrame, width: int = 760, height: int = 240) -> tuple[str, dict]:
    """points: elo and label per step (going into each game, then now). One line, hover readout."""
    left, right, top, bottom = 48, 20, 12, 28
    lo = min(points["elo"].min(), 1500) - 20
    hi = max(points["elo"].max(), 1500) + 20
    lo, hi = 50 * (lo // 50), 50 * (hi // 50 + 1)
    n = len(points)
    xs = [left + i / max(n - 1, 1) * (width - left - right) for i in range(n)]

    def sy(v):
        return top + (1 - (v - lo) / (hi - lo)) * (height - top - bottom)

    parts = []
    for t in range(int(lo), int(hi) + 1, 50):
        parts.append(
            f'<line x1="{left}" x2="{width - right}" y1="{sy(t):.1f}" y2="{sy(t):.1f}" stroke="var(--grid)"/>'
            f'<text x="{left - 8}" y="{sy(t) + 4:.1f}" text-anchor="end">{t}</text>'
        )
    parts.append(
        f'<line x1="{left}" x2="{width - right}" y1="{sy(1500):.1f}" y2="{sy(1500):.1f}" stroke="var(--axis)"/>'
        f'<text x="{left + 6}" y="{sy(1500) - 6:.1f}">league average 1500</text>'
    )
    pts = " ".join(f"{x:.1f},{sy(v):.1f}" for x, v in zip(xs, points["elo"], strict=True))
    parts.append(
        f'<polyline points="{pts}" fill="none" stroke="var(--series-1)" stroke-width="2" '
        'stroke-linejoin="round" stroke-linecap="round"/>'
        f'<circle cx="{xs[-1]:.1f}" cy="{sy(points["elo"].iloc[-1]):.1f}" r="4" fill="var(--series-1)" '
        'stroke="var(--surface-1)" stroke-width="2"/>'
        f'<text x="{left}" y="{height - 6}">season start</text>'
        f'<text x="{width - right}" y="{height - 6}" text-anchor="end">now</text>'
        f'<line id="elo-cross" x1="0" x2="0" y1="{top}" y2="{height - bottom}" stroke="var(--axis)" style="display:none"/>'
    )
    svg = (
        f'<svg id="elo-chart" viewBox="0 0 {width} {height}" role="img" aria-label="Elo rating through the '
        f'season, from {points["elo"].iloc[0]:.0f} to {points["elo"].iloc[-1]:.0f}; the table below has every game.">'
        f"{''.join(parts)}</svg>"
    )
    data = {"width": width, "x": [round(x, 1) for x in xs], "elo": [round(float(v)) for v in points["elo"]],
            "label": list(points["label"])}  # fmt: skip
    return svg, data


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
) -> str:
    """The team's page. history: this season's games (date, opponent, home, won, elo going in);
    roster: [{name, value, sit}]; graded / pending: logged predictions involving the team
    (graded with home_pts / away_pts); ranking: {rank, chance}; projection: a season.simulate row."""
    h = history.sort_values(["date", "game_id"])
    wins, losses = int(h["won"].sum()), int((~h["won"]).sum())
    labels = [
        f"{r.date:%b %-d} {'vs' if r.home else '@'} {r.opponent}: {'won' if r.won else 'lost'}"
        for r in h.itertuples(index=False)
    ]
    points = pd.DataFrame({"elo": [*h["elo"], elo_now], "label": [*labels, f"Now, after {wins}-{losses}"]})
    svg, data = _elo_chart(points)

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
    chart_data = json.dumps(data).replace("<", "\\u003c")
    name = escape(team)
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{name}: NBA win probabilities</title>
<style>{STYLE}</style>
</head>
<body>
<div class="viz-root"><main>
<p class="note"><a href="../index.html">&larr; All games and teams</a></p>
<h1>{name}</h1>
<p class="note">Updated {now:%Y-%m-%d %H:%M} ET</p>
<div class="tiles" style="margin-top:16px">{tile_html}</div>
<section class="card"><h2>Elo rating this season</h2>
<div class="chart">{svg}<div class="tip" id="elo-tip"></div></div>
<p class="note">Elo rises with wins and falls with losses, more for bigger margins and surprises. Hover for each game.</p>
</section>
<section class="card"><h2>Rotation</h2>
<p class="note">Each player's expected contribution to the next game, in points of lineup value: recent minutes times his
play-by-play rating above a replacement player.</p>{roster_html}</section>
<section class="card"><h2>The model's picks for {name}</h2>{picks_html}</section>
<p class="note" style="margin-top:20px">How the model works: <a href="{REPO}#readme">README</a>.</p>
</main></div>
<script type="application/json" id="elo-data">{chart_data}</script>
<script>{TEAM_JS}</script>
</body>
</html>
"""
