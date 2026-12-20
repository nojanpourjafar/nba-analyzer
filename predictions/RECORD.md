# Paper-trading record

Updated 2026-12-20 03:33 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 59 | 61.0% | 0.7299 | 0.2633 |
| Elo only | 59 | 61.0% | 0.7036 | 0.2514 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 37 | 67.6% | 0.6821 |
| Elo only | 37 | 64.9% | 0.6630 |
| Market when the pick was locked | 37 | 59.5% | 0.6563 |
| Market at close | 10 | 70.0% | 0.6173 |
| Model, same games as the close | 10 | 80.0% | 0.6168 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 17 | 8-9 | -3.41 | -20.1% | 0 of 6 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-16 | BOS | WAS | BOS | 86% | 119-114 | yes |
| 2026-12-16 | CHA | LAC | CHA | 58% | 109-86 | yes |
| 2026-12-16 | DET | PHX | DET | 65% | 108-120 | no |
| 2026-12-16 | IND | GSW | IND | 59% | 129-106 | yes |
| 2026-12-16 | ORL | CLE | ORL | 57% | 112-130 | no |
| 2026-12-16 | BKN | DAL | DAL | 53% | 118-124 | yes |
| 2026-12-16 | TOR | SAS | TOR | 55% | 93-106 | no |
| 2026-12-16 | MIN | LAL | LAL | 53% | 118-121 | yes |
| 2026-12-17 | IND | POR | IND | 52% | 100-108 | no |
| 2026-12-17 | PHI | DAL | PHI | 69% | 111-108 | yes |
| 2026-12-17 | DEN | ATL | DEN | 68% | 115-122 | no |
| 2026-12-19 | CHA | POR | POR | 50% | 108-119 | yes |
| 2026-12-19 | ATL | ORL | ATL | 50% | 99-91 | yes |
| 2026-12-19 | DAL | CHI | DAL | 67% | 128-107 | yes |
| 2026-12-19 | DEN | LAL | DEN | 66% | 106-114 | no |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-18 | CHA | OKC | OKC | 62% |
| 2026-12-18 | WAS | NYK | NYK | 75% |
| 2026-12-18 | BOS | UTA | BOS | 91% |
| 2026-12-18 | BKN | ORL | ORL | 56% |
| 2026-12-18 | DET | CLE | DET | 55% |
| 2026-12-18 | TOR | GSW | TOR | 58% |
