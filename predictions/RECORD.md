# Paper-trading record

Updated 2026-12-27 17:38 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 102 | 65.7% | 0.6799 | 0.2414 |
| Elo only | 102 | 61.8% | 0.6708 | 0.2376 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 80 | 70.0% | 0.6440 |
| Elo only | 80 | 63.7% | 0.6429 |
| Market when the pick was locked | 80 | 62.5% | 0.6320 |
| Market at close | 27 | 70.4% | 0.5888 |
| Model, same games as the close | 27 | 74.1% | 0.6054 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 43 | 23-20 | -3.92 | -9.1% | 0 of 16 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-23 | NYK | UTA | NYK | 78% | 114-127 | no |
| 2026-12-23 | PHI | HOU | HOU | 78% | 97-124 | yes |
| 2026-12-23 | MEM | TOR | MEM | 68% | 141-104 | yes |
| 2026-12-23 | MIL | MIN | MIN | 78% | 96-104 | yes |
| 2026-12-23 | NOP | OKC | OKC | 70% | 98-108 | yes |
| 2026-12-23 | PHX | IND | PHX | 63% | 82-111 | no |
| 2026-12-25 | BOS | MIA | BOS | 74% | 131-85 | yes |
| 2026-12-25 | LAL | PHI | LAL | 68% | 104-126 | no |
| 2026-12-25 | MIN | OKC | OKC | 51% | 107-114 | yes |
| 2026-12-25 | GSW | DEN | DEN | 61% | 108-116 | yes |
| 2026-12-26 | ATL | CHA | ATL | 71% | 107-111 | no |
| 2026-12-26 | UTA | IND | IND | 69% | 114-118 | yes |
| 2026-12-26 | BKN | NOP | BKN | 65% | 113-110 | yes |
| 2026-12-26 | ORL | TOR | ORL | 63% | 94-84 | yes |
| 2026-12-26 | LAC | MEM | MEM | 72% | 100-122 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-27 | HOU | OKC | HOU | 90% |
| 2026-12-27 | CLE | WAS | CLE | 84% |
| 2026-12-27 | MIA | CHA | MIA | 78% |
| 2026-12-27 | NYK | BKN | NYK | 73% |
| 2026-12-27 | ORL | MIL | ORL | 75% |
| 2026-12-27 | SAC | UTA | SAC | 51% |
| 2026-12-27 | DET | POR | DET | 65% |
| 2026-12-27 | SAS | ATL | SAS | 56% |
| 2026-12-27 | DEN | IND | DEN | 81% |
| 2026-12-27 | GSW | MIN | MIN | 52% |
