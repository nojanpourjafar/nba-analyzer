# NBA Prediction Analyzer

[![CI](https://github.com/nojanpourjafar/nba-analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/nojanpourjafar/nba-analyzer/actions/workflows/ci.yml)

Predicts NBA game win probabilities and measures how good those probabilities are.
Later stages compare them against prediction-market prices (paper trading only).

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt   # installs the package in editable mode, plus pytest and ruff
pytest -q                         # offline tests
ruff check . && ruff format --check .
```

## Run

```bash
python scripts/fetch_sdv.py --start 2015 --end 2026 # games, player logs, injury reports (recommended)
python scripts/evaluate.py --odds data/odds.csv    # full model, season by season, vs Elo and the market
python scripts/paper_trade.py                      # grade past predictions, predict the next two days
python scripts/fetch.py --start 2015 --end 2024   # pulls 2015-16 .. 2024-25 into data/games.csv
python scripts/fetch_players.py --start 2015 --end 2024  # every player's minutes per game -> data/player_games.csv
python scripts/availability_check.py --odds data/odds.csv # do missing players explain Elo's / the market's misses?
python scripts/walk_forward.py --players data/player_games.csv  # also tune a penalty for missing players
python scripts/edge_check.py --players data/player_games.csv    # can model + missing players beat the market?
python scripts/tune.py --burn-in 1 --test 2       # pick all Elo settings on early seasons, test on later ones
python scripts/walk_forward.py                    # re-tune before every season on past seasons only, score it
python scripts/backtest.py --burn-in 1            # Elo backtest + calibration table
python scripts/import_odds.py --start 2015 --end 2024  # historical moneylines -> data/odds.csv
python scripts/backtest.py --odds data/odds.csv   # ... plus model vs market on games with odds
python scripts/backtest.py --home-k 0.5           # learn home advantage as seasons go (0 = fixed)
python scripts/backtest.py --b2b-penalty 30       # teams on a back-to-back count as 30 Elo weaker
python scripts/backtest.py --travel-penalty 20    # ... and 20 Elo weaker per 1,000 extra miles flown
```

The odds file needs the columns `date, home, away, home_ml, away_ml`. The last two are American
moneyline odds, and team names can be written any common
way ("Golden State Warriors", "GS", "GSW"). The market's probabilities have
the bookmaker's margin removed before they're scored.

`import_odds.py` builds that file from `OddsData.sqlite` in the public
[kyleskom/NBA-Machine-Learning-Sports-Betting](https://github.com/kyleskom/NBA-Machine-Learning-Sports-Betting)
project (downloaded into `data/` on first run, never committed). That project has no license file,
so treat the data as for personal research only.

First result (2016-17 to 2024-25, 10,737 games): the market's fair probabilities beat the Elo model
(log loss 0.601 vs 0.622, accuracy 67.5% vs 64.8%), and a blend fitted season by season on past
seasons puts essentially all its weight on the market. Everything Elo knows is already in the
price; beating it needs information Elo doesn't have, such as injuries and lineups.

Point spreads say the same: the market's spread misses the final margin by 10.2 points on average,
the model's by 10.6, and betting the model's side against the spread wins 50.0% of the time
(51.3% when it disagrees with the line by 4+ points), short of the 52.4% needed to break even
at standard -110 prices. (The source stores spreads unsigned up to 2021-22; the importer takes
the sign from the moneyline.)

Missing players (`fetch_players.py`, then `availability_check.py`): each missing starter's worth of
minutes (36) costs a team about 2.2 points against Elo's spread but only about 0.5 against the
market's, so the market prices most of it. Walk-forward tuning with `--players` picks a penalty of
1 Elo point per missing minute and beats the plain model in 7 of 7 seasons, but still trails the
market. `edge_check.py` tests, season by season, whether the model plus missing players adds
anything to the market price.

## Live paper trading (2026-27)

Every day before the first tip-off, a GitHub Actions job (`.github/workflows/paper_trade.yml`)
downloads fresh data, predicts the next two days' games with the evaluated model and commits them
to [`predictions/paper_log.csv`](predictions/paper_log.csv). A game's first prediction is never
changed, and the commit history proves it was made before the game. The running record, graded
automatically, is in [`predictions/RECORD.md`](predictions/RECORD.md). Live predictions use the
newest injury report available that morning, so they may do slightly worse than the backtest,
which uses the report an hour before tip-off.

## Findings so far (2016-17 to 2024-25, closing lines)

| Question | Answer |
|---|---|
| Is the model well calibrated? | Yes: within about 2 points in every probability bucket |
| Does tuning help, out of sample? | Yes: 7 of 7 seasons, with and without player data |
| Do rest, home court and missing players matter? | Yes: back-to-back ~1.8 pts, missing starter ~2 pts vs Elo |
| Does the model beat the market? | No: log loss 0.622 vs 0.601 (Elo only) |
| Do player ratings + pre-game injury reports help? | Yes: on 7,035 games (2019-20 to 2024-25) log loss 0.626 -> 0.615 and accuracy 64.6% -> 66.1%, closing about 45% of the gap to the market (0.602, 67.6%) |
| Does model + market beat the market? | No: a blend fitted on past seasons wins 2-3 of 7 seasons, average gain -0.0003 |
| Does missing-player info beat the spread? | No: 51.4% / 52.0% / 53.5% at gaps of 20 / 30 / 45+ minutes vs 52.4% break-even; the best is +0.9 standard errors, within chance |

Closing lines already contain what this model knows. Beating them would need information they
don't have when they close, or betting earlier, against softer opening lines.

No network? `python scripts/tune.py --simulate` runs the whole tuning loop on simulated seasons.

`fetch_sdv.py` downloads the same stats.nba.com game logs, plus the NBA's official injury reports,
from [sportsdataverse-data](https://github.com/sportsdataverse/sportsdataverse-data) (CC BY 4.0),
so it works anywhere, including servers that stats.nba.com blocks. It matches `fetch.py` game for
game. `fetch.py` / `fetch_players.py` remain as the direct route.

`fetch.py` calls stats.nba.com through `nba_api`. The site throttles rapid requests, so each season is
retried with exponential backoff (5s, 10s, 20s, 40s) before giving up.

## Tuning without fooling yourself

`tune.py` splits seasons into three groups: burn-in (warms up ratings, never scored), train
(used to rank parameter combos) and test (the last `--test` seasons, used only to report how the
chosen combo does). Ratings flow continuously through all of them, since that only uses past games,
but the parameters are chosen without looking at test scores. The script prints the held-out score
of both the defaults and the tuned parameters; if tuning doesn't beat the defaults there, the
"improvement" was noise.

`walk_forward.py` goes one step further and repeats that for every season: tune on all seasons
before it, then score it. That is exactly what you could have done live, so it is the number to
trust. Try `python scripts/walk_forward.py --simulate` to see the format offline.

The model's defaults are the settings walk-forward chose on real seasons 2015-16 to 2024-25
(k 15, home advantage 60 learned at rate 0.5, carryover 0.65, back-to-back penalty 50, no
travel penalty). On those seasons tuning beat the old defaults in 7 of 7 seasons, and the
calibration table went from favouring home teams by 5-8 points to within about 2 points.

## What's here

| File | Purpose |
|---|---|
| `nba_analyzer/sources.py` | Download game logs and injury reports from sportsdataverse, cached in `data/raw/` |
| `nba_analyzer/data.py` | Fetch seasons (games and player game logs), collapse two team rows into one row per game |
| `nba_analyzer/elo.py` | Elo model: home-court advantage (fixed or learned), back-to-back, travel and missing-player penalties, margin-of-victory multiplier, season regression |
| `nba_analyzer/evaluate.py` | Accuracy, Brier score, log loss, calibration table vs a naive baseline |
| `nba_analyzer/features.py` | Pre-game features: rest days, back-to-backs, travel miles, and rotation minutes missing for each team |
| `nba_analyzer/odds_import.py` | Read historical moneylines from the public OddsData.sqlite file |
| `nba_analyzer/market.py` | Betting odds to probabilities, with the bookmaker margin removed |
| `nba_analyzer/teams.py` | Team-name aliases for odds sources, plus each team's arena location |
| `nba_analyzer/players.py` | Player ratings from box scores (weights fitted on 2015-18 only), using past games only |
| `nba_analyzer/model.py` | Full model: Elo + lineup strength from player ratings and pre-game injury reports, re-fitted each season |
| `nba_analyzer/live.py` | Live predictions with the evaluated model, and the append-only paper-trading log |
| `nba_analyzer/tune.py` | Grid search over Elo parameters (including whether to learn home advantage), train/test split by season |
| `nba_analyzer/simulate.py` | Simulated seasons with known team strengths, for tests and offline demos |
| `scripts/` | Command-line entry points |
| `tests/` | Offline tests, including an Elo check on simulated seasons |

## Reading the backtest

- **Brier / log loss**: lower is better. Beating the baseline (always predicting the league home-win rate) is the first bar.
- **Calibration**: in each bucket, `predicted` should be close to `actual`. If games you call 70% are won 60% of the time, the model is overconfident.
- **Accuracy**: good NBA models land somewhere around the mid-60s percent. Much higher usually means data leakage.
- **Predicted margin**: each game gets a `spread` (expected home margin, 28 Elo points = 1 point). NBA results are noisy, so even sharp betting lines miss by about 10 points on average; beat the "always predict the average margin" baseline first.

## Roadmap

1. ~~Game results + Elo baseline~~
2. ~~Tune `k` and `home_adv` on early seasons, test on later ones~~
3. Add features: ~~rest days / back-to-backs~~, ~~travel~~, player availability (data fetch done)
4. Logistic regression / gradient boosting on Elo + features
5. ~~Pull historical market prices and compare model vs market~~ (no edge on closing lines; see Findings)
6. Dashboard
