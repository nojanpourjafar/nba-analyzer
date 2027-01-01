# Paper-trading record

Updated 2026-12-31 20:39 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 123 | 66.7% | 0.6658 | 0.2338 |
| Elo only | 123 | 62.6% | 0.6477 | 0.2273 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 101 | 70.3% | 0.6343 |
| Elo only | 101 | 64.4% | 0.6206 |
| Market when the pick was locked | 101 | 65.3% | 0.6254 |
| Market at close | 35 | 74.3% | 0.5800 |
| Model, same games as the close | 35 | 74.3% | 0.5894 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 50 | 27-23 | -4.76 | -9.5% | 0 of 20 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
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
| 2026-12-30 | PHX | PHI | PHX | 70% | 123-117 | yes |
| 2026-12-30 | UTA | NYK | NYK | 77% | 111-115 | yes |
| 2026-12-30 | GSW | HOU | HOU | 62% | 106-105 | no |
| 2026-12-31 | MIN | DEN | DEN | 52% | 114-123 | yes |
| 2026-12-31 | SAC | BKN | BKN | 68% | 105-129 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-31 | PHX | NYK | PHX | 59% |
