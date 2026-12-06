# Paper-trading record

Updated 2026-12-06 16:16 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 38 | 60.5% | 0.7471 | 0.2701 |
| Elo only | 38 | 57.9% | 0.7305 | 0.2632 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 16 | 75.0% | 0.6600 |
| Elo only | 16 | 62.5% | 0.6737 |
| Market when the pick was locked | 16 | 56.2% | 0.6566 |
| Market at close | 6 | 66.7% | 0.5756 |
| Model, same games as the close | 6 | 83.3% | 0.5086 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 8 | 6-2 | +2.48 | +31.0% | 0 of 3 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-02 | PHI | DEN | DEN | 74% | 119-103 | no |
| 2026-12-02 | BOS | CHA | BOS | 85% | 105-99 | yes |
| 2026-12-02 | DAL | ORL | ORL | 58% | 96-104 | yes |
| 2026-12-02 | MIL | NYK | NYK | 82% | 114-103 | no |
| 2026-12-02 | NOP | LAL | LAL | 81% | 123-129 | yes |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-06 | UTA | MIL | UTA | 51% |
| 2026-12-06 | CLE | ORL | ORL | 56% |
| 2026-12-06 | NYK | WAS | NYK | 82% |
| 2026-12-06 | MIN | LAC | MIN | 70% |
| 2026-12-06 | OKC | LAL | OKC | 54% |
