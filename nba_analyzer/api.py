"""A public JSON feed of the live predictions, served with the live page (docs/api/).

today.json: today's games with the model's, Elo's and the market's chances and the explanation.
teams.json: every team's power ranking, Elo, likely absences and season projection.
Anyone can read these from the GitHub Pages site, e.g. for a bot or a spreadsheet.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd

from nba_analyzer.live import model_spread, spread_text


def _num(x, digits: int = 4):
    return None if x is None or pd.isna(x) else round(float(x), digits)


def today_feed(
    log: pd.DataFrame,
    today_games: pd.DataFrame,
    tipoffs: dict,
    market: pd.DataFrame | None,
    reasons: pd.DataFrame | None,
    now: datetime,
) -> dict:
    log = log.assign(game_id=log["game_id"].astype(str)).set_index("game_id")
    pick_price, pick_spread = {}, {}
    if market is not None and len(market):
        m = market[market["kind"] == "at_pick"].assign(game_id=lambda d: d["game_id"].astype(str))
        pick_price = dict(zip(m["game_id"], m["p_market"], strict=True))
        if "home_spread" in m:
            pick_spread = dict(zip(m["game_id"], m["home_spread"], strict=True))
    why = {}
    if reasons is not None and len(reasons):
        why = reasons.assign(game_id=reasons["game_id"].astype(str)).set_index("game_id").to_dict("index")
    games = []
    known = today_games.dropna(subset=["home", "away"])  # NBA Cup knockouts: teams not known yet
    for g in known.assign(game_id=known["game_id"].astype(str)).itertuples(index=False):
        tip = tipoffs.get(g.game_id)
        when = None if tip is None or pd.isna(tip) else pd.Timestamp(tip).isoformat()
        entry = {"game_id": g.game_id, "home": g.home, "away": g.away, "tipoff_et": when}
        if g.game_id in log.index:
            row = log.loc[g.game_id]
            p = float(row["p_home"])
            reason = why.get(g.game_id)
            entry |= {
                "status": "predicted",
                "predicted_at": row.get("predicted_at"),
                "pick": g.home if p >= 0.5 else g.away,
                "spread": {
                    "model": spread_text(g.home, g.away, model_spread(p)),
                    "market_at_pick": None
                    if pd.isna(pick_spread.get(g.game_id, float("nan")))
                    else spread_text(g.home, g.away, pick_spread[g.game_id]),
                },
                "p_home": {
                    "model": _num(p),
                    "elo": _num(row["p_elo"]),
                    "market_at_pick": _num(pick_price.get(g.game_id)),
                },
                "why": None
                if reason is None
                else {
                    "results_and_home_court": _num(reason["p_results"]),
                    "full_rosters": _num(reason["p_rosters"]),
                    "with_injury_report": _num(reason["p_home"]),
                    "home_missing": reason["home_out"] if isinstance(reason["home_out"], str) else "",
                    "away_missing": reason["away_out"] if isinstance(reason["away_out"], str) else "",
                },
            }
        else:
            entry["status"] = "predicted in the 3 hours before tip-off"
        games.append(entry)
    return {"updated_et": now.strftime("%Y-%m-%dT%H:%M"), "games": games}


def teams_feed(rankings: pd.DataFrame | None, projections: pd.DataFrame | None, now: datetime) -> dict:
    proj = {} if projections is None else projections.set_index("team").to_dict("index")
    teams = []
    if rankings is not None:
        for rank, r in enumerate(rankings.itertuples(index=False), start=1):
            p = proj.get(r.team, {})
            teams.append(
                {
                    "team": r.team,
                    "power_rank": rank,
                    "chance_vs_average_team": _num(r.chance),
                    "elo": _num(r.elo, 1),
                    "likely_out": [{"player": name, "lineup_value": round(v, 2)} for name, v in r.out],
                    "projection": {
                        "record_now": f"{p['wins']}-{p['losses']}",
                        "wins": _num(p["proj_wins"], 1),
                        "wins_80pct_range": [_num(p["wins_lo"], 0), _num(p["wins_hi"], 0)],
                        "playoffs": _num(p["p_playoffs"]),
                        "conference_title": _num(p["p_conf"]),
                        "title": _num(p["p_title"]),
                    }
                    if p
                    else None,
                }
            )
    return {"updated_et": now.strftime("%Y-%m-%dT%H:%M"), "teams": teams}
