# Paper-trading record

Updated 2026-12-29 20:43 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 115 | 66.1% | 0.6742 | 0.2374 |
| Elo only | 115 | 62.6% | 0.6526 | 0.2295 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 93 | 69.9% | 0.6420 |
| Elo only | 93 | 64.5% | 0.6244 |
| Market when the pick was locked | 93 | 64.5% | 0.6315 |
| Market at close | 32 | 71.9% | 0.5854 |
| Model, same games as the close | 32 | 71.9% | 0.6047 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 46 | 25-21 | -3.83 | -8.3% | 0 of 18 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-26 | ORL | TOR | ORL | 63% | 94-84 | yes |
| 2026-12-26 | LAC | MEM | MEM | 72% | 100-122 | yes |
| 2026-12-27 | HOU | OKC | HOU | 90% | 102-119 | no |
| 2026-12-27 | CLE | WAS | CLE | 84% | 123-104 | yes |
| 2026-12-27 | MIA | CHA | MIA | 78% | 123-129 | no |
| 2026-12-27 | NYK | BKN | NYK | 73% | 115-106 | yes |
| 2026-12-27 | ORL | MIL | ORL | 75% | 113-92 | yes |
| 2026-12-27 | SAC | UTA | SAC | 51% | 117-122 | no |
| 2026-12-27 | DET | POR | DET | 65% | 104-97 | yes |
| 2026-12-27 | SAS | ATL | SAS | 56% | 132-96 | yes |
| 2026-12-27 | DEN | IND | DEN | 81% | 125-102 | yes |
| 2026-12-27 | GSW | MIN | MIN | 52% | 105-104 | no |
| 2026-12-28 | TOR | NOP | TOR | 65% | 108-95 | yes |
| 2026-12-28 | BOS | CLE | BOS | 79% | 134-120 | yes |
| 2026-12-28 | PHX | GSW | PHX | 78% | 110-107 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-29 | POR | BKN | POR | 67% |
| 2026-12-29 | SAC | PHI | PHI | 72% |
| 2026-12-29 | LAL | HOU | HOU | 63% |
