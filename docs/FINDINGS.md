# Findings and details

The detail behind the [README](../README.md): every experiment and its result, how the live
system works and why, and its history. Numbers are log loss unless stated (lower is better; a
coin flip scores 0.693).

## Calibration

When the model says 70%, the team wins close to 70% of the time (2019-20 to 2026-27):

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="figures/calibration_dark.png">
  <img alt="Calibration chart: predicted vs actual home-win rate, with the points lying close to the diagonal." src="figures/calibration_light.png" width="420">
</picture>

## How the model works, in full

1. **Data.** Game logs, player box scores and the NBA's official injury reports for 2015-16 to
   today ([sportsdataverse-data](https://github.com/sportsdataverse/sportsdataverse-data), a
   copy of stats.nba.com that matches it game for game), plus historical closing odds.
2. **Elo.** FiveThirtyEight-style team ratings with a margin-of-victory multiplier, a home-court
   edge that is learned as seasons go (it collapsed in the 2020 bubble), a back-to-back penalty,
   and no home edge at neutral sites (Mexico City, Paris, NBA Cup games in Las Vegas).
3. **Player ratings from play-by-play (RAPM).** Every possession since 2015-16 (2.6 million, garbage
   time excluded) is one equation: points scored depend on the five players on offense and the five
   on defense. Solving them all together credits each player with how the score moves while he is
   on the floor, adjusted for teammates and opponents, so it sees defense and off-ball value that
   box scores miss. Ratings are shrunk toward half of a box-score rating (a simple box plus-minus
   learned from 2015-16 to 2017-18 only), older possessions fade with a two-year half-life, and
   they are re-solved every three game days from earlier possessions only.

   <picture>
     <source media="(prefers-color-scheme: dark)" srcset="figures/top_players_dark.png">
     <img alt="Bar chart of the model's 12 highest player ratings among this season's players, from play-by-play: Victor Wembanyama, Nikola Jokić and Giannis Antetokounmpo lead." src="figures/top_players_light.png" width="560">
   </picture>

   Old games fade out gradually, so early in a season ratings still lean on last season; that is
   deliberate, and faster-adapting versions predicted worse (see Findings). Switching the lineups
   from box-score ratings to these play-by-play ratings improved log loss on seasons held out
   while choosing the settings (2023-24 to 2026-27) from 0.5962 to 0.5897.
4. **Pre-game injuries.** For each game, the last official injury report at least an hour before
   tip-off. Of players listed there, 99.9% of "Out", 98% of "Doubtful", 49% of "Questionable" and
   10% of "Probable" go on to sit; each team's expected lineup is its rotation's ratings
   weighted by usual minutes and those odds of playing.
5. **The model.** A logistic regression on Elo's predicted margin and the lineup-strength gap,
   re-fitted before each season on earlier seasons only.


## Every experiment

Ideas are chosen on 2019-20 to 2022-23 and confirmed once on untouched 2023-24 to 2026-27
before being adopted; an idea that only helped the seasons used for choosing was dropped.

| Question | Answer |
|---|---|
| Is the model well calibrated? | Yes: within about 2-4 points in every well-populated probability bucket |
| Does tuning help, out of sample? | Yes: walk-forward tuning beat the earlier defaults in 7 of 7 seasons |
| Do rest, home court and missing players matter? | Yes: a back-to-back costs ~1.8 points; a missing starter ~2 points against Elo's spread |
| Do player ratings + pre-game injury reports help? | Yes: accuracy 64.6% -> 66.1%, log loss 0.626 -> 0.615 on 7,035 games with box-score ratings |
| Do play-by-play ratings (RAPM) beat box-score ratings? | Yes: settings chosen on 2019-20 to 2022-23, then on untouched 2023-24 to 2026-27 log loss 0.5962 -> 0.5897 and accuracy 67.2% -> 67.6%, better in all three complete seasons; overall 66.5% and 0.609 |
| Does the model beat the market? | No: 66.5% vs 67.6%, log loss 0.609 vs 0.602 (it scores better in 2019-20 and 2021-22, but those seasons helped choose the RAPM settings) |
| Does model + market beat the market? | No: a season-by-season blend adds nothing (with plain Elo -0.0002; with missing players -0.0003; with box-score lineups -0.0007; with play-by-play lineups -0.0003) |
| Does any of it beat the spread? | No: 50.0-51.3% against the spread, and 51.4-53.5% backing the side missing fewer minutes, vs 52.4% break-even; the best is within chance |
| Do faster-adapting player ratings help (e.g. catching a star's slump sooner)? | No: fading old games faster, or fading last season at each new season, both predicted worse. A wider search (fade, minutes window, replacement level, re-learned box weights, Elo settings, rest) found a 0.002 gain on 2019-20 to 2022-23 that vanished on untouched 2023-24 to 2026-27 (0.5962 both ways), so the settings were left as they are |
| Does fresher injury news matter? | Yes: the last report an hour before tip-off scores 0.6039, one from 6 hours before 0.6064, one from a day before 0.6085 (7,399 games), so live predictions are made in the 3 hours before each game |
| Do separate weights for a team's healthy strength and its injury losses help? | No: 0.6183 -> 0.6182 on 2019-20 to 2022-23, too small to matter, so the single lineup gap stays |
| Should player ratings count for more early in the season, when Elo is stale? | No: letting both inputs' weights change over the first weeks of a season predicted worse (0.6183 -> 0.6303 on 2019-20 to 2022-23) |
| Is there more to gain from the same data? | Not that holds up. On 2019-20 to 2022-23 (0.6183 to beat): averaging minutes only over games a player was available 0.6195-0.6222; a second, box-score lineup 0.6182; fast or slow Elo alongside 0.6191 / 0.6195; rest days 0.6181; a Denver/Utah altitude edge 0.6186; Elo that expects losses when players are out 0.6179; fitting on margins 0.6180; reports right up to tip-off instead of an hour before: 0.6183. The best three combined reached 0.6173, but scored worse on untouched 2023-24 to 2026-27 (0.5907 vs 0.5897), so none were adopted. The hand-set chances that listed players sit also match reality (Questionable 49% vs 50% assumed, Probable 9.9% vs 10%, Doubtful 97.9% vs 98%) |
| Can the model project whole seasons? | Yes: from December 1, final win totals missed by 5.5 wins on average over 2021-22 to 2025-26, against 6.4 for each team's pace, better in every season. A random drift in team strength (chosen on 2021-22 to 2023-24, where 79% of true totals fell inside the 80% ranges) keeps the ranges honest, though on 2024-25 and 2025-26 only 69% did, so the ranges run a little narrow |
| Where exactly does the model lose to the market? | On the 7,035 games with odds the gap is 0.0072 log loss per game. 45% of it comes from the 5% of games where the two disagree by 15+ points: those are games where Elo is far from the market (0.14 apart vs 0.078 usually) while the lineups look close, and the market is usually right (model 59% on the home team, market 39%, home teams won 41%). December and April account for another 54%: the model is over-confident in October, December and January (calibration slope 0.81-0.87, market about 1.0) and under-confident in the last weeks (1.13), when tanking and resting set in. It matches the market exactly where injuries are heaviest (0.562 each, Elo 0.682) and beats it on heavy favourites |
| Can those gaps be closed with this data? | Not so far. Each fix aimed at them was chosen on 2019-20 to 2022-23 against 0.6183: weights learned from past seasons' betting lines instead of results 0.6186 (they lean more on Elo, not less); a lineup-change input (tonight's lineup vs the lineups behind the team's Elo) 0.6184-0.6188, weight near zero; separate late-season weights 0.6182-0.6183; rescaling confidence by part of the season 0.6228 (against 0.6210 on the same games). The market seems to know things about team strength that results and box-score/play-by-play ratings don't |
| Has home-court advantage changed? | Yes: the learned edge settles near 34 Elo points (about 1.2 points of margin) whatever it starts from, well below the classic 100 |

Earlier milestones are in the commit history: an Elo baseline (64.8%, log loss 0.622 vs the
market's 0.601 on 10,737 games), point spreads (the market's miss the final margin by 10.2 points
on average, the model's by 10.6), and missing minutes from box scores (a missing starter costs
about 2.2 points against Elo but only about 0.5 against the market, which already prices most of it).

## The live system in detail

Every hour through the NBA day a GitHub Actions job
([`paper_trade.yml`](../.github/workflows/paper_trade.yml)) downloads fresh data, grades finished
games and predicts each game in the 3 hours before its tip-off, with exactly the evaluated model
and the newest official injury report from at least an hour before the game (the backtest's rule).
Those reports are read straight from the NBA's own PDFs, which the league updates every 15-30
minutes on game days; the daily dataset the backtest uses can lag by most of a day. Predictions
are committed to
[`predictions/paper_log.csv`](../predictions/paper_log.csv). A game's first prediction is never
changed, and the commit history proves it was made before the game. The running record is in
**[`predictions/RECORD.md`](../predictions/RECORD.md)** and on the
**[live page](https://nojanpourjafar.github.io/nba-analyzer/)** (rebuilt by the same job). Games are graded the same
night from ESPN's final scores, within about an hour of the final buzzer; the model itself learns only from
the official data, which arrives about a day later and takes precedence. The page also ranks all 30
teams by the model's own strength rating, with who is likely out.

Every pick also comes with its reasoning, logged in
[`predictions/reasons.csv`](../predictions/reasons.csv) and shown on the live page: the chance from
team results and home court alone, then with both full rosters, then with tonight's injury
report, plus who is out and what each absence costs, e.g. *"Why BOS: results and home court
64% -> full rosters 85% -> tonight's injury report 85%."* The steps use the model's own fitted
weights, so the last one is exactly its prediction. A sportsbook shows a price; this shows why.

The page's **"Try a matchup"** panel reruns the model in the browser for any two teams: tick who
plays and the win probability updates instantly (with Denver at home against San Antonio, taking
Nikola Jokic out moves Denver from 58% to 35%). It uses the day's fitted weights, Elo ratings
and player values, and starts from the latest injury report.

Each team also gets its own page (`docs/teams/`): its Elo rating through the season as a chart
you can hover over, its record and season projection, its rotation with every player's lineup value
and injury status, and every prediction the model has made for its games. The main page opens
with tonight's two stories: the closest game, and the game where the model and the betting market
disagree most, with the absences behind it.

A **[players page](https://nojanpourjafar.github.io/nba-analyzer/players.html)** ranks everyone
with 150+ minutes this season by the play-by-play rating the model uses, with each player's lineup
value, searchable and sortable. Season projections also rank how hard each team's remaining
schedule is, and every day's projections are logged
([`predictions/projections_log.csv`](../predictions/projections_log.csv)) so each team page can
chart how its playoff and title chances move through the season. Shared links show a preview
card (title, description and image).

**Public JSON feed.** The same data is published for anyone to use in a bot, an app or a
spreadsheet: [`api/today.json`](https://nojanpourjafar.github.io/nba-analyzer/api/today.json)
(today's games with the model's, Elo's and the market's chances and the explanation) and
[`api/teams.json`](https://nojanpourjafar.github.io/nba-analyzer/api/teams.json) (power rankings,
likely absences and season projections).

The same job records the betting market's price for every game: DraftKings moneylines from
ESPN's public scoreboard, with the bookmaker's margin removed, once when the model's pick is
locked and again in the hour before tip-off (the closing line), in
[`predictions/market_log.csv`](../predictions/market_log.csv). The record and the live page compare
the model, Elo and the market on the same games, and keep a **paper-betting record** under a
rule fixed in advance: 1 unit wherever the model's chance beats the market's by 5 points or more,
at the line available when the pick was locked. The backtest found no edge over the market, so
these bets are expected to lose slowly. They are there to measure that honestly, along with how
often the market moves toward the model's side before tip-off (beating the closing line, the
usual early sign of a real edge).

The page also projects the rest of the season: every remaining game, the play-in and the
playoffs simulated 10,000 times with the model's win probabilities, giving each team's projected
record and its chances of making the playoffs, winning its conference and winning the title.
Tested from December 1 of 2021-22 to 2025-26, the projected final win totals missed by 5.5 wins
on average, against 6.4 for extrapolating each team's pace and 7.9 for pace pulled halfway to
.500, better in all five seasons.

Why so close to tip-off: on 7,399 games, the model scores a log loss of 0.6039 with the injury
report from an hour before the game (what the backtest uses), 0.6064 with one from 6 hours
before, and 0.6085 with one from a day before. Predicting a day early would give away most of
what the play-by-play ratings gained. Running hourly also gives each game about three chances to
be predicted if GitHub skips a scheduled run.

The first 14 predictions (games on November 29 and 30, 2026) were made with the previous,
box-score version of the player ratings; every later prediction uses the play-by-play version.
Three December 1 games were first logged without a model probability, because of a bug with
players who had no rating yet. That was fixed the same evening, and the games were logged
again before tip-off.
Games through December 1 were predicted up to a day ahead; from December 2 on, each game is
predicted in the 3 hours before its tip-off. Locked predictions are never re-made with a newer
model or fresher news.

Missed games: from December 3 to 8, 2026, 9 of 31 games got no prediction because GitHub ran no
scheduled job in the three hours before their tip-off (it skips many scheduled runs and fires the
rest in bursts; on December 7 nothing ran between 9:17 AM and 10:31 PM ET). A pick made after
tip-off would not be a prediction, so those games are simply absent: CLE-CHI (Dec 3), SAS-DAL
(Dec 4), PHX-HOU and SAC-DEN (Dec 6), MIA-IND, CHA-TOR, BKN-CHI and GSW-NOP (Dec 7), BOS-ATL
(Dec 8). From December 9 the job is scheduled every 15 minutes instead of twice an hour.

<details>
<summary><b>Tuning without fooling yourself</b></summary>

`tune.py` splits seasons into burn-in (warms up ratings, never scored), train (ranks parameter
combinations) and test (the last seasons, used only to report how the chosen combination does).
`walk_forward.py` repeats that for every season, tuning on all seasons before it, which is exactly
what you could have done live. The Elo defaults (k 15, home advantage 60 learned at rate 0.5,
carryover 0.65, back-to-back penalty 50, no travel penalty) are what walk-forward chose on
2015-16 to 2024-25.
</details>

<details>
<summary><b>Reading the numbers</b></summary>

- **Log loss / Brier**: lower is better; they reward confident predictions that turn out right
  and punish confident ones that don't. A coin flip scores 0.693 / 0.25.
- **Calibration**: within each bucket, predicted should match actual.
- **Accuracy**: good NBA models sit in the mid-60s percent. Much higher usually means data leakage.
- **Spread**: the expected home margin (28 Elo points = 1 point). Even sharp betting lines miss the
  final margin by about 10 points on average.
</details>

## All scripts

```bash
python scripts/fetch.py --start 2015 --end 2024            # games straight from stats.nba.com (nba_api)
python scripts/fetch_players.py --start 2015 --end 2024    # player minutes straight from stats.nba.com
python scripts/backtest.py --burn-in 1                     # Elo backtest + calibration table
python scripts/backtest.py --odds data/odds.csv            # ... plus model vs market, moneylines and spreads
python scripts/backtest.py --b2b-penalty 50 --home-k 0.5   # any Elo setting can be overridden
python scripts/tune.py --burn-in 1 --test 2                # tune Elo on early seasons, test on later ones
python scripts/walk_forward.py                             # re-tune before every season, score it
python scripts/walk_forward.py --players data/player_games.csv  # also tune a missing-minutes penalty
python scripts/availability_check.py --odds data/odds.csv  # do missing players explain Elo's / the market's misses?
python scripts/edge_check.py --players data/player_games.csv    # can model + missing players beat the market?
```

`fetch.py` / `fetch_players.py` call stats.nba.com through `nba_api`, which throttles rapid
requests (each season is retried with backoff) and blocks many cloud servers; `fetch_sdv.py`
gets the same data from anywhere. The odds file needs the columns
`date, home, away, home_ml, away_ml` (American moneylines; any common team naming) and optionally
`home_spread`; the bookmaker's margin is removed before scoring.


## Ideas for later

- Opening lines (softer than closing lines) are the most plausible place for an edge, if a source turns up.
- Separate offensive and defensive player ratings, and lineup-level ratings.
- A small web dashboard over the live predictions.
