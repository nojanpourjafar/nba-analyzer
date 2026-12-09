# Paper-trading record

Updated 2026-12-08 19:06 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 43 | 60.5% | 0.7554 | 0.2731 |
| Elo only | 43 | 58.1% | 0.7397 | 0.2670 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 21 | 71.4% | 0.6978 |
| Elo only | 21 | 61.9% | 0.7060 |
| Market when the pick was locked | 21 | 52.4% | 0.6841 |
| Market at close | 7 | 71.4% | 0.5729 |
| Model, same games as the close | 7 | 85.7% | 0.5308 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 10 | 7-3 | +2.40 | +24.0% | 0 of 4 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-02 | OKC | BKN | OKC | 84% | 111-119 | no |
| 2026-12-02 | PHX | SAC | PHX | 83% | 116-101 | yes |
| 2026-12-02 | LAC | MIN | MIN | 60% | 122-124 | yes |
| 2026-12-02 | ATL | IND | ATL | 71% | 119-127 | no |
| 2026-12-02 | SAS | TOR | SAS | 82% | 120-109 | yes |
| 2026-12-03 | MIA | WAS | MIA | 83% | 125-121 | yes |
| 2026-12-03 | POR | UTA | POR | 80% | 118-109 | yes |
| 2026-12-04 | ATL | PHI | ATL | 62% | 107-98 | yes |
| 2026-12-05 | DET | BOS | BOS | 56% | 103-117 | yes |
| 2026-12-05 | POR | MEM | MEM | 50% | 88-102 | yes |
| 2026-12-06 | UTA | MIL | UTA | 51% | 136-109 | yes |
| 2026-12-06 | CLE | ORL | ORL | 56% | 105-118 | yes |
| 2026-12-06 | NYK | WAS | NYK | 82% | 112-115 | no |
| 2026-12-06 | MIN | LAC | MIN | 70% | 105-104 | yes |
| 2026-12-06 | OKC | LAL | OKC | 54% | 113-117 | no |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-08 | MEM | SAS | SAS | 73% |
