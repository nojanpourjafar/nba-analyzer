# Paper-trading record

Updated 2026-12-21 00:26 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 68 | 61.8% | 0.7132 | 0.2564 |
| Elo only | 68 | 60.3% | 0.6898 | 0.2459 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 46 | 67.4% | 0.6668 |
| Elo only | 46 | 63.0% | 0.6505 |
| Market when the pick was locked | 46 | 58.7% | 0.6525 |
| Market at close | 12 | 66.7% | 0.6086 |
| Model, same games as the close | 12 | 75.0% | 0.6120 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 23 | 12-11 | -2.93 | -12.8% | 0 of 7 |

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
| 2026-12-20 | BKN | WAS | BKN | 68% | 105-102 | yes |
| 2026-12-20 | TOR | HOU | HOU | 78% | 108-106 | no |
| 2026-12-20 | MEM | PHX | MEM | 61% | 96-105 | no |
| 2026-12-20 | CLE | UTA | CLE | 82% | 119-115 | yes |
| 2026-12-20 | MIA | SAC | MIA | 88% | 119-107 | yes |
| 2026-12-20 | BOS | DET | BOS | 67% | 118-115 | yes |
| 2026-12-20 | MIL | GSW | GSW | 60% | 101-116 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-19 | CHA | POR | POR | 50% |
| 2026-12-19 | ATL | ORL | ATL | 50% |
| 2026-12-19 | DAL | CHI | DAL | 67% |
| 2026-12-19 | DEN | LAL | DEN | 66% |
| 2026-12-20 | LAC | IND | IND | 53% |
