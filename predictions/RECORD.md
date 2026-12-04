# Paper-trading record

Updated 2026-12-04 04:10 ET. Each game is predicted in the 3 hours before tip-off, with the latest injury report, and committed to this repository before it starts; the commit history is the timestamp.

## So far

| model | games | accuracy | log loss | Brier |
|---|---|---|---|---|
| Model (Elo + lineups) | 24 | 54.2% | 0.7602 | 0.2776 |
| Elo only | 24 | 58.3% | 0.7263 | 0.2625 |

## Against the betting market

DraftKings moneylines via ESPN, margin removed, recorded by the same job before tip-off.

|  | games | accuracy | log loss |
|---|---|---|---|
| Model | 2 | 100.0% | 0.2084 |
| Elo only | 2 | 100.0% | 0.2247 |
| Market when the pick was locked | 2 | 100.0% | 0.2467 |
| Market at close | 1 | 100.0% | 0.2522 |
| Model, same games as the close | 1 | 100.0% | 0.2246 |

Paper bets: 1 unit wherever the model's chance beats the market's by 5% or more, at the line when the pick was locked. The backtest found no edge, so expect a slow loss.

## Latest results

| date | home | away | pick | confidence | score | correct |
|---|---|---|---|---|---|---|
| 2026-11-30 | BKN | OKC | OKC | 74% | 101-109 | yes |
| 2026-11-30 | HOU | LAL | HOU | 58% | 110-105 | yes |
| 2026-11-30 | DAL | BOS | BOS | 65% | 101-125 | yes |
| 2026-11-30 | MIL | SAS | SAS | 85% | 132-125 | no |
| 2026-11-30 | SAC | NOP | NOP | 53% | 105-113 | yes |
| 2026-12-01 | CLE | IND | CLE | 68% | 107-124 | no |
| 2026-12-01 | PHI | MEM | PHI | 58% | 103-97 | yes |
| 2026-12-01 | MIA | ATL | MIA | 61% | 105-100 | yes |
| 2026-12-01 | CHI | NYK | NYK | 76% | 123-117 | no |
| 2026-12-01 | HOU | TOR | HOU | 78% | 119-114 | yes |
| 2026-12-01 | PHX | LAC | PHX | 72% | 94-104 | no |
| 2026-12-01 | POR | MIN | POR | 56% | 104-113 | no |
| 2026-12-01 | GSW | UTA | GSW | 67% | 110-114 | no |
| 2026-12-03 | MIA | WAS | MIA | 83% | 125-121 | yes |
| 2026-12-03 | POR | UTA | POR | 80% | 118-109 | yes |

## Upcoming

| date | home | away | pick | confidence |
|---|---|---|---|---|
| 2026-12-02 | DET | MEM | DET | 65% |
| 2026-12-02 | PHI | DEN | DEN | 74% |
| 2026-12-02 | BOS | CHA | BOS | 85% |
| 2026-12-02 | DAL | ORL | ORL | 58% |
| 2026-12-02 | MIL | NYK | NYK | 82% |
| 2026-12-02 | NOP | LAL | LAL | 81% |
| 2026-12-02 | OKC | BKN | OKC | 84% |
| 2026-12-02 | PHX | SAC | PHX | 83% |
| 2026-12-02 | LAC | MIN | MIN | 60% |
| 2026-12-02 | ATL | IND | ATL | 71% |
| 2026-12-02 | SAS | TOR | SAS | 82% |
