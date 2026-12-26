# Paper-trading record

Updated 2026-12-26 16:43 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 97 | 64.9% | 0.6859 | 0.2443 |
| Elo only | 97 | 60.8% | 0.6736 | 0.2389 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 75 | 69.3% | 0.6494 |
| Elo only | 75 | 62.7% | 0.6448 |
| Market when the pick was locked | 75 | 61.3% | 0.6338 |
| Market at close | 26 | 69.2% | 0.5885 |
| Model, same games as the close | 26 | 73.1% | 0.6146 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 40 | 21-19 | -4.44 | -11.1% | 0 of 15 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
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
| 2026-12-25 | BOS | MIA | BOS | 74% | 131-85 | yes |
| 2026-12-25 | LAL | PHI | LAL | 68% | 104-126 | no |
| 2026-12-25 | MIN | OKC | OKC | 51% | 107-114 | yes |
| 2026-12-25 | GSW | DEN | DEN | 61% | 108-116 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-26 | ATL | CHA | ATL | 71% |
| 2026-12-26 | UTA | IND | IND | 69% |
| 2026-12-26 | BKN | NOP | BKN | 65% |
| 2026-12-26 | ORL | TOR | ORL | 63% |
