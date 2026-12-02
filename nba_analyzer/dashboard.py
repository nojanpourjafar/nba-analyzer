"""The live paper-trading page (docs/index.html, served by GitHub Pages).

A static page rebuilt by the hourly job from the paper log: today's games with each locked
prediction, the running record against plain Elo, and log loss game by game. Everything is
rendered here in Python, so the page needs no build step; a few lines of JavaScript add the
chart's hover readout. Colors follow the validated palette used by the README charts.
"""

from __future__ import annotations

import json
from datetime import datetime
from html import escape

import numpy as np
import pandas as pd

from nba_analyzer.betting import EDGE, paper_bets, with_market
from nba_analyzer.charts import CHART_JS, line_chart
from nba_analyzer.evaluate import accuracy, log_loss
from nba_analyzer.live import grade, model_spread, spread_text

REPO = "https://github.com/nojanpourjafar/nba-analyzer"
SITE = "https://nojanpourjafar.github.io/nba-analyzer/"
COIN_FLIP = float(np.log(2))  # log loss of always saying 50%

STYLE = """
.viz-root {
  color-scheme: light;
  --page: #f9f9f9; --surface-1: #ffffff; --text-primary: #191919; --text-secondary: #666666;
  --grid: #e7e7e7; --axis: #c2c2c2; --border: rgba(11,11,11,0.10);
  --series-1: #257de0; --series-3: #00b894; --track: #cce3fd;
  --good: #006c10; --bad: #dc3c3d;
}
@media (prefers-color-scheme: dark) {
  .viz-root {
    color-scheme: dark;
    --page: #0b0b0b; --surface-1: #191919; --text-primary: #efefef; --text-secondary: #9c9c9c;
    --grid: #303030; --axis: #474747; --border: rgba(255,255,255,0.10);
    --series-1: #338ced; --series-3: #00a888; --track: #0f4a96;
    --good: #53c556; --bad: #eb6263;
  }
}
* { box-sizing: border-box; }
body { margin: 0; }
.viz-root {
  background: var(--page); color: var(--text-primary); min-height: 100vh;
  font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; padding: 32px 16px 48px;
}
main { max-width: 880px; margin: 0 auto; }
h1 { font-size: 26px; margin: 0 0 4px; font-weight: 650; }
h2 { font-size: 17px; margin: 0 0 12px; font-weight: 600; }
p { margin: 0 0 8px; }
a { color: var(--series-1); }
.sub, .note, th { color: var(--text-secondary); }
.note { font-size: 13px; }
.card {
  background: var(--surface-1); border: 1px solid var(--border); border-radius: 12px;
  padding: 20px; margin-top: 20px;
}
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr)); gap: 12px; }
.tile { background: var(--surface-1); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
.tile .label { color: var(--text-secondary); font-size: 13px; }
.tile .value { font-size: 28px; font-weight: 600; }
.tile .delta { font-size: 13px; color: var(--text-secondary); }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid var(--grid); font-size: 14px; }
th { font-weight: 500; font-size: 13px; }
td.num, th.num { text-align: right; }
.meter { display: flex; align-items: center; gap: 8px; min-width: 150px; }
.track { flex: 1; height: 8px; border-radius: 4px; background: var(--track); overflow: hidden; }
.fill { height: 100%; border-radius: 4px; background: var(--series-1); }
.ok { color: var(--good); font-weight: 600; }
tr.why td { font-size: 12.5px; color: var(--text-secondary); padding-top: 0; border-bottom: 1px solid var(--grid); }
tr:has(+ tr.why) td { border-bottom: none; }
.pill { font-size: 11px; border: 1px solid var(--border); border-radius: 999px; padding: 1px 6px; color: var(--text-secondary); white-space: nowrap; }
.miss { color: var(--bad); font-weight: 600; }
.legend { display: flex; gap: 16px; font-size: 13px; color: var(--text-secondary); margin-bottom: 8px; }
.key { display: inline-block; width: 16px; height: 2px; vertical-align: middle; margin-right: 6px; }
.chart { position: relative; }
.chart svg { width: 100%; height: auto; display: block; overflow: visible; }
.chart text { fill: var(--text-secondary); font-size: 12px; }
.tip {
  position: absolute; pointer-events: none; background: var(--surface-1); border: 1px solid var(--border);
  border-radius: 8px; padding: 6px 10px; font-size: 13px; box-shadow: 0 2px 8px rgba(0,0,0,0.12);
  white-space: nowrap; display: none;
}
.tip b { font-weight: 600; }
details { margin-top: 12px; }
summary { cursor: pointer; color: var(--text-secondary); font-size: 13px; }
.scroll { overflow-x: auto; }
h3.sub-h { font-size: 15px; font-weight: 600; margin: 18px 0 8px; }
a.team { color: inherit; text-decoration: none; border-bottom: 1px dotted var(--axis); }
.tile .headline { font-size: 18px; font-weight: 600; margin: 2px 0; }
.mu-controls { display: flex; flex-wrap: wrap; gap: 12px; align-items: center; margin: 8px 0 12px; }
.mu-controls select { font: inherit; padding: 4px 6px; border-radius: 6px; border: 1px solid var(--border);
  background: var(--surface-1); color: var(--text-primary); }
.mu-track { height: 12px; border-radius: 6px; }
.mu-headline { font-size: 20px; font-weight: 600; margin: 8px 0 2px; }
.mu-rosters { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; margin-top: 12px; }
.mu-head { font-weight: 600; margin-bottom: 4px; }
.mu-player { display: flex; gap: 8px; align-items: baseline; font-size: 14px; padding: 2px 0; cursor: pointer; }
@media (max-width: 600px) {
  .viz-root { padding: 20px 10px 40px; }
  .card { padding: 14px; }
  th, td { padding: 8px 4px; font-size: 13px; }
  .meter { min-width: 0; }
  .track { display: none; }
  .chart { overflow-x: auto; }
  .chart svg { min-width: 560px; }
}
"""

HOVER = """
(() => {
  const data = JSON.parse(document.getElementById("chart-data").textContent);
  const svg = document.getElementById("chart");
  const tip = document.getElementById("chart-tip");
  const line = document.getElementById("crosshair");
  if (!svg || !data.x.length) return;
  function show(evt) {
    const box = svg.getBoundingClientRect();
    const sx = (evt.clientX - box.left) * (data.width / box.width);
    let i = 0;
    data.x.forEach((x, j) => { if (Math.abs(x - sx) < Math.abs(data.x[i] - sx)) i = j; });
    line.setAttribute("x1", data.x[i]); line.setAttribute("x2", data.x[i]);
    line.style.display = "";
    tip.replaceChildren();
    const head = document.createElement("div");
    head.textContent = data.label[i];
    tip.append(head);
    [["Model", data.model[i], "var(--series-1)"], ["Elo only", data.elo[i], "var(--series-3)"]].forEach(([name, v, c]) => {
      const row = document.createElement("div");
      const key = document.createElement("span"); key.className = "key"; key.style.background = c;
      const val = document.createElement("b"); val.textContent = v.toFixed(3);
      row.append(key, val, document.createTextNode(" " + name));
      tip.append(row);
    });
    tip.style.display = "block";
    const left = data.x[i] * box.width / data.width;
    tip.style.left = Math.min(left + 12, box.width - tip.offsetWidth) + "px";
    tip.style.top = "8px";
  }
  function hide() { tip.style.display = "none"; line.style.display = "none"; }
  svg.addEventListener("pointermove", show);
  svg.addEventListener("pointerleave", hide);
})();
"""


def _pick(row) -> tuple[str, float]:
    """The favoured team and the model's probability that it wins."""
    if row["p_home"] >= 0.5:
        return row["home"], row["p_home"]
    return row["away"], 1 - row["p_home"]


def _meter(p: float) -> str:
    return (
        f'<div class="meter"><div class="track"><div class="fill" style="width:{p:.0%}"></div></div>'
        f"<span>{p:.0%}</span></div>"
    )


def _tip(tipoffs: dict, game_id: str) -> str:
    t = tipoffs.get(game_id)
    return "" if t is None or pd.isna(t) else f"{pd.Timestamp(t):%-I:%M %p}"


def _why(r, team: str, reason) -> str:
    """One sentence on how the model got from team results to its final chance for `team`."""
    if reason is None:
        return ""

    def chance(p):
        return p if team == r["home"] else 1 - p

    steps = (
        f"Results and home court: {chance(reason['p_results']):.0%} &rarr; full rosters: "
        f"{chance(reason['p_rosters']):.0%} &rarr; tonight's injury report: {chance(reason['p_home']):.0%}"
    )
    out = [
        f"{escape(side)} without {escape(str(names))}"
        for side, names in ((r["home"], reason["home_out"]), (r["away"], reason["away_out"]))
        if isinstance(names, str) and names
    ]
    detail = ". " + "; ".join(out) if out else ""
    return f"<tr class='why'><td></td><td colspan='6'>Why {escape(team)}: {steps}{detail}.</td></tr>"


def _today_table(
    locked: pd.DataFrame,
    waiting: pd.DataFrame,
    tipoffs: dict,
    at_pick: dict,
    reasons: dict | None = None,
    market_spreads: dict | None = None,
) -> str:
    reasons, market_spreads = reasons or {}, market_spreads or {}
    rows = []
    for _, r in locked.iterrows():
        team, p = _pick(r)
        elo = r["p_elo"] if team == r["home"] else 1 - r["p_elo"]
        market = at_pick.get(r["game_id"])
        if market is None or pd.isna(market):
            market_cell = "<td class='num note'>&mdash;</td>"
        else:
            m = market if team == r["home"] else 1 - market
            bet = " <span class='pill'>paper bet</span>" if p - m >= EDGE else ""
            market_cell = f"<td class='num'>{m:.0%}{bet}</td>"
        line = market_spreads.get(r["game_id"])
        book = (
            ""
            if line is None or pd.isna(line)
            else f" <span class='note'>(market {spread_text(r['home'], r['away'], line)})</span>"
        )
        spread_cell = (
            f"<td class='num'>{spread_text(r['home'], r['away'], model_spread(r['p_home']))}{book}</td>"
        )
        rows.append(
            (
                _tip(tipoffs, r["game_id"]),
                f"<tr><td>{_tip(tipoffs, r['game_id'])}</td><td>{escape(r['away'])} @ {escape(r['home'])}</td>"
                f"<td><b>{escape(team)}</b></td><td>{_meter(p)}</td><td class='num'>{elo:.0%}</td>{market_cell}{spread_cell}</tr>"
                + _why(r, team, reasons.get(r["game_id"])),
            )
        )
    for _, r in waiting.iterrows():
        rows.append(
            (
                _tip(tipoffs, r["game_id"]),
                f"<tr><td>{_tip(tipoffs, r['game_id'])}</td><td>{escape(r['away'])} @ {escape(r['home'])}</td>"
                "<td colspan='5' class='note'>Predicted in the 3 hours before tip-off</td></tr>",
            )
        )
    if not rows:
        return "<p class='note'>No games today.</p>"
    head = (
        "<tr><th>Tip-off (ET)</th><th>Game</th><th>Model pick</th><th>Model chance</th>"
        "<th class='num'>Elo's chance</th><th class='num'>Market's chance</th><th class='num'>Spread</th></tr>"
    )
    body = "".join(html for _, html in rows)
    return f"<div class='scroll'><table>{head}{body}</table></div>"


def _chart(graded: pd.DataFrame, width: int = 760, height: int = 260) -> tuple[str, dict]:
    """Running log loss, model vs Elo, as an SVG line chart plus the data for the hover layer."""
    y = graded["home_win"].to_numpy()
    n = len(graded)
    steps = np.arange(1, n + 1)

    def running(p):
        p = np.clip(p, 1e-12, 1 - 1e-12)
        return np.cumsum(-(y * np.log(p) + (1 - y) * np.log(1 - p))) / steps

    model, elo = running(graded["p_home"].to_numpy()), running(graded["p_elo"].to_numpy())
    left, right, top, bottom = 44, 92, 12, 32
    top_value = max(1.0, float(np.ceil(max(model.max(), elo.max()) * 5) / 5))
    xs = left + (steps - 1) / max(n - 1, 1) * (width - left - right) if n > 1 else np.array([left + 0.0])

    def sy(v):
        return top + (1 - v / top_value) * (height - top - bottom)

    parts = []
    ticks = np.round(np.arange(0, top_value + 1e-9, 0.2), 1)
    for t in ticks:
        parts.append(
            f'<line x1="{left}" x2="{width - right}" y1="{sy(t):.1f}" y2="{sy(t):.1f}" stroke="var(--grid)"/>'
            f'<text x="{left - 8}" y="{sy(t) + 4:.1f}" text-anchor="end">{t:.1f}</text>'
        )
    parts.append(
        f'<line x1="{left}" x2="{width - right}" y1="{sy(COIN_FLIP):.1f}" y2="{sy(COIN_FLIP):.1f}" '
        f'stroke="var(--axis)"/><text x="{left + 6}" y="{sy(COIN_FLIP) - 6:.1f}">coin flip 0.693</text>'
    )
    parts.append(
        f'<line x1="{left}" x2="{width - right}" y1="{sy(0):.1f}" y2="{sy(0):.1f}" stroke="var(--axis)"/>'
        f'<text x="{left}" y="{height - 8}">game 1</text>'
        f'<text x="{width - right}" y="{height - 8}" text-anchor="end">game {n}</text>'
    )
    ends = sorted(
        [(model[-1], "Model", "var(--series-1)", model), (elo[-1], "Elo only", "var(--series-3)", elo)]
    )
    for v, _name, color, series in ends:
        pts = " ".join(f"{x:.1f},{sy(s):.1f}" for x, s in zip(xs, series, strict=True))
        parts.append(
            f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="2" '
            'stroke-linejoin="round" stroke-linecap="round"/>'
            f'<circle cx="{xs[-1]:.1f}" cy="{sy(v):.1f}" r="4" fill="{color}" stroke="var(--surface-1)" stroke-width="2"/>'
        )
    # End labels; when the two lines finish close together, keep them apart.
    (lo, lo_name, *_), (hi, hi_name, *_) = ends
    lo_y, hi_y = sy(lo), sy(hi)
    if lo_y - hi_y < 16:
        mid = (lo_y + hi_y) / 2
        lo_y, hi_y = mid + 8, mid - 8
    for v, name, label_y in ((lo, lo_name, lo_y), (hi, hi_name, hi_y)):
        parts.append(f'<text x="{xs[-1] + 10:.1f}" y="{label_y + 4:.1f}">{name} {v:.3f}</text>')
    parts.append(
        f'<line id="crosshair" x1="0" x2="0" y1="{top}" y2="{sy(0):.1f}" stroke="var(--axis)" style="display:none"/>'
    )
    svg = (
        f'<svg id="chart" viewBox="0 0 {width} {height}" role="img" aria-label="Running log loss of the model '
        f'and of Elo over {n} graded games; the table below has every game.">{"".join(parts)}</svg>'
    )
    labels = [
        f"Game {i}: {r['away']} @ {r['home']}, {r['date']}"
        for i, (_, r) in enumerate(graded.iterrows(), start=1)
    ]
    data = {
        "width": width,
        "x": [round(float(x), 1) for x in xs],
        "model": [round(float(v), 4) for v in model],
        "elo": [round(float(v), 4) for v in elo],
        "label": labels,
    }
    return svg, data


def _results_table(graded: pd.DataFrame) -> str:
    rows = []
    for _, r in graded.sort_values(["date", "game_id"], ascending=False).iterrows():
        team, p = _pick(r)
        winner = r["home"] if r["home_win"] else r["away"]
        right = team == winner
        mark = "<span class='ok'>✓ right</span>" if right else "<span class='miss'>✗ wrong</span>"
        rows.append(
            f"<tr><td>{escape(str(r['date']))}</td><td>{escape(r['away'])} @ {escape(r['home'])}</td>"
            f"<td class='num'>{int(r['away_pts'])}-{int(r['home_pts'])}</td>"
            f"<td><b>{escape(team)}</b> {p:.0%}</td><td>{mark}</td></tr>"
        )
    head = "<tr><th>Date</th><th>Game</th><th class='num'>Score</th><th>Model pick</th><th>Result</th></tr>"
    return f"<div class='scroll'><table>{head}{''.join(rows)}</table></div>"


def _market_section(graded: pd.DataFrame, market: pd.DataFrame) -> str:
    """Model, Elo and the market on the same graded games, plus the rule for paper bets."""
    both = with_market(graded, market) if len(market) else pd.DataFrame()
    if both.empty:
        return ""
    y = both["home_win"].to_numpy()
    rows = [
        ("Model", both["p_home"]),
        ("Elo only", both["p_elo"]),
        ("Market when the pick was locked", both["p_pick"]),
    ]
    body = "".join(
        f"<tr><td>{name}</td><td class='num'>{accuracy(p.to_numpy(), y):.1%}</td>"
        f"<td class='num'>{log_loss(p.to_numpy(), y):.3f}</td></tr>"
        for name, p in rows
    )
    closed = both.dropna(subset=["p_close"])
    if len(closed):
        yc = closed["home_win"].to_numpy()
        body += (
            f"<tr><td>Market at tip-off ({len(closed)} games)</td>"
            f"<td class='num'>{accuracy(closed['p_close'].to_numpy(), yc):.1%}</td>"
            f"<td class='num'>{log_loss(closed['p_close'].to_numpy(), yc):.3f}</td></tr>"
        )
    return (
        f"<section class='card'><h2>Against the betting market ({len(both)} games)</h2>"
        "<div class='scroll'><table><tr><th></th><th class='num'>Right</th><th class='num'>Log loss</th></tr>"
        f"{body}</table></div>"
        f"<p class='note'>DraftKings moneylines with the bookmaker's margin removed, recorded by the same job "
        f"before tip-off. Paper bets: 1 unit wherever the model's chance beats the market's by {EDGE:.0%} or "
        "more, at the line when the pick was locked. The backtest found no edge over the market, so they "
        "are expected to lose slowly; they're here to measure that, not to recommend betting.</p>"
        f"{_bets_chart(graded, market)}</section>"
    )


def _bets_chart(graded: pd.DataFrame, market: pd.DataFrame) -> str:
    """Running profit and loss of the paper bets, in units, bet by bet."""
    bets = paper_bets(graded, market)
    if len(bets) < 2:
        return ""
    bets = bets.sort_values(["date", "game_id"]).reset_index(drop=True)
    units = bets["profit"].cumsum().round(2).tolist()
    labels = [
        f"Bet {i}: {r.team} {'won' if r.won else 'lost'} ({r.date})"
        for i, r in enumerate(bets.itertuples(), 1)
    ]
    top = max(1.0, max(abs(u) for u in units))
    step = 1 if top <= 5 else 5 if top <= 25 else 10
    lim = step * (int(top // step) + 1)
    series = [
        {"name": "units", "values": units, "color": "var(--series-1)", "text": [f"{u:+.2f}" for u in units]}
    ]
    chart = line_chart(series, labels, -lim, lim, list(range(-lim, lim + 1, step)), lambda t: f"{t:+g}",
                       (0, "break-even"), f"Paper bets' running profit: {units[-1]:+.2f} units after {len(units)} bets")  # fmt: skip
    return "<h3 class='sub-h'>Paper bets, running profit in units</h3>" + chart


def _calibration(graded: pd.DataFrame, minimum: int = 50) -> str:
    """When the model said X%, how often was it right? Shown once enough games are graded."""
    if len(graded) < minimum:
        return (
            f"<p class='note'>A calibration check (when the model says 70%, does that team win about 70% "
            f"of the time?) appears after {minimum} graded games; {len(graded)} so far.</p>"
        )
    conf = graded["p_home"].where(graded["p_home"] >= 0.5, 1 - graded["p_home"])
    right = (graded["p_home"] >= 0.5) == (graded["home_win"] == 1)
    bins = pd.cut(
        conf, [0.5, 0.6, 0.7, 0.8, 1.0], include_lowest=True, labels=["50-60%", "60-70%", "70-80%", "80%+"]
    )
    table = pd.DataFrame({"bin": bins, "conf": conf, "right": right}).groupby("bin", observed=True)
    rows = "".join(
        f"<tr><td>{b}</td><td class='num'>{len(g)}</td><td class='num'>{g['conf'].mean():.0%}</td>"
        f"<td class='num'>{g['right'].mean():.0%}</td></tr>"
        for b, g in table
    )
    return (
        "<div class='scroll'><table><tr><th>Model's chance for its pick</th><th class='num'>Games</th>"
        "<th class='num'>Average chance</th><th class='num'>Actually won</th></tr>"
        f"{rows}</table></div><p class='note'>Well calibrated means the last two columns match. Small bins are noisy.</p>"
    )


def _team_link(team: str) -> str:
    return f"<a class='team' href='teams/{escape(team)}.html'>{escape(team)}</a>"


def _headlines(locked: pd.DataFrame, at_pick: dict, why: dict) -> str:
    """Tonight's two stories: the closest game, and where the model and the market differ most."""
    if locked.empty:
        return ""
    cards = []
    close = locked.loc[(locked["p_home"] - 0.5).abs().idxmin()]
    team = close["home"] if close["p_home"] >= 0.5 else close["away"]
    p = max(close["p_home"], 1 - close["p_home"])
    cards.append(("Closest game tonight", f"{escape(close['away'])} @ {escape(close['home'])}",
                  f"The model gives {escape(team)} just {p:.0%}."))  # fmt: skip
    priced = locked[locked["game_id"].map(lambda g: g in at_pick and not pd.isna(at_pick[g]))]
    if len(priced):
        gaps = (priced["p_home"] - priced["game_id"].map(at_pick)).abs()
        g = priced.loc[gaps.idxmax()]
        m = at_pick[g["game_id"]]
        side = g["home"] if g["p_home"] > m else g["away"]
        model_side = g["p_home"] if side == g["home"] else 1 - g["p_home"]
        market_side = m if side == g["home"] else 1 - m
        reason = why.get(g["game_id"])
        detail = ""
        if reason is not None:
            out = [f"{escape(t)} without {escape(str(n))}" for t, n in ((g["home"], reason["home_out"]),
                   (g["away"], reason["away_out"])) if isinstance(n, str) and n]  # fmt: skip
            detail = " " + "; ".join(out) + "." if out else ""
        cards.append(("Biggest disagreement with the market", f"{escape(g['away'])} @ {escape(g['home'])}",
                      f"Model {model_side:.0%} for {escape(side)}, market {market_side:.0%}.{detail}"))  # fmt: skip
    body = "".join(
        f"<div class='tile'><div class='label'>{label}</div><div class='headline'>{game}</div>"
        f"<div class='delta'>{text}</div></div>"
        for label, game, text in cards
    )
    return f"<div class='tiles' style='margin-top:12px'>{body}</div>"


def _pct(p: float) -> str:
    return "&lt;1%" if 0 < p < 0.005 else ">99%" if 0.995 <= p < 1 else f"{p:.0%}"


def _projections_section(proj: pd.DataFrame) -> str:
    """Projected records and playoff / title chances, one table per conference."""
    tables = []
    for conf in ("East", "West"):
        c = proj[proj["conference"] == conf].sort_values("proj_wins", ascending=False)
        rows = "".join(
            f"<tr><td><b>{_team_link(r.team)}</b></td><td class='num'>{r.wins}-{r.losses}</td>"
            f"<td class='num'>{r.proj_wins:.0f}-{r.proj_losses:.0f}</td>"
            f"<td class='num note'>{r.wins_lo:.0f}-{r.wins_hi:.0f}</td>"
            f"<td class='num'>{'' if pd.isna(r.schedule_rank) else int(r.schedule_rank)}</td>"
            f"<td class='num'>{_pct(r.p_playoffs)}</td><td class='num'>{_pct(r.p_conf)}</td>"
            f"<td class='num'>{_pct(r.p_title)}</td></tr>"
            for r in c.itertuples(index=False)
        )
        head = (
            f"<tr><th>{conf}</th><th class='num'>Now</th><th class='num'>Projected</th>"
            "<th class='num'>Wins, 80% range</th><th class='num'>Schedule</th><th class='num'>Playoffs</th>"
            "<th class='num'>Conference</th>"
            "<th class='num'>Title</th></tr>"
        )
        tables.append(f"<div class='scroll'><table>{head}{rows}</table></div>")
    return (
        "<section class='card'><h2>Season projections</h2>"
        "<p class='note'>The rest of the season, the play-in and the playoffs, simulated 10,000 times with the "
        "model's win probabilities (each team at full strength, with its strength allowed to drift over the "
        "season). Playoffs includes getting in through the play-in. Schedule ranks how hard each team's "
        "remaining games are (1 = hardest). Tested on five past seasons from "
        "December 1: final win totals missed by 5.5 wins on average, against 6.4 for extrapolating each "
        "team's pace. NBA Cup knockout games are added once their teams are known.</p>"
        + "<div style='height:8px'></div>".join(tables)
        + "</section>"
    )


MATCHUP_JS = """
(() => {
  const el = document.getElementById("matchup-data");
  if (!el) return;
  const D = JSON.parse(el.textContent);
  const $ = (id) => document.getElementById(id);
  const home = $("mu-home"), away = $("mu-away"), neutral = $("mu-neutral");
  const sig = (x) => 1 / (1 + Math.exp(-x));
  const pct = (p) => Math.round(p * 100) + "%";
  const state = {};  // team -> per-player chance of playing

  function fillTeams(select, chosen) {
    Object.keys(D.teams).forEach((t) => {
      const o = document.createElement("option"); o.value = t; o.textContent = t;
      if (t === chosen) o.selected = true;
      select.append(o);
    });
  }
  function roster(team, box) {
    box.replaceChildren();
    const head = document.createElement("div"); head.className = "mu-head"; head.textContent = team + " rotation";
    box.append(head);
    if (!state[team]) state[team] = D.teams[team].players.map((p) => 1 - p.sit);
    D.teams[team].players.forEach((p, i) => {
      const row = document.createElement("label"); row.className = "mu-player";
      const cb = document.createElement("input"); cb.type = "checkbox";
      const play = state[team][i];
      cb.checked = play >= 0.999; cb.indeterminate = play > 0.001 && play < 0.999;
      cb.addEventListener("change", () => { state[team][i] = cb.checked ? 1 : 0; update(); });
      const name = document.createElement("span"); name.textContent = p.name;
      const tag = document.createElement("span"); tag.className = "note";
      tag.textContent = " " + p.value.toFixed(1) + (p.sit >= 0.95 ? " · out on the report" : p.sit > 0 ? " · " + pct(p.sit) + " to sit" : "");
      row.append(cb, name, tag);
      box.append(row);
    });
  }
  function update() {
    const h = home.value, a = away.value, w = D.weights;
    const lineup = (t) => D.teams[t].players.reduce((s, p, i) => s + p.value * state[t][i], 0);
    const full = (t) => D.teams[t].players.reduce((s, p) => s + p.value, 0);
    const edge = neutral.checked ? 0 : D.home_adv;
    const base = (neutral.checked ? 0 : w.const) + w.elo * (D.teams[h].elo + edge - D.teams[a].elo) / D.elo_per_point / 10;
    const pResults = sig(base), pRosters = sig(base + w.lineup * (full(h) - full(a)));
    const p = sig(base + w.lineup * (lineup(h) - lineup(a)));
    $("mu-fill").style.width = pct(p);
    $("mu-headline").textContent = h + " " + pct(p) + " · " + a + " " + pct(1 - p);
    $("mu-steps").textContent = "Chance for " + h + ": results and " + (neutral.checked ? "a neutral court " : "home court ") +
      pct(pResults) + " → full rosters " + pct(pRosters) + " → with the players above " + pct(p) + ".";
  }
  function redraw() { roster(away.value, $("mu-away-roster")); roster(home.value, $("mu-home-roster")); update(); }
  fillTeams(home, el.dataset.home); fillTeams(away, el.dataset.away);
  [home, away].forEach((s) => s.addEventListener("change", redraw));
  neutral.addEventListener("change", update);
  redraw();
})();
"""


def _matchup_section(data: dict, home: str, away: str) -> str:
    """An interactive panel: any two teams, any players in or out, the model's chance live."""
    # JSON's own escape for "<", so no name can close the script tag; the browser parses it back intact.
    payload = json.dumps(data).replace("<", "\\u003c")
    return (
        "<section class='card'><h2>Try a matchup</h2>"
        "<p class='note'>Pick two teams and tick who plays. This reruns the model with today's ratings and "
        "fitted weights (without back-to-back fatigue). Players start from the latest injury report; a "
        "half-ticked box means he might sit. The number next to each name is his lineup value in points.</p>"
        "<div class='mu-controls'>"
        "<label>Away <select id='mu-away'></select></label><span class='note'>at</span>"
        "<label>Home <select id='mu-home'></select></label>"
        "<label><input type='checkbox' id='mu-neutral'> Neutral court</label></div>"
        "<div class='mu-result'><div class='track mu-track'><div class='fill' id='mu-fill'></div></div>"
        "<div id='mu-headline' class='mu-headline'></div><div id='mu-steps' class='note'></div></div>"
        "<div class='mu-rosters'><div id='mu-away-roster'></div><div id='mu-home-roster'></div></div>"
        f"<script type='application/json' id='matchup-data' data-home='{escape(home)}' data-away='{escape(away)}'>"
        f"{payload}</script></section>"
    )


def _rankings_table(rankings: pd.DataFrame) -> str:
    rows = []
    for i, r in enumerate(rankings.itertuples(index=False), start=1):
        out = ", ".join(f"{escape(name)} ({value:.1f})" for name, value in r.out)
        if r.lost >= 0.3 and len(r.out) == 0:
            out = f"{r.lost:.1f} pts in doubt"
        rows.append(
            f"<tr><td class='num'>{i}</td><td><b>{_team_link(r.team)}</b></td><td>{_meter(r.chance)}</td>"
            f"<td class='num'>{r.elo:.0f}</td><td class='note'>{out or '&mdash;'}</td></tr>"
        )
    head = (
        "<tr><th class='num'>#</th><th>Team</th><th>Chance vs an average team</th>"
        "<th class='num'>Elo</th><th>Likely out (points of lineup value)</th></tr>"
    )
    return f"<div class='scroll'><table>{head}{''.join(rows)}</table></div>"


def render(
    log: pd.DataFrame,
    games: pd.DataFrame,
    today_games: pd.DataFrame,
    tipoffs: dict,
    now: datetime,
    rankings: pd.DataFrame | None = None,
    market: pd.DataFrame | None = None,
    projections: pd.DataFrame | None = None,
    reasons: pd.DataFrame | None = None,
    matchup: dict | None = None,
) -> str:
    """The full page. today_games: today's schedule (game_id, home, away); tipoffs: game_id -> ET time;
    rankings: live.power_rankings output; market: the market log (betting.log_market);
    projections: season.simulate output; reasons: the explanation log (live.log_reasons). Sections
    without data are left out."""
    log = log.assign(game_id=log["game_id"].astype(str))
    graded = grade(log, games).sort_values(["date", "game_id"]).reset_index(drop=True)
    today_ids = set(today_games["game_id"].astype(str))
    locked = log[log["game_id"].isin(today_ids) & ~log["game_id"].isin(graded["game_id"])]
    waiting = today_games[~today_games["game_id"].astype(str).isin(log["game_id"])].assign(
        game_id=lambda d: d["game_id"].astype(str)
    )
    order = {g: tipoffs.get(g) for g in today_ids}
    locked = locked.assign(_t=locked["game_id"].map(order)).sort_values("_t")
    waiting = waiting.assign(_t=waiting["game_id"].map(order)).sort_values("_t")

    if market is None:
        market = pd.DataFrame(columns=["game_id", "kind", "p_market", "home_ml", "away_ml"])
    market = market.assign(game_id=market["game_id"].astype(str))
    picks = market[market["kind"] == "at_pick"].drop_duplicates("game_id")
    at_pick = dict(zip(picks["game_id"], picks["p_market"], strict=True))
    market_spreads = (
        dict(zip(picks["game_id"], picks["home_spread"], strict=True)) if "home_spread" in picks else {}
    )
    vs_market = _market_section(graded, market)

    why = {}
    if reasons is not None and len(reasons):
        why = (
            reasons.assign(game_id=reasons["game_id"].astype(str))
            .drop_duplicates("game_id")
            .set_index("game_id")
        )
        why = {gid: row for gid, row in why.iterrows()}

    matchup_html = ""
    if matchup and len(matchup.get("teams", {})) >= 2:
        first = locked.iloc[0] if len(locked) else waiting.iloc[0] if len(waiting) else None
        teams = sorted(matchup["teams"])
        home, away = (first["home"], first["away"]) if first is not None else (teams[0], teams[1])
        if home not in matchup["teams"] or away not in matchup["teams"]:
            home, away = teams[0], teams[1]
        matchup_html = _matchup_section(matchup, home, away)

    power = ""
    if rankings is not None and len(rankings):
        power = (
            "<section class='card'><h2>Power rankings</h2>"
            "<p class='note'>Each team's chance to beat an average team on a neutral court, from the model's "
            "own inputs: Elo (results so far) and lineup strength (player ratings, with the latest injury "
            "report). Players likely to sit are listed with the lineup value they take with them, in points "
            "per game.</p>"
            f"{_rankings_table(rankings)}</section>"
        )

    if len(graded):
        y = graded["home_win"].to_numpy()
        acc = accuracy(graded["p_home"].to_numpy(), y)
        right = round(acc * len(graded))
        ll, ll_elo = log_loss(graded["p_home"].to_numpy(), y), log_loss(graded["p_elo"].to_numpy(), y)
        better = "better" if ll < ll_elo else "worse"
        tiles = (
            f"<div class='tile'><div class='label'>Games graded</div><div class='value'>{len(graded)}</div></div>"
            f"<div class='tile'><div class='label'>Model record</div><div class='value'>{right}-{len(graded) - right}</div>"
            f"<div class='delta'>{acc:.1%} right</div></div>"
            f"<div class='tile'><div class='label'>Model log loss</div><div class='value'>{ll:.3f}</div>"
            f"<div class='delta'>Elo only {ll_elo:.3f} ({better}; lower is better)</div></div>"
        )
        bets = paper_bets(graded, market)
        if len(bets):
            won, units = int(bets["won"].sum()), bets["profit"].sum()
            closed = bets.dropna(subset=["beat_close"])
            beat = (
                f" · beat the close {int(closed['beat_close'].sum())} of {len(closed)}" if len(closed) else ""
            )
            tiles += (
                f"<div class='tile'><div class='label'>Paper bets</div><div class='value'>{units:+.2f} u</div>"
                f"<div class='delta'>{won}-{len(bets) - won}{beat}</div></div>"
            )
        svg, data = _chart(graded)
        record = (
            "<section class='card'><h2>Log loss so far, game by game</h2>"
            "<div class='legend'><span><span class='key' style='background:var(--series-1)'></span>Model</span>"
            "<span><span class='key' style='background:var(--series-3)'></span>Elo only</span></div>"
            f"<div class='chart'>{svg}<div class='tip' id='chart-tip'></div></div>"
            "<p class='note'>Running average; lower is better. A coin flip scores 0.693. A few dozen games "
            "are mostly luck: the backtest needed thousands to separate the model from Elo.</p>"
            f"<h3 class='sub-h'>Calibration</h3>{_calibration(graded)}"
            f"<details><summary>Every graded game</summary>{_results_table(graded)}</details></section>"
        )
        chart_data = json.dumps(data).replace("</", "<\\/")
    else:
        tiles = "<div class='tile'><div class='label'>Games graded</div><div class='value'>0</div></div>"
        record, chart_data = "", json.dumps({"x": []})

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NBA win probabilities: live paper trading</title>
<meta name="description" content="Live NBA win probabilities from an Elo + play-by-play player model, locked before every game.">
<meta property="og:type" content="website">
<meta property="og:title" content="NBA win probabilities, live">
<meta property="og:description" content="Every NBA game predicted before tip-off from team results, play-by-play player ratings and the official injury report, with the reasoning, the betting market's price and a public record.">
<meta property="og:url" content="{SITE}">
<meta property="og:image" content="{SITE}figures/preview.png">
<meta name="twitter:card" content="summary_large_image">
<style>{STYLE}</style>
</head>
<body>
<div class="viz-root"><main>
<h1>NBA win probabilities, live</h1>
<p class="sub">Every game this season is predicted in the 3 hours before tip-off and committed to
<a href="{REPO}">the repository</a> before it starts, so the record can't be edited after the fact.
Elo plus player ratings from play-by-play data and the latest injury report.
Paper trading only.</p>
<p class="note">Updated {now:%Y-%m-%d %H:%M} ET &middot; <a href="players.html">Player ratings</a></p>
<div class="tiles" style="margin-top:16px">{tiles}</div>
{_headlines(locked, at_pick, why)}
<section class="card"><h2>Today, {now:%A %B %-d}</h2>{_today_table(locked, waiting, tipoffs, at_pick, why, market_spreads)}</section>
{vs_market}
{power}
{_projections_section(projections) if projections is not None and len(projections) else ""}
{matchup_html}
{record}
<p class="note" style="margin-top:20px">How it works, the backtest on 7,035 games and its limits:
<a href="{REPO}#readme">README</a>. Raw log: <a href="{REPO}/blob/main/predictions/paper_log.csv">paper_log.csv</a>.
Data: sportsdataverse (CC BY 4.0); injury reports from the NBA; odds from DraftKings via ESPN.
JSON feed: <a href="api/today.json">today.json</a>, <a href="api/teams.json">teams.json</a>.</p>
</main></div>
<script type="application/json" id="chart-data">{chart_data}</script>
<script>{HOVER}</script>
<script>{CHART_JS}</script>
<script>{MATCHUP_JS}</script>
</body>
</html>
"""
