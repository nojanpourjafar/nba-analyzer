# NBA Prediction Analyzer

[![CI](https://github.com/nojanpourjafar/nba-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/nojanpourjafar/nba-analyzer/actions/workflows/ci.yml)
[![Paper trading](https://github.com/nojanpourjafar/nba-analyzer/actions/workflows/paper_trade.yml/badge.svg)](predictions/RECORD.md)

Win probabilities for every NBA game, built from public data only (team results, play-by-play
player ratings and the league's official injury reports), tested so it can't cheat, compared with
the betting market, and run **live**: every game is predicted before tip-off, explained, and
committed to this repository so the record can't be edited afterwards.

**[Live site](https://nojanpourjafar.github.io/nba-analyzer/)** &middot; [Player ratings](https://nojanpourjafar.github.io/nba-analyzer/players.html) &middot;
[Record](predictions/RECORD.md) &middot; [JSON feed](https://nojanpourjafar.github.io/nba-analyzer/api/today.json) &middot;
[Time machine](https://nojanpourjafar.github.io/nba-analyzer/timemachine.html) &middot; [Every experiment](docs/FINDINGS.md) &middot;
[Case study](https://nojanpourjafar.github.io/nba-analyzer/about.html)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/how_it_works_dark.gif">
  <img alt="Animation of one real prediction, Dallas at Sacramento on December 30, 2024. Elo gives Sacramento 41%. The injury report an hour before tip-off lists Kyrie Irving, Luka Doncic, Dereck Lively II and Naji Marshall out for Dallas, costing 6.8 points of lineup value. The model then gives Sacramento 69%, the betting market 74%. Final: Sacramento 110, Dallas 100; the model was right and Elo wrong." src="docs/figures/how_it_works_light.gif" width="720">
</picture>

<sub>One game, chosen because the injury report flipped the pick. Over all 7,035 test games the
model is right 66.5% of the time, Elo 64.6% and the market 67.6% (below).</sub>

## Results

On 7,035 games from 2019-20 to 2024-25 (the seasons with both injury reports and market odds),
each season predicted by a model fitted only on earlier seasons:

| | Accuracy | Log loss | Brier |
|---|---|---|---|
| Elo only | 64.6% | 0.6255 | 0.2181 |
| Elo + box-score player lineups (previous version) | 66.1% | 0.6149 | 0.2134 |
| **Elo + play-by-play player lineups** (this model) | **66.5%** | **0.6094** | **0.2111** |
| Betting market (closing line, margin removed) | 67.6% | 0.6022 | 0.2077 |

- **Player ratings and injury reports close about 69% of the gap between plain Elo and the
  betting market**, and the model beats Elo in every season. It is well calibrated: when it says
  70%, that team wins about 70% of the time.
- **It doesn't beat the market**, and the project measures that rather than assuming it: a
  model-plus-market blend adds nothing, and betting its side against the spread wins 50-51%, short
  of the 52.4% needed. Where it falls short is analysed in [the findings](docs/FINDINGS.md#every-experiment):
  mostly games where Elo is out of date, and the first and last weeks of a season.
- Good NBA models sit in the mid-to-high 60s; single games carry too much luck for much more.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/log_loss_by_season_dark.png">
  <img alt="Line chart of log loss per season from 2019-20 to 2026-27: the model is below Elo every season and above the market, which has odds through 2024-25." src="docs/figures/log_loss_by_season_light.png" width="720">
</picture>

## The live site

A [GitHub Actions job](.github/workflows/paper_trade.yml), scheduled every 15 minutes, predicts each game in the 3
hours before tip-off with exactly the evaluated model and the NBA's latest injury report, then
rebuilds **[the site](https://nojanpourjafar.github.io/nba-analyzer/)**:

- **Tonight's picks, explained**, with tonight's most costly absences: the model's chance and spread, Elo's and the market's, and why
  (*"results and home court 64% &rarr; full rosters 85% &rarr; tonight's injury report 85%"*,
  with who is out and what each absence costs).
- **The record against Elo and the market**, graded the same night, with a paper-betting record
  under a rule fixed in advance and a calibration check.
- **Power rankings**, **season projections** (the playoffs and title simulated 10,000 times;
  from December 1 they missed final win totals by 5.5 wins on average, against 6.4 for each
  team's pace) and **a page per team** with its Elo through the season and its next games.
- **Try a matchup**: pick two teams, tick who plays, and the model updates in the browser.
- **[Player ratings](https://nojanpourjafar.github.io/nba-analyzer/players.html)**, a **[JSON feed](https://nojanpourjafar.github.io/nba-analyzer/api/today.json)** for bots and
  spreadsheets, an [RSS feed](https://nojanpourjafar.github.io/nba-analyzer/feed.xml) of new picks,
  and optional Discord posts of each batch.
- **[A time machine](https://nojanpourjafar.github.io/nba-analyzer/timemachine.html)** for the
  backtest: any night since 2019-20 as the model saw it before tip-off, next to Elo and the final
  score, with a link to share each night.
- **[A case study](https://nojanpourjafar.github.io/nba-analyzer/about.html)**: what worked, what
  didn't, and where the market still wins, in one page.

Each pick, its explanation and the market's price at that moment are append-only logs in
[`predictions/`](predictions/), so the commit history proves every prediction came before its game.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/figures/elo_race_dark.gif">
  <img alt="Animated bar-chart race of the top 12 NBA teams by Elo rating through the 2025-26 season, with win-loss records; OKC leads most of the way and San Antonio finishes first." src="docs/figures/elo_race_light.gif" width="560">
</picture>

1. **Elo** team ratings (FiveThirtyEight-style, with a learned home edge and back-to-back
   penalty) from every result since 2015-16.
2. **Player ratings from play-by-play** (RAPM): every one of 2.6 million possessions is an
   equation of the ten players on the floor, solved together so each player is credited with how
   the score moves while he plays, adjusted for teammates and opponents. Shrunk toward a
   box-score rating, re-solved every three game days from earlier possessions only.
3. **Injury reports**: the last official report at least an hour before tip-off. Listed players
   sit at the rates the history shows (Out 99.9%, Doubtful 98%, Questionable 49%, Probable 10%),
   and each team's expected lineup weights its rotation's ratings by minutes and odds of playing.
4. **The model**: a logistic regression on Elo's predicted margin and the lineup-strength gap,
   re-fitted before each season on earlier seasons only.

## Not fooling yourself

- **No look-ahead.** Everything uses only what was known before each game, down to the learned
  home edge waiting a day, since games on the same night overlap.
- **Out-of-sample everything.** Each season is predicted by a model fitted on earlier seasons;
  every idea is chosen on 2019-20 to 2022-23 and confirmed once on untouched later seasons. Two
  ideas that looked good were dropped when the holdout disagreed.
- **Live = backtest.** Live predictions reproduce the evaluated model exactly, with the same
  injury-report rule, and are locked before tip-off.
- **150 offline tests** in CI, including a run of the whole hourly job on made-up data and checks
  that later results can never change an earlier prediction.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt            # the package (editable) plus pytest and ruff
pytest -q                                  # offline tests

python scripts/fetch_sdv.py --start 2015 --end 2026         # games, player logs, injury reports
python scripts/import_odds.py --start 2015 --end 2024       # historical closing odds -> data/odds.csv
python scripts/evaluate.py --odds data/odds.csv             # the full model vs Elo vs the market
python scripts/paper_trade.py                               # one run of the live job: grade, predict, rebuild the site
pip install -e ".[report]" && python scripts/make_figures.py  # rebuild the charts and GIFs
python scripts/build_timemachine.py                         # rebuild the time machine page
```

No network? `python scripts/tune.py --simulate` and `python scripts/walk_forward.py --simulate`
run on simulated seasons.

## Project layout

| File | Purpose |
|---|---|
| `nba_analyzer/sources.py` | Download game logs, possessions, injury reports and schedules from sportsdataverse, cached in `data/raw/` |
| `nba_analyzer/data.py` | Fetch from stats.nba.com; build one row per game (neutral sites included) and player game logs |
| `nba_analyzer/elo.py` | Elo: learned home edge, back-to-back / travel / missing-player penalties, neutral sites, season regression |
| `nba_analyzer/rapm.py` | Play-by-play player ratings (RAPM), re-solved from earlier possessions only |
| `nba_analyzer/players.py` | Box-score player ratings (the RAPM prior), using earlier games only |
| `nba_analyzer/features.py` | Rest, back-to-backs, travel, pre-game injury snapshots, missing minutes, lineup strength |
| `nba_analyzer/model.py` | The full model: Elo + lineup strength, re-fitted before each season |
| `nba_analyzer/paper_trading.py`, `record.py`, `site.py` | One run of the hourly job; the markdown record; the website |
| `nba_analyzer/live.py` | Live predictions with the evaluated model, and the append-only paper-trading log |
| `nba_analyzer/official.py` | Read the NBA's official injury report PDFs for live predictions |
| `nba_analyzer/dashboard.py`, `layout.py` | The site's main pages (tonight, rankings, record, matchup, teams) and its shared look |
| `nba_analyzer/casestudy.py`, `timemachine.py` | The case study page; the backtest, browsable night by night |
| `nba_analyzer/espn.py` | Live betting odds from ESPN's public scoreboard |
| `nba_analyzer/betting.py` | The append-only market log and the paper-betting record |
| `nba_analyzer/teampage.py` | One page per team: Elo through the season, rotation, projection and the model's picks |
| `nba_analyzer/playerpage.py` | The players page: every player's rating and lineup value, searchable and sortable |
| `nba_analyzer/charts.py`, `notify.py` | Hover line charts for the site; optional Discord posts |
| `nba_analyzer/api.py` | The public JSON feed (`docs/api/today.json`, `docs/api/teams.json`) |
| `nba_analyzer/season.py` | Season projections: the rest of the season, the play-in and the playoffs, simulated |
| `nba_analyzer/evaluate.py` | Accuracy, Brier, log loss, calibration, market blends, against-the-spread records |
| `nba_analyzer/market.py`, `odds_import.py` | Odds to margin-free probabilities; historical odds import |
| `nba_analyzer/tune.py` | Grid search and walk-forward tuning of Elo settings |
| `nba_analyzer/teams.py`, `simulate.py` | Team-name aliases and arena locations; simulated seasons for tests and demos |
| `scripts/` | Command-line entry points |
| `tests/` | 150 offline tests |
| `predictions/` | Live paper-trading log and record (written by the hourly job) |
| `docs/figures/` | Charts and the GIF (`scripts/make_figures.py`) |

## Data and credits

- Game logs, player box scores, play-by-play possessions, injury reports and schedules:
  [sportsdataverse-data](https://github.com/sportsdataverse/sportsdataverse-data) (CC BY 4.0),
  republished from stats.nba.com; or stats.nba.com directly via [nba_api](https://github.com/swar/nba_api).
- Historical odds: `OddsData.sqlite` from
  [kyleskom/NBA-Machine-Learning-Sports-Betting](https://github.com/kyleskom/NBA-Machine-Learning-Sports-Betting),
  downloaded at run time and never committed. That project has no license file, so treat the odds
  as for personal research only. Up to 2021-22 it stores spreads without a sign; the importer
  takes the sign from the moneyline.
- Live injury reports: the NBA's official PDFs (ak-static.cms.nba.com). Live odds: DraftKings
  lines from ESPN's public scoreboard feed, recorded for personal, non-commercial research.
- The Elo design follows FiveThirtyEight's published NBA Elo methodology.
