# Paper-trading record

Updated 2026-12-26 20:03 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 99 | 64.6% | 0.6881 | 0.2454 |
| Elo only | 99 | 60.6% | 0.6754 | 0.2398 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 77 | 68.8% | 0.6532 |
| Elo only | 77 | 62.3% | 0.6478 |
| Market when the pick was locked | 77 | 61.0% | 0.6386 |
| Market at close | 27 | 70.4% | 0.5888 |
| Model, same games as the close | 27 | 74.1% | 0.6054 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 42 | 22-20 | -4.69 | -11.2% | 0 of 16 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-23 | BOS | POR | BOS | 84% | 107-104 | yes |
| 2026-12-23 | BKN | SAS | SAS | 75% | 90-94 | yes |
| 2026-12-23 | MIA | CHI | MIA | 83% | 110-143 | no |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-26 | BKN | NOP | BKN | 65% |
| 2026-12-26 | ORL | TOR | ORL | 63% |
| 2026-12-26 | LAC | MEM | MEM | 72% |
