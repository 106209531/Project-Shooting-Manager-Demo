"""Simulate a map between two teams and print the match log.

Usage:
  uv run python tools/sim_match.py --home t_0001 --away t_0013 --map m_glassmere
  uv run python tools/sim_match.py --home NFC --away SSA --seed 7 --breakdown
  uv run python tools/sim_match.py --count 500        # quick aggregate over random pairings

Teams can be given by ID or tag. The same seed always produces the same match.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tacsim.ai.match_ai import AiController, choose_lineup
from tacsim.core.seeds import derive, rng_for
from tacsim.models.catalog import Side
from tacsim.models.runtime import GameContent, TeamProfile
from tacsim.schema.convert import build_content, build_teams
from tacsim.schema.loader import validate_data_dir
from tacsim.sim.events import RoundEndReason
from tacsim.sim.match import MatchResult, MatchSetup, simulate_match
from tacsim.ui.commentary import render_events, render_scoreboard

REPO_ROOT = Path(__file__).resolve().parent.parent


def find_team(teams: dict[str, TeamProfile], key: str) -> TeamProfile:
    if key in teams:
        return teams[key]
    for team in teams.values():
        if team.tag.lower() == key.lower():
            return team
    raise SystemExit(f"unknown team '{key}'")


def play(
    content: GameContent,
    home: TeamProfile,
    away: TeamProfile,
    *,
    map_id: str,
    seed: int,
    match_id: str,
) -> MatchResult:
    game_map = content.maps[map_id]
    rng = rng_for(seed, "match", match_id)
    setup = MatchSetup(
        content=content,
        map_id=map_id,
        home=choose_lineup(home, content.agents, game_map),
        away=choose_lineup(away, content.agents, game_map),
        home_controller=AiController(home, content.config),
        away_controller=AiController(away, content.config),
        home_starts_on=Side.ATTACK if rng.randbelow(2) == 0 else Side.DEFENSE,
    )
    return simulate_match(setup, rng)


def aggregate(content: GameContent, teams: dict[str, TeamProfile], count: int, seed: int) -> None:
    team_list = [teams[key] for key in sorted(teams)]
    map_ids = sorted(content.maps)
    picker = rng_for(seed, "aggregate")
    attack_wins = total_rounds = overtime = activated = activated_wins = 0
    reasons = dict.fromkeys(RoundEndReason, 0)
    lengths: list[int] = []
    for index in range(count):
        home = team_list[picker.randbelow(len(team_list))]
        away = home
        while away is home:
            away = team_list[picker.randbelow(len(team_list))]
        map_id = map_ids[picker.randbelow(len(map_ids))]
        result = play(content, home, away, map_id=map_id, seed=seed, match_id=f"agg_{index}")
        lengths.append(result.total_rounds)
        overtime += result.overtime_rounds > 0
        for summary in result.rounds:
            total_rounds += 1
            attack_wins += summary.winner_side is Side.ATTACK
            reasons[summary.reason] += 1
            if summary.activated:
                activated += 1
                activated_wins += summary.winner_side is Side.ATTACK
    print(f"matches: {count}, rounds: {total_rounds}")
    print(f"attacker round share: {attack_wins / total_rounds:.3f}")
    average = sum(lengths) / count
    print(f"average rounds per map: {average:.2f} (min {min(lengths)}, max {max(lengths)})")
    print(f"overtime share: {overtime / count:.3f}")
    print(
        f"activation rate: {activated / total_rounds:.3f}, attacker win after activation: "
        f"{activated_wins / max(1, activated):.3f}"
    )
    for reason, value in reasons.items():
        print(f"  {reason}: {value / total_rounds:.3f}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Simulate a match.")
    parser.add_argument("--home", default="t_0001")
    parser.add_argument("--away", default="t_0013")
    parser.add_argument("--map", default="m_glassmere")
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--breakdown", action="store_true", help="show logit terms per duel")
    parser.add_argument("--quiet", action="store_true", help="only print the scoreboard")
    parser.add_argument("--count", type=int, default=0, help="aggregate N random matches")
    args = parser.parse_args(argv)

    report = validate_data_dir(REPO_ROOT / "data")
    if not report.ok:
        for error in report.errors:
            print(f"error: {error}")
        return 1
    content = build_content(report.data)
    teams = build_teams(report.data)

    if args.count:
        aggregate(content, teams, args.count, args.seed)
        return 0

    home, away = find_team(teams, args.home), find_team(teams, args.away)
    if args.map not in content.maps:
        raise SystemExit(f"unknown map '{args.map}'")
    match_id = f"{home.id}_{away.id}_{derive(args.seed, args.map)}"
    result = play(content, home, away, map_id=args.map, seed=args.seed, match_id=match_id)

    names: dict[str, str] = {}
    for team in (home, away):
        names[team.id] = team.name
        for player in team.players:
            names[player.id] = player.handle
    names.update({agent.id: agent.name for agent in content.agents.values()})
    names.update({weapon.id: weapon.name for weapon in content.armory.weapons})

    print(f"=== {home.name} vs {away.name} | Map: {content.maps[args.map].name} ===")
    if not args.quiet:
        for line in render_events(result.events, names, show_breakdown=args.breakdown):
            print(line)
    else:
        print(f"Final: {result.home_score}-{result.away_score}")
    print()
    for line in render_scoreboard(result, names):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
