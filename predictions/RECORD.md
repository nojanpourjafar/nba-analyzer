# Paper-trading record

Updated 2026-12-27 21:28 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 109 | 65.1% | 0.6903 | 0.2446 |
| Elo only | 109 | 61.5% | 0.6634 | 0.2345 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 87 | 69.0% | 0.6600 |
| Elo only | 87 | 63.2% | 0.6360 |
| Market when the pick was locked | 87 | 63.2% | 0.6453 |
| Market at close | 32 | 71.9% | 0.5854 |
| Model, same games as the close | 32 | 71.9% | 0.6047 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 45 | 24-21 | -4.66 | -10.4% | 0 of 18 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-25 | LAL | PHI | LAL | 68% | 104-126 | no |
| 2026-12-25 | MIN | OKC | OKC | 51% | 107-114 | yes |
| 2026-12-25 | GSW | DEN | DEN | 61% | 108-116 | yes |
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
| 2026-12-27 | SAS | ATL | SAS | 56% | 132-96 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-27 | DET | POR | DET | 65% |
| 2026-12-27 | DEN | IND | DEN | 81% |
| 2026-12-27 | GSW | MIN | MIN | 52% |
