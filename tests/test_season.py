"""Season projections: the simulation's bookkeeping is exact and stronger teams project better."""

import numpy as np
import pandas as pd
import pytest

from nba_analyzer.season import EAST, WEST, simulate

TEAMS = EAST + WEST


def _schedule(rounds: int, seed: int = 1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    games = []
    for _ in range(rounds):
        order = rng.permutation(TEAMS)
        games += [(order[i], order[i + 1]) for i in range(0, 30, 2)]
    return pd.DataFrame(games, columns=["home", "away"])


def test_totals_add_up_and_strength_matters():
    strength = pd.Series(np.linspace(1.0, -1.0, 30), index=TEAMS)  # ATL strongest in the East
    played = _schedule(4).assign(home_win=1)
    tbd = pd.DataFrame({"home": [None], "away": [None]})  # an NBA Cup knockout game, teams not known yet
    remaining = pd.concat([_schedule(40, seed=2), tbd], ignore_index=True)
    proj = simulate(strength, 0.1, played, remaining, n=2000).set_index("team")
    assert proj["p_title"].sum() == pytest.approx(1.0)
    for conf in ("East", "West"):
        c = proj[proj["conference"] == conf]
        assert c["p_conf"].sum() == pytest.approx(1.0)
        assert c["p_conf_finals"].sum() == pytest.approx(2.0)
        assert c["p_playoffs"].sum() == pytest.approx(8.0)  # 6 direct + 2 through the play-in
        assert c["p_top6"].sum() == pytest.approx(6.0)
    # Records so far carry over: every team has played 4 games, home teams won them all.
    assert ((proj["wins"] + proj["losses"]) == 4).all()
    assert proj["wins"].sum() == len(played)
    assert proj.loc["ATL", "proj_wins"] > proj.loc["WAS", "proj_wins"]
    assert proj.loc["ATL", "p_title"] > proj.loc["WAS", "p_title"]
    assert (proj["wins_lo"] <= proj["proj_wins"]).all() and (proj["proj_wins"] <= proj["wins_hi"]).all()


def test_finished_season_has_certain_seeds():
    strength = pd.Series(0.0, index=TEAMS)
    played = pd.DataFrame(
        [(t, o, 1) for i, t in enumerate(TEAMS) for o in TEAMS[i + 1 :]], columns=["home", "away", "home_win"]
    )  # every team beats everyone listed after it: a strict order, no ties
    proj = simulate(strength, 0.0, played, pd.DataFrame(columns=["home", "away"]), n=500).set_index("team")
    assert proj.loc["ATL", "p_top6"] == 1.0 and proj.loc["WAS", "p_playoffs"] == 0.0
    assert (proj["proj_wins"] == proj["wins"]).all()
