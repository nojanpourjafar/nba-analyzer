# Paper-trading record

Updated 2026-12-30 20:10 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 118 | 66.1% | 0.6717 | 0.2364 |
| Elo only | 118 | 62.7% | 0.6478 | 0.2273 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 96 | 69.8% | 0.6399 |
| Elo only | 96 | 64.6% | 0.6194 |
| Market when the pick was locked | 96 | 64.6% | 0.6268 |
| Market at close | 32 | 71.9% | 0.5854 |
| Model, same games as the close | 32 | 71.9% | 0.6047 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 48 | 25-23 | -5.83 | -12.1% | 0 of 18 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-27 | CLE | WAS | CLE | 84% | 123-104 | yes |
| 2026-12-27 | MIA | CHA | MIA | 78% | 123-129 | no |
| 2026-12-27 | NYK | BKN | NYK | 73% | 115-106 | yes |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-30 | PHX | PHI | PHX | 70% |
| 2026-12-30 | UTA | NYK | NYK | 77% |
| 2026-12-30 | GSW | HOU | HOU | 62% |
