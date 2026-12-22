# Paper-trading record

Updated 2026-12-21 21:55 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 76 | 64.5% | 0.7000 | 0.2506 |
| Elo only | 76 | 60.5% | 0.6792 | 0.2413 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 54 | 70.4% | 0.6551 |
| Elo only | 54 | 63.0% | 0.6415 |
| Market when the pick was locked | 54 | 61.1% | 0.6433 |
| Market at close | 13 | 69.2% | 0.6022 |
| Model, same games as the close | 13 | 76.9% | 0.6179 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 28 | 14-14 | -4.07 | -14.5% | 0 of 8 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-19 | CHA | POR | POR | 50% | 108-119 | yes |
| 2026-12-19 | ATL | ORL | ATL | 50% | 99-91 | yes |
| 2026-12-19 | DAL | CHI | DAL | 67% | 128-107 | yes |
| 2026-12-19 | DEN | LAL | DEN | 66% | 106-114 | no |
| 2026-12-20 | BKN | WAS | BKN | 68% | 105-102 | yes |
| 2026-12-20 | TOR | HOU | HOU | 78% | 108-106 | no |
| 2026-12-20 | MEM | PHX | MEM | 61% | 96-105 | no |
| 2026-12-20 | CLE | UTA | CLE | 82% | 119-115 | yes |
| 2026-12-20 | MIA | SAC | MIA | 88% | 119-107 | yes |
| 2026-12-20 | BOS | DET | BOS | 67% | 118-115 | yes |
| 2026-12-20 | MIL | GSW | GSW | 60% | 101-116 | yes |
| 2026-12-20 | LAC | IND | IND | 53% | 124-132 | yes |
| 2026-12-21 | CHA | PHI | CHA | 57% | 107-96 | yes |
| 2026-12-21 | CLE | NYK | CLE | 65% | 107-100 | yes |
| 2026-12-21 | ORL | SAC | ORL | 81% | 136-103 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-21 | BKN | POR | POR | 74% |
| 2026-12-21 | MIA | CHI | MIA | 81% |
| 2026-12-21 | LAL | IND | LAL | 78% |
| 2026-12-21 | LAC | DEN | DEN | 78% |
