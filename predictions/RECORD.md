# Paper-trading record

Updated 2026-12-05 21:49 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 36 | 58.3% | 0.7534 | 0.2729 |
| Elo only | 36 | 61.1% | 0.7203 | 0.2579 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 14 | 71.4% | 0.6639 |
| Elo only | 14 | 71.4% | 0.6392 |
| Market when the pick was locked | 14 | 57.1% | 0.6545 |
| Market at close | 5 | 80.0% | 0.5055 |
| Model, same games as the close | 5 | 80.0% | 0.4732 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 6 | 5-1 | +2.06 | +34.4% | 0 of 2 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-01 | GSW | UTA | GSW | 67% | 110-114 | no |
| 2026-12-02 | DET | MEM | DET | 65% | 97-89 | yes |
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

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-05 | DET | BOS | BOS | 56% |
| 2026-12-05 | POR | MEM | MEM | 50% |
