# Paper-trading record

Updated 2026-12-20 19:03 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 68 | 60.3% | 0.7370 | 0.2671 |
| Elo only | 68 | 60.3% | 0.7009 | 0.2508 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 46 | 65.2% | 0.7019 |
| Elo only | 46 | 63.0% | 0.6670 |
| Market when the pick was locked | 46 | 56.5% | 0.6847 |
| Market at close | 11 | 63.6% | 0.6517 |
| Model, same games as the close | 11 | 72.7% | 0.6473 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 22 | 11-11 | -3.27 | -14.9% | 0 of 6 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-17 | PHI | DAL | PHI | 69% | 111-108 | yes |
| 2026-12-17 | DEN | ATL | DEN | 68% | 115-122 | no |
| 2026-12-18 | CHA | OKC | OKC | 62% | 121-109 | no |
| 2026-12-18 | WAS | NYK | NYK | 75% | 108-105 | no |
| 2026-12-18 | BOS | UTA | BOS | 91% | 144-129 | yes |
| 2026-12-18 | BKN | ORL | ORL | 56% | 97-101 | yes |
| 2026-12-18 | DET | CLE | DET | 55% | 118-109 | yes |
| 2026-12-18 | TOR | GSW | TOR | 58% | 115-112 | yes |
| 2026-12-19 | CHA | POR | POR | 50% | 108-119 | yes |
| 2026-12-19 | ATL | ORL | ATL | 50% | 99-91 | yes |
| 2026-12-19 | DAL | CHI | DAL | 67% | 128-107 | yes |
| 2026-12-19 | DEN | LAL | DEN | 66% | 106-114 | no |
| 2026-12-20 | BKN | WAS | BKN | 68% | 105-102 | yes |
| 2026-12-20 | TOR | HOU | HOU | 78% | 108-106 | no |
| 2026-12-20 | MEM | PHX | MEM | 61% | 96-105 | no |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-20 | CLE | UTA | CLE | 82% |
| 2026-12-20 | MIA | SAC | MIA | 88% |
| 2026-12-20 | BOS | DET | BOS | 67% |
| 2026-12-20 | MIL | GSW | GSW | 60% |
| 2026-12-20 | LAC | IND | IND | 53% |
