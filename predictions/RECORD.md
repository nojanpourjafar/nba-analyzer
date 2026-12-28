# Paper-trading record

Updated 2026-12-28 18:20 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 112 | 65.2% | 0.6841 | 0.2419 |
| Elo only | 112 | 61.6% | 0.6612 | 0.2335 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 90 | 68.9% | 0.6533 |
| Elo only | 90 | 63.3% | 0.6342 |
| Market when the pick was locked | 90 | 63.3% | 0.6411 |
| Market at close | 32 | 71.9% | 0.5854 |
| Model, same games as the close | 32 | 71.9% | 0.6047 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 46 | 25-21 | -3.83 | -8.3% | 0 of 18 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-26 | ATL | CHA | ATL | 71% | 107-111 | no |
| 2026-12-26 | UTA | IND | IND | 69% | 114-118 | yes |
| 2026-12-26 | BKN | NOP | BKN | 65% | 113-110 | yes |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-28 | TOR | NOP | TOR | 65% |
| 2026-12-28 | BOS | CLE | BOS | 79% |
| 2026-12-28 | PHX | GSW | PHX | 78% |
