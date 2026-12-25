# Paper-trading record

Updated 2026-12-25 14:17 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 93 | 64.5% | 0.6872 | 0.2448 |
| Elo only | 93 | 61.3% | 0.6715 | 0.2378 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 71 | 69.0% | 0.6491 |
| Elo only | 71 | 63.4% | 0.6404 |
| Market when the pick was locked | 71 | 62.0% | 0.6327 |
| Market at close | 24 | 66.7% | 0.5984 |
| Model, same games as the close | 24 | 70.8% | 0.6329 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 37 | 19-18 | -5.36 | -14.5% | 0 of 14 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-21 | LAL | IND | LAL | 78% | 109-108 | yes |
| 2026-12-21 | LAC | DEN | DEN | 78% | 88-126 | yes |
| 2026-12-22 | OKC | DET | DET | 55% | 117-127 | yes |
| 2026-12-23 | ATL | DET | DET | 55% | 129-102 | no |
| 2026-12-23 | ORL | CHA | ORL | 65% | 114-129 | no |
| 2026-12-23 | WAS | CLE | CLE | 80% | 112-125 | yes |
| 2026-12-23 | BOS | POR | BOS | 84% | 107-104 | yes |
| 2026-12-23 | BKN | SAS | SAS | 75% | 90-94 | yes |
| 2026-12-23 | MIA | CHI | MIA | 83% | 110-143 | no |
| 2026-12-23 | NYK | UTA | NYK | 78% | 114-127 | no |
| 2026-12-23 | PHI | HOU | HOU | 78% | 97-124 | yes |
| 2026-12-23 | MEM | TOR | MEM | 68% | 141-104 | yes |
| 2026-12-23 | MIL | MIN | MIN | 78% | 96-104 | yes |
| 2026-12-23 | NOP | OKC | OKC | 70% | 98-108 | yes |
| 2026-12-23 | PHX | IND | PHX | 63% | 82-111 | no |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-25 | BOS | MIA | BOS | 74% |
| 2026-12-25 | LAL | PHI | LAL | 68% |
