# Paper-trading record

Updated 2027-01-02 03:37 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 126 | 67.5% | 0.6569 | 0.2299 |
| Elo only | 126 | 63.5% | 0.6406 | 0.2242 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 104 | 71.2% | 0.6244 |
| Elo only | 104 | 65.4% | 0.6128 |
| Market when the pick was locked | 104 | 65.4% | 0.6194 |
| Market at close | 37 | 73.0% | 0.5767 |
| Model, same games as the close | 37 | 75.7% | 0.5762 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 52 | 29-23 | -3.45 | -6.6% | 0 of 22 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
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
| 2027-01-01 | WAS | SAS | SAS | 83% | 101-120 | yes |
| 2027-01-01 | UTA | BOS | BOS | 85% | 107-121 | yes |
