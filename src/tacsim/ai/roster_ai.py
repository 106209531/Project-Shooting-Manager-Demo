"""AI roster management: renewals, academy promotions, signings, lineups.

M4 scope: AI teams sign free agents and prospects and manage their own contracts.
Fee transfers between teams exist in the rules API; AI bidding arrives in M5.
"""

from __future__ import annotations

import contextlib

from tacsim.core.rng import Rng
from tacsim.management.contracts import (
    RuleViolationError,
    eligible_to_play,
    promote_to_pro,
    renew,
    sign_pro,
    sign_youth,
)
from tacsim.management.windows import WindowCalendar
from tacsim.models.rules import Rules
from tacsim.models.world import ContractType, PlayerRecord, TeamRecord, WorldState

ACADEMY_TARGET = 2
SENIOR_TARGET = 6  # five starters plus one substitute
PROMOTE_POTENTIAL = 1200
PROMOTE_AVERAGE = 900
RENEW_MAX_AGE = 29


def market_wage(player: PlayerRecord) -> int:
    """Monthly wage an AI team offers (same scale as the initial world)."""
    return max(1500, (player.average - 600) * 6) // 50 * 50


def set_lineup(world: WorldState, team: TeamRecord, rules: Rules) -> None:
    """Best five eligible players start; everyone else is on the bench."""
    senior = sorted(
        team.senior,
        key=lambda pid: (
            not eligible_to_play(world.players[pid], rules),
            -world.players[pid].average,
            pid,
        ),
    )
    team.roster = senior[: rules.roster.starters]
    team.bench = senior[rules.roster.starters :]


def contract_decisions(world: WorldState, rng: Rng, rules: Rules) -> None:
    """Week 40: renew valued pros, promote good academy players, let the rest expire."""
    for team_id in sorted(world.teams):
        team = world.teams[team_id]
        starters = set(team.roster)
        for player_id in sorted([*team.senior, *team.academy]):
            player = world.players[player_id]
            contract = player.contract
            if contract is None or contract.end_season != world.season:
                continue
            if contract.type is ContractType.YOUTH:
                good = player.potential >= PROMOTE_POTENTIAL or player.average >= PROMOTE_AVERAGE
                if player.age >= rules.ages.pro_min and good:
                    with contextlib.suppress(RuleViolationError):
                        promote_to_pro(
                            world,
                            player_id,
                            wage=market_wage(player),
                            seasons=2 + rng.randbelow(2),
                            rules=rules,
                        )
                continue
            if player.age <= RENEW_MAX_AGE and (player_id in starters or rng.randbelow(100) < 40):
                renew(
                    world,
                    player_id,
                    wage=market_wage(player),
                    seasons=1 + rng.randbelow(2),
                    rules=rules,
                )


def _free_agents(world: WorldState, rules: Rules) -> list[PlayerRecord]:
    return sorted(
        (
            player
            for player in world.active_players()
            if player.contract is None and player.age >= rules.ages.pro_min
        ),
        key=lambda player: (-player.average, player.id),
    )


def _prospects(world: WorldState, rules: Rules) -> list[PlayerRecord]:
    return sorted(
        (
            player
            for player in world.active_players()
            if player.contract is None
            and rules.ages.youth_min <= player.age <= rules.ages.youth_max
        ),
        key=lambda player: (-player.potential, player.id),
    )


def fill_rosters(
    world: WorldState, calendar: WindowCalendar, rng: Rng, rules: Rules, *, academy: bool
) -> int:
    """Sign free agents (same region first) until every team has a full senior roster.

    Teams pick in a seeded random order so no team always gets first choice.
    Returns the number of signings.
    """
    order = sorted(world.teams)
    rng.shuffle(order)
    signings = 0
    for team_id in order:
        team = world.teams[team_id]
        while len(team.senior) < SENIOR_TARGET:
            pool = _free_agents(world, rules)
            local = [player for player in pool if player.region is team.region]
            choices = local or pool
            signed = False
            for player in choices[:10]:
                try:
                    sign_pro(
                        world,
                        player.id,
                        team_id,
                        wage=market_wage(player),
                        seasons=1 + rng.randbelow(3),
                        calendar=calendar,
                        rules=rules,
                    )
                except RuleViolationError:
                    continue
                signings += 1
                signed = True
                break
            if not signed:
                break
        if academy:
            while len(team.academy) < ACADEMY_TARGET:
                local = [p for p in _prospects(world, rules) if p.region is team.region]
                signed = False
                for player in local[:5]:
                    try:
                        sign_youth(
                            world, player.id, team_id, seasons=1, calendar=calendar, rules=rules
                        )
                    except RuleViolationError:
                        continue
                    signings += 1
                    signed = True
                    break
                if not signed:
                    break
        set_lineup(world, team, rules)
    return signings


def emergency_fill(world: WorldState, calendar: WindowCalendar, rules: Rules) -> int:
    """Outside windows: a team without 5 eligible players signs the best free agent."""
    signings = 0
    for team_id in sorted(world.teams):
        team = world.teams[team_id]
        while (
            sum(eligible_to_play(world.players[p], rules) for p in team.senior)
            < rules.roster.starters
        ):
            signed = False
            for player in _free_agents(world, rules)[:10]:
                try:
                    sign_pro(
                        world,
                        player.id,
                        team_id,
                        wage=market_wage(player),
                        seasons=1,
                        calendar=calendar,
                        rules=rules,
                        emergency=True,
                    )
                except RuleViolationError:
                    continue
                signings += 1
                signed = True
                break
            if not signed:
                break
        set_lineup(world, team, rules)
    return signings
