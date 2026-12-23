# Paper-trading record

Updated 2026-12-22 19:26 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 80 | 65.0% | 0.6908 | 0.2466 |
| Elo only | 80 | 61.3% | 0.6747 | 0.2392 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 58 | 70.7% | 0.6455 |
| Elo only | 58 | 63.8% | 0.6379 |
| Market when the pick was locked | 58 | 62.1% | 0.6372 |
| Market at close | 15 | 73.3% | 0.5553 |
| Model, same games as the close | 15 | 80.0% | 0.5693 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 29 | 15-14 | -3.71 | -12.8% | 0 of 8 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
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
| 2026-12-21 | BKN | POR | POR | 74% | 112-95 | no |
| 2026-12-21 | MIA | CHI | MIA | 81% | 128-122 | yes |
| 2026-12-21 | LAL | IND | LAL | 78% | 109-108 | yes |
| 2026-12-21 | LAC | DEN | DEN | 78% | 88-126 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-22 | OKC | DET | DET | 55% |
