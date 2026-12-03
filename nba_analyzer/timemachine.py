"""The time machine page (docs/timemachine.html): browse the backtest night by night.

Every game from 2019-20 on, as the model predicted it before tip-off with a model fitted only on
earlier seasons, next to plain Elo and the final score. Built from data/model_predictions.csv by
scripts/build_timemachine.py. Market prices are left out on purpose: the historical odds come
from a dataset without a license and stay out of the repository.
"""

from __future__ import annotations

import json

import pandas as pd

from nba_analyzer import layout

TIME_JS = """
(() => {
  const D = JSON.parse(document.getElementById("tm-data").textContent);
  const $ = (id) => document.getElementById(id);
  const byDate = new Map();
  D.games.forEach((g) => { if (!byDate.has(g[0])) byDate.set(g[0], []); byDate.get(g[0]).push(g); });
  const dates = Array.from(byDate.keys()).sort();
  const pct = (p) => Math.round(p * 100) + "%";
  const ll = (p, y) => -(y ? Math.log(Math.max(p, 1e-9)) : Math.log(Math.max(1 - p, 1e-9)));
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };

  D.seasons.forEach((s) => { const o = el("option", null, s); o.value = s; $("tm-season").append(o); });
  $("tm-date").min = dates[0]; $("tm-date").max = dates[dates.length - 1];

  function nearest(day) {
    const i = dates.findIndex((d) => d >= day);
    return i === -1 ? dates[dates.length - 1] : dates[i];
  }
  function tile(label, value, delta) {
    const t = el("div", "tile"); t.append(el("div", "label", label), el("div", "value", value), el("div", "delta", delta));
    return t;
  }
  function record(games, col) {
    const right = games.filter((g) => (g[col] >= 0.5) === (g[6] > g[7])).length;
    return [right, games.length - right];
  }
  function show(day) {
    day = nearest(day);
    const games = byDate.get(day);
    const season = D.seasons[games[0][1]];
    $("tm-date").value = day; $("tm-season").value = season;
    history.replaceState(null, "", "#" + day);
    const when = new Date(day + "T12:00:00");
    $("tm-title").textContent = when.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric", year: "numeric" });
    const sofar = D.games.filter((g) => g[1] === games[0][1] && g[0] <= day);
    const [mr, mw] = record(games, 4), [er, ew] = record(games, 5);
    const [sr, sw] = record(sofar, 4), [ser, sew] = record(sofar, 5);
    const avg = (col) => sofar.reduce((s, g) => s + ll(g[col], g[6] > g[7]), 0) / sofar.length;
    $("tm-tiles").replaceChildren(
      tile("That night: model", mr + "-" + mw, games.length + " games"),
      tile("That night: Elo only", er + "-" + ew, "same games"),
      tile(season + " to that date", sr + "-" + sw, "Elo " + ser + "-" + sew),
      tile("Log loss to that date", avg(4).toFixed(3), "Elo " + avg(5).toFixed(3) + " · lower is better"),
    );
    const cards = games.map((g) => {
      const home = D.teams[g[2]], away = D.teams[g[3]];
      const pick = g[4] >= 0.5 ? home : away, p = g[4] >= 0.5 ? g[4] : 1 - g[4];
      const elo = pick === home ? g[5] : 1 - g[5];
      const won = (pick === home) === (g[6] > g[7]);
      const card = el("article", "game");
      const top = el("div", "game-top");
      const result = el("span", "result", "Final " + g[7] + "-" + g[6] + " · ");
      result.append(el("span", won ? "ok" : "miss", won ? "✓ right" : "✗ wrong"));
      top.append(el("span", null, season), result);
      const matchup = el("div", "matchup", away); matchup.append(el("span", "at", "at"), document.createTextNode(home));
      const line = el("div", "pick");
      line.append(el("span", "team-name", pick), el("span", "big", pct(p)), el("span", "label", "model's chance"));
      const track = el("div", "track"); const fill = el("div", "fill"); fill.style.width = pct(p); track.append(fill);
      const odds = el("dl", "odds");
      [["Elo", pct(elo)], ["Elo's pick", g[5] >= 0.5 ? home : away], ["Margin", Math.abs(g[6] - g[7]) + " pts"]].forEach(([k, v]) => {
        const d = el("div"); d.append(el("dt", null, k), el("dd", null, v)); odds.append(d);
      });
      card.append(top, matchup, line, track, odds);
      const hurt = [[home, g[8]], [away, g[9]]].filter(([, v]) => v >= 0.3).map(([t, v]) => t + " \\u2212" + v.toFixed(1));
      if (hurt.length) card.append(el("p", "why-text", "Lineup value lost to injuries: " + hurt.join(", ") + " points."));
      if (Math.abs(g[4] - g[5]) >= 0.15) card.append(el("p", "why-text", "The model and Elo disagreed by " + pct(Math.abs(g[4] - g[5])) + "."));
      return card;
    });
    $("tm-games").replaceChildren(...cards);
  }
  const step = (k) => { const i = dates.indexOf($("tm-date").value); show(dates[Math.min(Math.max(i + k, 0), dates.length - 1)]); };
  $("tm-prev").addEventListener("click", () => step(-1));
  $("tm-next").addEventListener("click", () => step(1));
  $("tm-random").addEventListener("click", () => show(dates[Math.floor(Math.random() * dates.length)]));
  $("tm-date").addEventListener("change", () => show($("tm-date").value));
  $("tm-season").addEventListener("change", () => {
    const i = D.seasons.indexOf($("tm-season").value);
    show(D.games.find((g) => g[1] === i)[0]);
  });
  const start = location.hash.slice(1);
  show(/^\\d{4}-\\d{2}-\\d{2}$/.test(start) ? start : D.start);
})();
"""

STYLE = """
.tm-controls { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 14px 0 4px; }
.tm-controls select, .tm-controls input, .tm-controls button { font: inherit; padding: 7px 10px; border-radius: 9px;
  border: 1px solid var(--border); background: var(--surface-1); color: var(--text-primary); }
.tm-controls button { cursor: pointer; }
.tm-controls button:hover { border-color: var(--series-1); }
"""


def time_machine_data(pred: pd.DataFrame, start: str = "2024-12-30") -> dict:
    """Compact data for the page: one row per game, team names by index."""
    g = pred.dropna(subset=["p_model"]).sort_values(["date", "game_id"])
    teams = sorted(set(g["home"]) | set(g["away"]))
    seasons = sorted(g["season"].unique())
    t, s = {name: i for i, name in enumerate(teams)}, {name: i for i, name in enumerate(seasons)}
    loss = {
        side: g.get(f"{side}_loss", pd.Series(0.0, index=g.index)).fillna(0.0) for side in ("home", "away")
    }
    rows = [
        [pd.Timestamp(r.date).strftime("%Y-%m-%d"), s[r.season], t[r.home], t[r.away], round(float(r.p_model), 3),
         round(float(r.p_home), 3), int(r.home_pts), int(r.away_pts), round(float(hl), 1), round(float(al), 1)]
        for r, hl, al in zip(g.itertuples(index=False), loss["home"], loss["away"], strict=True)
    ]  # fmt: skip
    return {"teams": teams, "seasons": seasons, "games": rows, "start": start}


def render_time_machine(pred: pd.DataFrame, start: str = "2024-12-30") -> str:
    data = time_machine_data(pred, start)
    n_games, n_nights = len(data["games"]), len({row[0] for row in data["games"]})
    payload = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    body = f"""<section class="hero"><div class="kicker">Backtest</div><h1>Time machine</h1>
<p class="sub">Any night from {data["seasons"][0]} on, as the model saw it before tip-off: {n_games:,} games on {n_nights:,}
nights, each predicted by a model fitted only on earlier seasons, next to plain Elo and the final score. Every night
has its own link to share.</p>
<div class="tm-controls">
<select id="tm-season" aria-label="Season"></select>
<input id="tm-date" type="date" aria-label="Date">
<button id="tm-prev" type="button">&larr; Previous night</button>
<button id="tm-next" type="button">Next night &rarr;</button>
<button id="tm-random" type="button">Random night</button>
</div></section>
<section class="section"><div class="section-head"><h2 id="tm-title"></h2></div>
<div class="tiles" id="tm-tiles" style="margin-top:0"></div>
<div class="games" id="tm-games" style="margin-top:12px"></div>
<p class="note" style="margin-top:12px">Betting-market prices are not shown night by night: the historical odds come
from a dataset without a license. The model's overall record against the market is in the
<a href="{layout.REPO}#results">results</a>.</p></section>
<script type="application/json" id="tm-data">{payload}</script>"""
    return layout.page(
        "Time machine: the backtest night by night",
        body,
        "timemachine.html",
        description="Browse 7 seasons of NBA predictions night by night, as the model saw each game before tip-off.",
        scripts=f"<script>{TIME_JS}</script>",
        extra_style=STYLE,
    )
