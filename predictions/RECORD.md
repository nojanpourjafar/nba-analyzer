# Paper-trading record

Updated 2026-12-18 16:54 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 55 | 60.0% | 0.7310 | 0.2635 |
| Elo only | 55 | 58.2% | 0.7153 | 0.2569 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 33 | 66.7% | 0.6782 |
| Elo only | 33 | 60.6% | 0.6775 |
| Market when the pick was locked | 33 | 57.6% | 0.6558 |
| Market at close | 9 | 66.7% | 0.6275 |
| Model, same games as the close | 9 | 77.8% | 0.6088 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 15 | 8-7 | -1.41 | -9.4% | 0 of 5 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-06 | NYK | WAS | NYK | 82% | 112-115 | no |
| 2026-12-06 | MIN | LAC | MIN | 70% | 105-104 | yes |
| 2026-12-06 | OKC | LAL | OKC | 54% | 113-117 | no |
| 2026-12-08 | MEM | SAS | SAS | 73% | 91-109 | yes |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-18 | CHA | OKC | OKC | 62% |
| 2026-12-18 | WAS | NYK | NYK | 75% |
| 2026-12-18 | BOS | UTA | BOS | 91% |
| 2026-12-18 | BKN | ORL | ORL | 56% |
| 2026-12-18 | DET | CLE | DET | 55% |
| 2026-12-18 | TOR | GSW | TOR | 58% |
