"""The case study page (docs/about.html): what the project tried, what worked, what didn't, and why.

The backtest numbers are fixed results from the evaluation (see docs/FINDINGS.md); the live
record at the top is filled in from the paper-trading log each time the site is rebuilt.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd

from nba_analyzer import layout
from nba_analyzer.evaluate import accuracy
from nba_analyzer.live import grade


def _live_line(log: pd.DataFrame, results: pd.DataFrame) -> str:
    graded = grade(log.assign(game_id=log["game_id"].astype(str)), results)
    if graded.empty:
        return "The live record starts this season; no games are graded yet."
    y = graded["home_win"].to_numpy()
    n = len(graded)
    model = round(accuracy(graded["p_home"].to_numpy(), y) * n)
    elo = round(accuracy(graded["p_elo"].to_numpy(), y) * n)
    return (
        f"So far this season the live model is {model}-{n - model} and plain Elo {elo}-{n - elo} on the same "
        f"{n} games: far too few to mean anything yet, which is exactly why the record keeps running."
    )


def render_case_study(log: pd.DataFrame, results: pd.DataFrame, now: datetime) -> str:
    body = f"""<section class="hero"><div class="kicker">Case study</div>
<h1>Can public data beat the betting market?</h1>
<p class="sub">What happened when I built an NBA prediction model from free data, tested it so it couldn't cheat,
and ran it live against the sportsbooks.</p></section>
<article class="card prose">
<div class="callout"><b>Short answer:</b> it gets close but doesn't beat them. On 7,035 games it picks the winner
66.5% of the time against the market's 67.6%, closing about 69% of the gap between a classic Elo model and the
sportsbooks. The interesting part is measuring exactly where, and why, the market still wins.
{_live_line(log, results)}</div>

<h2>The question</h2>
<p>Sportsbooks set prices with huge amounts of information and money behind them. I wanted to know how far a
single person can get with public data only: game results, play-by-play logs and the league's own injury reports,
no paid feeds and no peeking at the odds.</p>

<h2>Building it in layers</h2>
<ul>
<li><b>Elo team ratings</b> from every result since 2015-16: 64.6% right, log loss 0.6255.</li>
<li><b>Player ratings and injury reports.</b> A simple box-score rating per player, weighted by expected minutes
and the official injury report from an hour before tip-off: 66.1%, 0.6149.</li>
<li><b>Play-by-play ratings (RAPM).</b> 2.6 million possessions, each an equation of the ten players on the floor,
solved together so every player is credited with how the score moves while he plays: 66.5%, 0.6094. The
betting market scores 67.6%, 0.6022.</li>
</ul>
<p>Each season is predicted by a model fitted only on earlier seasons, and every idea was chosen on 2019-20 to
2022-23 and then checked once on seasons it had never seen.</p>

<h2>Not fooling myself</h2>
<p>The easiest way to build an impressive sports model is to accidentally let it see the future. Everything here
uses only what was known before tip-off, down to a home-court adjustment that waits a day because games on the
same night overlap. Twice an idea looked like a real gain on the seasons used for choosing (a tuning tweak worth
0.002, and a combination of three small fixes worth 0.001) and both disappeared on the untouched seasons, so
neither was adopted. More than a dozen ideas were tested and rejected, each written up with its numbers.</p>

<h2>Where the market still wins</h2>
<p>The model's gap to the market is concentrated. <b>45%</b> of it comes from the <b>5%</b> of games where the
two disagree by 15+ points: games where Elo is out of date while the lineups look even, and the market is usually
right. December and April account for most of the rest: the model is over-confident early in the season and
under-confident in the last weeks, when tanking and resting set in. But where injuries are heaviest, the model
<b>ties the market exactly</b> (0.562 each, against Elo's 0.682): reading injury reports is its real strength.</p>

<h2>Going live</h2>
<p>A backtest can always be second-guessed, so the model also predicts every game this season live, from an
hourly job, and commits each pick to a public repository before tip-off. Building that taught me things the
backtest couldn't:</p>
<ul>
<li><b>Timing matters.</b> Injury news from a day early instead of an hour early costs 0.005 of log loss, most of
what the play-by-play ratings gained. The free dataset lags by most of a day, so the live job reads the NBA's own
injury report PDFs, posted every 15-30 minutes.</li>
<li><b>Live runs catch what tests don't.</b> Players with no rating yet blanked whole predictions; an empty odds
feed after the last tip-off crashed the job. Each was fixed with a test that fails on the old code, and the whole
hourly job now runs end to end in CI on made-up data.</li>
<li><b>Infrastructure is part of the result.</b> GitHub skips many scheduled runs, so a live record needs more than
a correct model.</li>
</ul>

<h2>What it does now</h2>
<p>Every pick shows why (team results, then full rosters, then tonight's injury report), next to Elo, the market's
price and spread. It keeps a paper-betting record under a rule fixed in advance, projects the season 10,000 times
(missing final win totals by 5.5 wins on average from December 1, against 6.4 for each team's pace), and lets you
rerun the model for any matchup in the browser.</p>

<h2>What I'd take away</h2>
<p>Public data and careful modelling get you most of the way to a sportsbook, but the last stretch is information
the market has and results don't. The value is in knowing precisely where that line is, and in a record that
can't be quietly edited.</p>
<p class="note">Every number here, and every rejected idea, is in
<a href="{layout.REPO}/blob/main/docs/FINDINGS.md">the findings</a>; the code is on
<a href="{layout.REPO}">GitHub</a>.</p>
</article>"""
    return layout.page("Case study: can public data beat the betting market?", body, "about.html", now=now)
