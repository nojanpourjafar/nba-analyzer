# Paper-trading record

Updated 2026-12-19 21:21 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 62 | 61.3% | 0.7273 | 0.2626 |
| Elo only | 62 | 59.7% | 0.7057 | 0.2529 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 40 | 67.5% | 0.6816 |
| Elo only | 40 | 62.5% | 0.6693 |
| Market when the pick was locked | 40 | 57.5% | 0.6625 |
| Market at close | 9 | 66.7% | 0.6275 |
| Model, same games as the close | 9 | 77.8% | 0.6088 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 19 | 10-9 | -2.01 | -10.6% | 0 of 5 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-16 | IND | GSW | IND | 59% | 129-106 | yes |
| 2026-12-16 | ORL | CLE | ORL | 57% | 112-130 | no |
| 2026-12-16 | BKN | DAL | DAL | 53% | 118-124 | yes |
| 2026-12-16 | TOR | SAS | TOR | 55% | 93-106 | no |
| 2026-12-16 | MIN | LAL | LAL | 53% | 118-121 | yes |
| 2026-12-17 | IND | POR | IND | 52% | 100-108 | no |
| 2026-12-17 | PHI | DAL | PHI | 69% | 111-108 | yes |
| 2026-12-17 | DEN | ATL | DEN | 68% | 115-122 | no |
| 2026-12-18 | CHA | OKC | OKC | 62% | 121-109 | no |
| 2026-12-18 | WAS | NYK | NYK | 75% | 108-105 | no |
| 2026-12-18 | BOS | UTA | BOS | 91% | 144-129 | yes |
| 2026-12-18 | BKN | ORL | ORL | 56% | 97-101 | yes |
| 2026-12-18 | DET | CLE | DET | 55% | 118-109 | yes |
| 2026-12-18 | TOR | GSW | TOR | 58% | 115-112 | yes |
| 2026-12-19 | CHA | POR | POR | 50% | 108-119 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-19 | ATL | ORL | ATL | 50% |
| 2026-12-19 | DAL | CHI | DAL | 67% |
| 2026-12-19 | DEN | LAL | DEN | 66% |
