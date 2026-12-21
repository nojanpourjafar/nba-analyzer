# Paper-trading record

Updated 2026-12-21 16:39 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 73 | 63.0% | 0.7123 | 0.2562 |
| Elo only | 73 | 61.6% | 0.6819 | 0.2421 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 51 | 68.6% | 0.6699 |
| Elo only | 51 | 64.7% | 0.6431 |
| Market when the pick was locked | 51 | 60.8% | 0.6496 |
| Market at close | 13 | 69.2% | 0.6022 |
| Model, same games as the close | 13 | 76.9% | 0.6179 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 26 | 12-14 | -5.93 | -22.8% | 0 of 8 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-18 | BKN | ORL | ORL | 56% | 97-101 | yes |
| 2026-12-18 | DET | CLE | DET | 55% | 118-109 | yes |
| 2026-12-18 | TOR | GSW | TOR | 58% | 115-112 | yes |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-21 | CHA | PHI | CHA | 57% |
| 2026-12-21 | CLE | NYK | CLE | 65% |
| 2026-12-21 | ORL | SAC | ORL | 81% |
| 2026-12-21 | BKN | POR | POR | 74% |
| 2026-12-21 | MIA | CHI | MIA | 81% |
