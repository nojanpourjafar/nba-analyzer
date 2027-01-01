# Paper-trading record

Updated 2027-01-01 15:49 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 124 | 66.9% | 0.6647 | 0.2332 |
| Elo only | 124 | 62.9% | 0.6478 | 0.2274 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 102 | 70.6% | 0.6332 |
| Elo only | 102 | 64.7% | 0.6211 |
| Market when the pick was locked | 102 | 64.7% | 0.6265 |
| Market at close | 36 | 72.2% | 0.5844 |
| Model, same games as the close | 36 | 75.0% | 0.5877 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 51 | 28-23 | -3.75 | -7.4% | 0 of 21 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-27 | SAS | ATL | SAS | 56% | 132-96 | yes |
| 2026-12-27 | DEN | IND | DEN | 81% | 125-102 | yes |
| 2026-12-27 | GSW | MIN | MIN | 52% | 105-104 | no |
| 2026-12-28 | TOR | NOP | TOR | 65% | 108-95 | yes |
| 2026-12-28 | BOS | CLE | BOS | 79% | 134-120 | yes |
| 2026-12-28 | PHX | GSW | PHX | 78% | 110-107 | yes |
| 2026-12-29 | POR | BKN | POR | 67% | 132-118 | yes |
| 2026-12-29 | SAC | PHI | PHI | 72% | 85-128 | yes |
| 2026-12-29 | LAL | HOU | HOU | 63% | 131-113 | no |
| 2026-12-30 | PHX | PHI | PHX | 70% | 123-117 | yes |
| 2026-12-30 | UTA | NYK | NYK | 77% | 111-115 | yes |
| 2026-12-30 | GSW | HOU | HOU | 62% | 106-105 | no |
| 2026-12-31 | MIN | DEN | DEN | 52% | 114-123 | yes |
| 2026-12-31 | SAC | BKN | BKN | 68% | 105-129 | yes |
| 2026-12-31 | PHX | NYK | PHX | 59% | 121-102 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2027-01-01 | WAS | SAS | SAS | 83% |
