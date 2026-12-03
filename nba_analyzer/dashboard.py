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

from nba_analyzer import layout
from nba_analyzer.betting import EDGE, paper_bets, with_market
from nba_analyzer.charts import CHART_JS, line_chart
from nba_analyzer.evaluate import accuracy, log_loss
from nba_analyzer.live import grade, model_spread, spread_text

REPO, SITE = layout.REPO, layout.SITE
COIN_FLIP = float(np.log(2))  # log loss of always saying 50%

STYLE = layout.STYLE  # kept for pages that still import it from here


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
    return f"<p class='why-text'>Why {escape(team)}: {steps}{detail}.</p>"


def _odds(label: str, value: str) -> str:
    return f"<div><dt>{label}</dt><dd>{value}</dd></div>"


def _game_card(r, tipoffs: dict, at_pick: dict, market_spreads: dict, reasons: dict, final=None) -> str:
    """One game: the pick and its chance, Elo / market / spreads, why, and the result once final."""
    team, p = _pick(r)
    elo = r["p_elo"] if team == r["home"] else 1 - r["p_elo"]
    market = at_pick.get(r["game_id"])
    has_market = market is not None and not pd.isna(market)
    m = (market if team == r["home"] else 1 - market) if has_market else None
    status = ""
    if final is not None:
        won = team == (r["home"] if final["home_pts"] > final["away_pts"] else r["away"])
        mark = "<span class='ok'>&#10003; right</span>" if won else "<span class='miss'>&#10007; wrong</span>"
        status = f"<span class='result'>Final {int(final['away_pts'])}-{int(final['home_pts'])} &middot; {mark}</span>"
    elif has_market and p - m >= EDGE:
        status = "<span class='pill accent'>paper bet</span>"
    line = market_spreads.get(r["game_id"])
    book = "&mdash;" if line is None or pd.isna(line) else spread_text(r["home"], r["away"], line)
    odds = (
        _odds("Elo", f"{elo:.0%}")
        + _odds("Market", f"{m:.0%}" if has_market else "&mdash;")
        + _odds("Spread", spread_text(r["home"], r["away"], model_spread(r["p_home"])))
    )
    why = _why(r, team, reasons.get(r["game_id"]))
    when = _tip(tipoffs, r["game_id"]) or f"{pd.Timestamp(r['date']):%a %b %-d}"
    return (
        f"<article class='game'><div class='game-top'><span>{when}</span>{status}</div>"
        f"<div class='matchup'>{_team_link(r['away'])}<span class='at'>at</span>{_team_link(r['home'])}</div>"
        f"<div class='pick'><span class='team-name'>{escape(team)}</span><span class='big'>{p:.0%}</span>"
        f"<span class='label'>model's chance</span></div>"
        f"<div class='track'><div class='fill' style='width:{p:.0%}'></div></div>"
        f"<dl class='odds'>{odds}</dl>"
        f"<p class='note'>Market's spread: {book}</p>{why}</article>"
    )


def _waiting_card(r, tipoffs: dict) -> str:
    tip = _tip(tipoffs, r["game_id"])
    return (
        f"<article class='game'><div class='game-top'><span>{tip or 'Today'}</span>"
        "<span class='pill'>not predicted yet</span></div>"
        f"<div class='matchup'>{_team_link(r['away'])}<span class='at'>at</span>{_team_link(r['home'])}</div>"
        "<p class='why-text'>Predicted in the 3 hours before tip-off, with the latest injury report.</p></article>"
    )


def _tonight(locked, waiting, finals, tipoffs, at_pick, market_spreads, reasons, scores) -> str:
    cards = [_game_card(r, tipoffs, at_pick, market_spreads, reasons) for _, r in locked.iterrows()]
    cards += [_waiting_card(r, tipoffs) for _, r in waiting.iterrows()]
    cards += [_game_card(r, tipoffs, at_pick, market_spreads, reasons, scores.get(r["game_id"]))
              for _, r in finals.iterrows()]  # fmt: skip
    if not cards:
        return "<p class='note'>No games today.</p>"
    return f"<div class='games'>{''.join(cards)}</div>"


def _this_week(graded: pd.DataFrame, market: pd.DataFrame, now: datetime) -> str:
    """The last seven days: records of the model, Elo and the market, the best call and worst miss."""
    week = graded[pd.to_datetime(graded["date"]) >= pd.Timestamp(now.date()) - pd.Timedelta(days=7)]
    if week.empty:
        return "<p class='note'>No games graded in the last seven days.</p>"
    y = week["home_win"] == 1

    def record(p):
        right = int(((p >= 0.5) == y).sum())
        return f"{right}-{len(week) - right}"

    tiles = [
        ("Model", record(week["p_home"]), f"{len(week)} games"),
        ("Elo only", record(week["p_elo"]), "same games"),
    ]
    both = with_market(week, market) if len(market) else pd.DataFrame()
    if len(both):
        yb = both["home_win"] == 1
        right = int(((both["p_pick"] >= 0.5) == yb).sum())
        tiles.append(("Market", f"{right}-{len(both) - right}", f"{len(both)} games with odds"))
    conf = week["p_home"].where(week["p_home"] >= 0.5, 1 - week["p_home"])
    model_right = (week["p_home"] >= 0.5) == y
    elo_right = (week["p_elo"] >= 0.5) == y
    best = week[model_right & ~elo_right]
    if len(best):
        b = best.loc[(best["p_home"] - best["p_elo"]).abs().idxmax()]
        pick = b["home"] if b["p_home"] >= 0.5 else b["away"]
        tiles.append(
            ("Best call", escape(pick), f"{escape(b['away'])} at {escape(b['home'])}: model right, Elo wrong")
        )
    misses = week[~model_right]
    if len(misses):
        w = misses.loc[conf[~model_right].idxmax()]
        pick = w["home"] if w["p_home"] >= 0.5 else w["away"]
        c = max(w["p_home"], 1 - w["p_home"])
        tiles.append(
            ("Biggest miss", f"{escape(pick)} {c:.0%}", f"{escape(w['away'])} at {escape(w['home'])}")
        )
    body = "".join(
        f"<div class='tile'><div class='label'>{label}</div><div class='value'>{value}</div>"
        f"<div class='delta'>{delta}</div></div>"
        for label, value, delta in tiles
    )
    return f"<div class='tiles' style='margin-top:0'>{body}</div>"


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
        "<section class='card'>"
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


def _absences(matchup: dict | None, teams: list[str], limit: int = 8) -> str:
    """Tonight's most costly absences: players likely to sit, by the lineup value they take away."""
    if not matchup:
        return ""
    lost = []
    for team in teams:
        for pl in matchup.get("teams", {}).get(team, {}).get("players", []):
            cost = pl["value"] * pl["sit"]
            if pl["sit"] >= 0.5 and cost >= 0.3:
                status = "out" if pl["sit"] >= 0.95 else "doubtful" if pl["sit"] >= 0.75 else "questionable"
                lost.append((cost, team, pl["name"], status))
    if not lost:
        return ""
    rows = "".join(
        f"<tr><td>{escape(name)}</td><td>{_team_link(team)}</td><td class='note'>{status}</td>"
        f"<td class='num'>&minus;{cost:.1f}</td></tr>"
        for cost, team, name, status in sorted(lost, reverse=True)[:limit]
    )
    return (
        f"<section class='section'>{_head('Biggest absences tonight')}<div class='card' style='margin-top:0'>"
        "<div class='scroll'><table><tr><th>Player</th><th>Team</th><th>Injury report</th>"
        f"<th class='num'>Lineup value lost</th></tr>{rows}</table></div><p class='note'>Points of lineup "
        "strength each absence is expected to cost, from the latest injury report: his value times his "
        "chance of sitting.</p></div></section>"
    )


def _season_tiles(graded: pd.DataFrame, market: pd.DataFrame) -> str:
    """The season so far: games graded, records of the model and Elo, log loss, paper bets."""
    if not len(graded):
        return "<div class='tiles'><div class='tile'><div class='label'>Games graded</div><div class='value'>0</div></div></div>"
    y = graded["home_win"].to_numpy()
    acc = accuracy(graded["p_home"].to_numpy(), y)
    acc_elo = accuracy(graded["p_elo"].to_numpy(), y)
    right, right_elo = round(acc * len(graded)), round(acc_elo * len(graded))
    ll, ll_elo = log_loss(graded["p_home"].to_numpy(), y), log_loss(graded["p_elo"].to_numpy(), y)
    tiles = [
        (
            "Model record",
            f"{right}-{len(graded) - right}",
            f"{acc:.1%} right &middot; Elo {right_elo}-{len(graded) - right_elo}",
        ),
        ("Model log loss", f"{ll:.3f}", f"Elo {ll_elo:.3f} &middot; lower is better"),
        ("Games graded", f"{len(graded)}", "since November 29"),
    ]
    bets = paper_bets(graded, market) if len(market) else pd.DataFrame()
    if len(bets):
        won, units = int(bets["won"].sum()), bets["profit"].sum()
        tiles.append(("Paper bets", f"{units:+.2f} u", f"{won}-{len(bets) - won}, a rule fixed in advance"))
    body = "".join(
        f"<div class='tile'><div class='label'>{label}</div><div class='value'>{value}</div>"
        f"<div class='delta'>{delta}</div></div>"
        for label, value, delta in tiles
    )
    return f"<div class='tiles'>{body}</div>"


def _teams_grid(rankings: pd.DataFrame | None, projections: pd.DataFrame | None) -> str:
    if rankings is None or not len(rankings):
        return "<p class='note'>No teams yet.</p>"
    proj = {} if projections is None else projections.set_index("team").to_dict("index")
    cards = []
    for i, r in enumerate(rankings.itertuples(index=False), start=1):
        p = proj.get(r.team)
        record = f"{p['wins']}-{p['losses']}" if p else ""
        odds = f"playoffs {_pct(p['p_playoffs'])} &middot; title {_pct(p['p_title'])}" if p else ""
        cards.append(
            f"<a class='team-card' href='teams/{escape(r.team)}.html'><span class='rank'>#{i}</span>"
            f"<div class='abbr'>{escape(r.team)}</div><div class='line'>{record} &middot; Elo {r.elo:.0f}</div>"
            f"<div class='line'>{r.chance:.0%} vs an average team</div><div class='line'>{odds}</div></a>"
        )
    return f"<div class='team-grid'>{''.join(cards)}</div>"


def _head(title: str, link: str = "", label: str = "") -> str:
    more = f"<a href='{link}'>{label} &rarr;</a>" if link else ""
    return f"<div class='section-head'><h2>{title}</h2>{more}</div>"


def render_pages(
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
) -> dict[str, str]:
    """The site's main pages, by file name: index (tonight), rankings, record, matchup and teams.

    today_games: today's schedule (game_id, home, away); tipoffs: game_id -> ET time; rankings:
    live.power_rankings output; market: the market log (betting.log_market); projections:
    season.simulate output; reasons: the explanation log (live.log_reasons). Sections without
    data are left out.
    """
    log = log.assign(game_id=log["game_id"].astype(str))
    today_games = today_games.dropna(subset=["home", "away"])  # NBA Cup knockouts: teams not known yet
    graded = grade(log, games).sort_values(["date", "game_id"]).reset_index(drop=True)
    today_ids = set(today_games["game_id"].astype(str))
    locked = log[log["game_id"].isin(today_ids) & ~log["game_id"].isin(graded["game_id"])]
    finals = log[log["game_id"].isin(today_ids) & log["game_id"].isin(graded["game_id"])]
    scores = {r["game_id"]: r for _, r in graded[graded["game_id"].isin(today_ids)].iterrows()}
    waiting = today_games[~today_games["game_id"].astype(str).isin(log["game_id"])].assign(
        game_id=lambda d: d["game_id"].astype(str)
    )
    order = {g: tipoffs.get(g) for g in today_ids}
    locked, finals, waiting = (
        d.assign(_t=d["game_id"].map(order)).sort_values("_t") for d in (locked, finals, waiting)
    )

    if market is None:
        market = pd.DataFrame(columns=["game_id", "kind", "p_market", "home_ml", "away_ml"])
    market = market.assign(game_id=market["game_id"].astype(str))
    picks = market[market["kind"] == "at_pick"].drop_duplicates("game_id")
    at_pick = dict(zip(picks["game_id"], picks["p_market"], strict=True))
    market_spreads = (
        dict(zip(picks["game_id"], picks["home_spread"], strict=True)) if "home_spread" in picks else {}
    )
    why = {}
    if reasons is not None and len(reasons):
        frame = (
            reasons.assign(game_id=reasons["game_id"].astype(str))
            .drop_duplicates("game_id")
            .set_index("game_id")
        )
        why = {gid: row for gid, row in frame.iterrows()}
    tiles = _season_tiles(graded, market)
    pages = {}
    yesterday = (pd.Timestamp(now.date()) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    last = log[log["game_id"].isin(graded.loc[graded["date"].astype(str) == yesterday, "game_id"])]
    last_night = ""
    if len(last):
        last_scores = {r["game_id"]: r for _, r in graded[graded["game_id"].isin(last["game_id"])].iterrows()}
        cards = "".join(
            _game_card(r, tipoffs, at_pick, market_spreads, why, last_scores[r["game_id"]])
            for _, r in last.iterrows()
        )
        right = sum(
            (r["p_home"] >= 0.5) == (last_scores[r["game_id"]]["home_win"] == 1) for _, r in last.iterrows()
        )
        last_night = (
            f"<section class='section'>{_head(f'Last night: {right}-{len(last) - right}', 'record.html', 'Every game')}"
            f"<div class='games'>{cards}</div></section>"
        )

    top = ""
    if rankings is not None and len(rankings):
        top = (
            f"<section class='section'>{_head('Top of the power rankings', 'rankings.html', 'All 30 teams')}"
            f"<div class='card' style='margin-top:0'>{_rankings_table(rankings.head(5))}</div></section>"
        )
    pages["index.html"] = layout.page(
        "NBA win probabilities, live",
        f"""<section class="hero"><div class="kicker">Live &middot; {now.year - (now.month < 9)}-{str(now.year + (now.month >= 9))[2:]} season</div>
<h1>Every NBA game, predicted before tip-off.</h1>
<p class="sub">Team results, play-by-play player ratings and the NBA's own injury report, combined by a model
tested on 7,000+ games. Each pick is explained, compared with the betting market, and locked in a public record
before the game starts.</p>{tiles}</section>
{_headlines(locked, at_pick, why)}
<section class="section">{_head(f"Today, {now:%A %B %-d}", "matchup.html", "Try any matchup")}
{_tonight(locked, waiting, finals, tipoffs, at_pick, market_spreads, why, scores)}</section>
{_absences(matchup, sorted(set(today_games["home"]) | set(today_games["away"])))}
{last_night}
<section class="section">{_head("The last seven days", "record.html", "Full record")}{_this_week(graded, market, now)}</section>
{top}""",
        "index.html",
        now=now,
    )

    rank_body = "<section class='hero'><div class='kicker'>Teams</div><h1>Power rankings and projections</h1></section>"
    if rankings is not None and len(rankings):
        rank_body += (
            "<section class='card'><h2>Power rankings</h2>"
            "<p class='note'>Each team's chance to beat an average team on a neutral court, from the model's own "
            "inputs: Elo (results so far) and lineup strength (player ratings, with the latest injury report). "
            "Players likely to sit are listed with the lineup value they take with them, in points per game.</p>"
            f"{_rankings_table(rankings)}</section>"
        )
    if projections is not None and len(projections):
        rank_body += _projections_section(projections)
    pages["rankings.html"] = layout.page(
        "Power rankings and season projections", rank_body, "rankings.html", now=now
    )

    record_body = (
        "<section class='hero'><div class='kicker'>Public record</div><h1>How the live picks are doing</h1>"
        "<p class='sub'>Every pick was committed to the repository before its game. A few dozen games are mostly "
        "luck: the backtest needed thousands to separate the model from Elo.</p>"
        f"{tiles}</section>{_market_section(graded, market)}"
    )
    scripts = ""
    if len(graded):
        svg, data = _chart(graded)
        record_body += (
            "<section class='card'><h2>Log loss so far, game by game</h2>"
            "<div class='legend'><span><span class='key' style='background:var(--series-1)'></span>Model</span>"
            "<span><span class='key' style='background:var(--series-3)'></span>Elo only</span></div>"
            f"<div class='chart'>{svg}<div class='tip' id='chart-tip'></div></div>"
            "<p class='note'>Running average; lower is better. A coin flip scores 0.693.</p>"
            f"{_chart_table(graded, data)}"
            f"<h3 class='sub-h'>Calibration</h3>{_calibration(graded)}</section>"
            f"<section class='card'><h2>Every graded game</h2>{_results_table(graded)}</section>"
        )
        chart_data = json.dumps(data).replace("<", "\\u003c")
        scripts = (
            f"<script type='application/json' id='chart-data'>{chart_data}</script>"
            f"<script>{HOVER}</script><script>{CHART_JS}</script>"
        )
    pages["record.html"] = layout.page(
        "The live record", record_body, "record.html", now=now, scripts=scripts
    )

    matchup_body = (
        "<section class='hero'><div class='kicker'>Interactive</div><h1>Try a matchup</h1></section>"
    )
    if matchup and len(matchup.get("teams", {})) >= 2:
        first = locked.iloc[0] if len(locked) else waiting.iloc[0] if len(waiting) else None
        teams = sorted(matchup["teams"])
        home, away = (first["home"], first["away"]) if first is not None else (teams[0], teams[1])
        if home not in matchup["teams"] or away not in matchup["teams"]:
            home, away = teams[0], teams[1]
        matchup_body += _matchup_section(matchup, home, away)
    pages["matchup.html"] = layout.page(
        "Try a matchup", matchup_body, "matchup.html", now=now, scripts=f"<script>{MATCHUP_JS}</script>"
    )

    pages["teams.html"] = layout.page(
        "All 30 teams",
        "<section class='hero'><div class='kicker'>Teams</div><h1>All 30 teams</h1>"
        "<p class='sub'>By power ranking. Each page has the team's Elo through the season, its rotation, its "
        "projection and every pick the model has made in its games.</p></section>"
        f"<section class='section'>{_teams_grid(rankings, projections)}</section>",
        "teams.html",
        now=now,
    )
    return pages


def render(*args, **kwargs) -> str:
    """Every main page joined into one string: handy for checking what the site shows."""
    return "\n".join(render_pages(*args, **kwargs).values())


def _chart_table(graded: pd.DataFrame, data: dict) -> str:
    """The log-loss chart's numbers as a table, for screen readers and exact values."""
    rows = "".join(
        f"<tr><td>{escape(label)}</td><td class='num'>{m:.3f}</td><td class='num'>{e:.3f}</td></tr>"
        for label, m, e in zip(data["label"], data["model"], data["elo"], strict=True)
    )
    return (
        "<details><summary>Show the chart as a table</summary><div class='scroll'><table><tr><th>Game</th>"
        f"<th class='num'>Model</th><th class='num'>Elo only</th></tr>{rows}</table></div></details>"
    )
