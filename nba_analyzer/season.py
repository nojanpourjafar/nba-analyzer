"""Season projections: the rest of the regular season, the play-in and the playoffs, simulated.

Each team's strength is the model's own view of it: its Elo rating and its full-strength lineup
value, weighted as the fitted model weights them. Every remaining game is played out with the
model's win probability (home court included), thousands of times. So that a projection is not
over-confident about teams whose true strength will drift over the months ahead, every simulated
season also nudges each team's strength by a random amount (`sigma`, in log-odds), chosen by
projecting past seasons from December 1 and checking against what happened.

Seeding follows the current NBA format: per conference, seeds 1-6 go straight to the playoffs,
7-10 play the play-in (7 v 8, winner is the 7 seed; 9 v 10, winner plays the 7-8 loser for the 8
seed), then best-of-seven series with home court to the better record. Ties in the standings are
broken at random, a simplification of the NBA's tie-breakers.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from nba_analyzer.elo import ELO_PER_POINT
from nba_analyzer.live import FEATURE_SET, LiveModel, player_values

EAST = [
    "ATL",
    "BOS",
    "BKN",
    "CHA",
    "CHI",
    "CLE",
    "DET",
    "IND",
    "MIA",
    "MIL",
    "NYK",
    "ORL",
    "PHI",
    "TOR",
    "WAS",
]
WEST = [
    "DAL",
    "DEN",
    "GSW",
    "HOU",
    "LAC",
    "LAL",
    "MEM",
    "MIN",
    "NOP",
    "OKC",
    "PHX",
    "POR",
    "SAC",
    "SAS",
    "UTA",
]
SIGMA = 0.30  # strength drift over a season, log-odds: 80% ranges cover ~79% on 2021-22 to 2023-24


def team_strengths(model: LiveModel) -> tuple[pd.Series, float]:
    """(strength per team, home-court constant), both in log-odds of winning.

    A game's home win chance is sigmoid(home_const + strength[home] - strength[away]), exactly the
    fitted model with both teams at full strength and no back-to-back.
    """
    w = dict(zip(["const", *FEATURE_SET], model.weights, strict=True))
    teams = EAST + WEST
    elo = np.array([model.elo.rating(t) for t in teams])
    lineup = np.array([player_values(model.rated, t, model.season).sum() for t in teams])
    strength = w["elo"] * elo / ELO_PER_POINT / 10 + w["lineup"] * lineup
    home_const = w["const"] + w["elo"] * model.elo.home_adv / ELO_PER_POINT / 10
    return pd.Series(strength - strength.mean(), index=teams), float(home_const)


def _sigmoid(x):
    return 1 / (1 + np.exp(-x))


def _series(rng, s, hc, hi, lo):
    """Best-of-seven, home court to `hi` (games 1, 2, 5, 7). Returns the winner per simulation."""
    rows = np.arange(len(hi))
    p_home = _sigmoid(hc + s[rows, hi] - s[rows, lo])  # hi at home
    p_away = _sigmoid(-hc + s[rows, hi] - s[rows, lo])  # hi on the road
    probs = np.stack([p_home, p_home, p_away, p_away, p_home, p_away, p_home], axis=1)
    wins = (rng.random(probs.shape) < probs).sum(axis=1)  # playing all 7 never changes the winner
    return np.where(wins >= 4, hi, lo)


def _game(rng, s, hc, home, away):
    rows = np.arange(len(home))
    won = rng.random(len(home)) < _sigmoid(hc + s[rows, home] - s[rows, away])
    return np.where(won, home, away), np.where(won, away, home)


def simulate(
    strength: pd.Series,
    home_const: float,
    played: pd.DataFrame,
    remaining: pd.DataFrame,
    n: int = 10_000,
    sigma: float = SIGMA,
    seed: int = 0,
) -> pd.DataFrame:
    """Project the season. played / remaining: games with home, away (played also home_win);
    remaining games with no teams yet are skipped.

    Returns one row per team: wins and losses so far, projected wins (mean and 10th-90th
    percentile), and the chances of a top-6 seed, of making the playoffs (directly or through
    the play-in), of reaching the conference finals, winning the conference and the title; plus
    games left and schedule_rank (1 = hardest remaining schedule, by the model's team strengths).
    """
    rng = np.random.default_rng(seed)
    teams = list(strength.index)
    idx = {t: i for i, t in enumerate(teams)}
    # Games whose teams aren't decided yet (NBA Cup knockouts before the group stage ends) can't
    # be simulated; they are left out until the schedule names the teams.
    remaining = remaining[remaining["home"].isin(idx) & remaining["away"].isin(idx)]
    k = len(teams)
    wins_now = np.zeros(k)
    losses_now = np.zeros(k)
    for h, a, hw in zip(played["home"].map(idx), played["away"].map(idx), played["home_win"], strict=True):
        wins_now[h if hw else a] += 1
        losses_now[a if hw else h] += 1

    s = strength.to_numpy() + rng.normal(0, sigma, (n, k))  # each simulated season's true strengths
    h = remaining["home"].map(idx).to_numpy()
    a = remaining["away"].map(idx).to_numpy()
    home_won = rng.random((n, len(h))) < _sigmoid(home_const + s[:, h] - s[:, a])
    wins = np.tile(wins_now, (n, 1))
    np.add.at(wins.T, h, home_won.T)
    np.add.at(wins.T, a, ~home_won.T)

    rank_key = wins + rng.random((n, k)) * 0.5  # random tie-breaks
    rows = np.arange(n)
    counts = {key: np.zeros(k) for key in ("top6", "playoffs", "conf_finals", "conf", "title")}
    champs = []
    for conf in (EAST, WEST):
        members = np.array([idx[t] for t in conf])
        order = members[np.argsort(-rank_key[:, members], axis=1)]  # n x 15, best first
        seeds = [order[:, i] for i in range(10)]
        for i in range(6):
            np.add.at(counts["top6"], seeds[i], 1)
        seven, loser78 = _game(rng, s, home_const, seeds[6], seeds[7])
        nine, _ = _game(rng, s, home_const, seeds[8], seeds[9])
        eight, _ = _game(rng, s, home_const, loser78, nine)
        field = [*seeds[:6], seven, eight]  # seeds 1..8
        for team in field:
            np.add.at(counts["playoffs"], team, 1)

        def better(x, y):  # home court to the better regular-season record
            return np.where(rank_key[rows, x] >= rank_key[rows, y], x, y)

        def play(x, y):
            hi = better(x, y)
            return _series(rng, s, home_const, hi, np.where(hi == x, y, x))

        r1 = [
            play(field[0], field[7]),
            play(field[3], field[4]),
            play(field[2], field[5]),
            play(field[1], field[6]),
        ]
        semis = [play(r1[0], r1[1]), play(r1[2], r1[3])]
        for team in semis:
            np.add.at(counts["conf_finals"], team, 1)
        champ = play(semis[0], semis[1])
        np.add.at(counts["conf"], champ, 1)
        champs.append(champ)
    hi = np.where(rank_key[rows, champs[0]] >= rank_key[rows, champs[1]], champs[0], champs[1])
    title = _series(rng, s, home_const, hi, np.where(hi == champs[0], champs[1], champs[0]))
    np.add.at(counts["title"], title, 1)

    games_total = wins_now + losses_now + np.bincount(h, minlength=k) + np.bincount(a, minlength=k)
    # How strong each team's remaining opponents are on average (its strength scale, 0 = average).
    base = strength.to_numpy()
    opp_sum = np.bincount(h, weights=base[a], minlength=k) + np.bincount(a, weights=base[h], minlength=k)
    left = np.bincount(h, minlength=k) + np.bincount(a, minlength=k)
    opp_strength = np.where(left > 0, opp_sum / np.maximum(left, 1), np.nan)
    out = pd.DataFrame(
        {
            "team": teams,
            "conference": ["East" if t in EAST else "West" for t in teams],
            "wins": wins_now.astype(int),
            "losses": losses_now.astype(int),
            "proj_wins": wins.mean(axis=0),
            "proj_losses": games_total - wins.mean(axis=0),
            "wins_lo": np.percentile(wins, 10, axis=0),
            "wins_hi": np.percentile(wins, 90, axis=0),
            **{f"p_{key}": value / n for key, value in counts.items()},
            "games_left": left,
            "schedule_rank": pd.Series(opp_strength).rank(ascending=False, method="min").to_numpy(),
        }
    )
    return out.sort_values("proj_wins", ascending=False).reset_index(drop=True)


HISTORY_COLUMNS = ["date", "team", "proj_wins", "p_playoffs", "p_title"]


def log_projections(projections: pd.DataFrame, day: pd.Timestamp, path) -> bool:
    """Keep the first projection of each day (append-only), for charts of how the odds move."""
    from pathlib import Path

    path = Path(path)
    stamp = pd.Timestamp(day).strftime("%Y-%m-%d")
    if path.exists() and stamp in set(pd.read_csv(path)["date"].astype(str)):
        return False
    rows = projections.assign(date=stamp)[HISTORY_COLUMNS].round(
        {"proj_wins": 1, "p_playoffs": 4, "p_title": 4}
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(path, mode="a", header=not path.exists(), index=False)
    return True
