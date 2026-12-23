# Paper-trading record

Updated 2026-12-23 18:51 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 81 | 65.4% | 0.6896 | 0.2461 |
| Elo only | 81 | 60.5% | 0.6755 | 0.2397 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 59 | 71.2% | 0.6446 |
| Elo only | 59 | 62.7% | 0.6396 |
| Market when the pick was locked | 59 | 61.0% | 0.6385 |
| Market at close | 16 | 68.8% | 0.5654 |
| Model, same games as the close | 16 | 81.2% | 0.5709 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

| bets | won-lost | units | return | beat the closing line |
|---|---|---|---|---|
| 30 | 16-14 | -2.75 | -9.2% | 0 of 9 |

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-12-20 | TOR | HOU | HOU | 78% | 108-106 | no |
| 2026-12-20 | MEM | PHX | MEM | 61% | 96-105 | no |
| 2026-12-20 | CLE | UTA | CLE | 82% | 119-115 | yes |
| 2026-12-20 | MIA | SAC | MIA | 88% | 119-107 | yes |
| 2026-12-20 | BOS | DET | BOS | 67% | 118-115 | yes |
| 2026-12-20 | MIL | GSW | GSW | 60% | 101-116 | yes |
| 2026-12-20 | LAC | IND | IND | 53% | 124-132 | yes |
| 2026-12-21 | CHA | PHI | CHA | 57% | 107-96 | yes |
| 2026-12-21 | CLE | NYK | CLE | 65% | 107-100 | yes |
| 2026-12-21 | ORL | SAC | ORL | 81% | 136-103 | yes |
| 2026-12-21 | BKN | POR | POR | 74% | 112-95 | no |
| 2026-12-21 | MIA | CHI | MIA | 81% | 128-122 | yes |
| 2026-12-21 | LAL | IND | LAL | 78% | 109-108 | yes |
| 2026-12-21 | LAC | DEN | DEN | 78% | 88-126 | yes |
| 2026-12-22 | OKC | DET | DET | 55% | 117-127 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-23 | ATL | DET | DET | 55% |
| 2026-12-23 | ORL | CHA | ORL | 65% |
| 2026-12-23 | WAS | CLE | CLE | 80% |
| 2026-12-23 | BOS | POR | BOS | 84% |
| 2026-12-23 | BKN | SAS | SAS | 75% |
| 2026-12-23 | MIA | CHI | MIA | 83% |
| 2026-12-23 | NYK | UTA | NYK | 78% |
| 2026-12-23 | PHI | HOU | HOU | 78% |
| 2026-12-23 | MEM | TOR | MEM | 68% |
| 2026-12-23 | MIL | MIN | MIN | 78% |
| 2026-12-23 | NOP | OKC | OKC | 70% |
| 2026-12-23 | PHX | IND | PHX | 63% |
