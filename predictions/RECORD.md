# Paper-trading record

Updated 2026-12-17 20:44 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 52 | 61.5% | 0.7302 | 0.2628 |
| Elo only | 52 | 57.7% | 0.7240 | 0.2609 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 30 | 70.0% | 0.6714 |
| Elo only | 30 | 60.0% | 0.6889 |
| Market when the pick was locked | 30 | 56.7% | 0.6589 |
| Market at close | 8 | 75.0% | 0.5868 |
| Model, same games as the close | 8 | 87.5% | 0.5431 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 12 | 8-4 | +1.59 | +13.2% | 0 of 4 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-05 | POR | MEM | MEM | 50% | 88-102 | yes |
| 2026-12-06 | UTA | MIL | UTA | 51% | 136-109 | yes |
| 2026-12-06 | CLE | ORL | ORL | 56% | 105-118 | yes |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-17 | IND | POR | IND | 52% |
| 2026-12-17 | PHI | DAL | PHI | 69% |
| 2026-12-17 | DEN | ATL | DEN | 68% |
