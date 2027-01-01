# Paper-trading record

Updated 2027-01-01 03:57 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 121 | 66.9% | 0.6681 | 0.2347 |
| Elo only | 121 | 62.8% | 0.6486 | 0.2277 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 99 | 70.7% | 0.6365 |
| Elo only | 99 | 64.6% | 0.6212 |
| Market when the pick was locked | 99 | 64.6% | 0.6262 |
| Market at close | 34 | 70.6% | 0.5912 |
| Model, same games as the close | 34 | 73.5% | 0.6040 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 49 | 26-23 | -4.82 | -9.8% | 0 of 19 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-27 | ORL | MIL | ORL | 75% | 113-92 | yes |
| 2026-12-27 | SAC | UTA | SAC | 51% | 117-122 | no |
| 2026-12-27 | DET | POR | DET | 65% | 104-97 | yes |
| 2026-12-27 | SAS | ATL | SAS | 56% | 132-96 | yes |
| 2026-12-27 | DEN | IND | DEN | 81% | 125-102 | yes |
| 2026-12-27 | GSW | MIN | MIN | 52% | 105-104 | no |
| 2026-12-28 | TOR | NOP | TOR | 65% | 108-95 | yes |
| 2026-12-28 | BOS | CLE | BOS | 79% | 134-120 | yes |
| 2026-12-28 | PHX | GSW | PHX | 78% | 110-107 | yes |
| 2026-12-29 | POR | BKN | POR | 67% | 132-118 | yes |
| 2026-12-29 | SAC | PHI | PHI | 72% | 85-128 | yes |
| 2026-12-29 | LAL | HOU | HOU | 63% | 131-113 | no |
| 2026-12-31 | MIN | DEN | DEN | 52% | 114-123 | yes |
| 2026-12-31 | SAC | BKN | BKN | 68% | 105-129 | yes |
| 2026-12-31 | PHX | NYK | PHX | 59% | 121-102 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-30 | PHX | PHI | PHX | 70% |
| 2026-12-30 | UTA | NYK | NYK | 77% |
| 2026-12-30 | GSW | HOU | HOU | 62% |
