"""AI roster management: renewals, academy promotions, signings, lineups.

M4 scope: AI teams sign free agents and prospects and manage their own contracts.
Fee transfers between teams exist in the rules API; AI bidding arrives in M5.
"""

from __future__ import annotations

import contextlib
from typing import Protocol

from tacsim.core.rng import Rng
from tacsim.management import finance as money
from tacsim.management.contracts import (
    RuleViolationError,
    available_to_play,
    check_movement,
    eligible_to_play,
    promote_to_pro,
    renew,
    sign_pro,
    sign_youth,
    terminate,
    termination_payout,
    transfer,
)
from tacsim.management.windows import WindowCalendar
from tacsim.models.rules import Rules
from tacsim.models.world import ContractType, PlayerRecord, TeamRecord, WorldState

ACADEMY_TARGET = 2
SENIOR_TARGET = 6  # five starters plus one substitute
PROMOTE_POTENTIAL = 1200
PROMOTE_AVERAGE = 900
RENEW_MAX_AGE = 29


class Budgets(Protocol):
    """The club budgets the roster AI must respect (``tacsim.management.finance``)."""

    def allows(self, team_id: str, *, wage: int, fee: int = 0, youth: bool = False) -> bool: ...

    def spend(self, team_id: str, fee: int) -> None: ...


def youth_wage(player: PlayerRecord, rules: Rules) -> int:
    stipend = rules.contracts.youth_stipend
    return stipend[min(max(0, player.age - rules.ages.youth_min), len(stipend) - 1)]


def market_wage(player: PlayerRecord) -> int:
    """Monthly wage an AI team offers (same scale as the initial world)."""
    return max(1500, (player.average - 600) * 6) // 50 * 50


def set_lineup(world: WorldState, team: TeamRecord, rules: Rules) -> None:
    """Best five available players start; everyone else is on the bench."""
    senior = sorted(
        team.senior,
        key=lambda pid: (
            not available_to_play(world.players[pid], rules),
            -world.players[pid].average,
            pid,
        ),
    )
    team.roster = senior[: rules.roster.starters]
    team.bench = senior[rules.roster.starters :]


def contract_decisions(
    world: WorldState,
    rng: Rng,
    rules: Rules,
    *,
    skip: frozenset[str] = frozenset(),
    budgets: Budgets | None = None,
) -> None:
    """Week 40: renew valued pros, promote good academy players, let the rest expire.

    With ``budgets``, a renewal that raises the wage bill beyond the budget is dropped.
    """
    for team_id in sorted(world.teams):
        if team_id in skip:
            continue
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
            wants = player.age <= RENEW_MAX_AGE and (
                player_id in starters or rng.randbelow(100) < 40
            )
            wage = market_wage(player)
            if player_id in starters and money.is_rich(world, team, rules.finance):
                wage = wage * (100 + rules.finance.rich_renewal_premium_percent) // 100
            raise_ = wage - contract.wage
            if wants and budgets is not None and raise_ > 0:
                wants = budgets.allows(team_id, wage=raise_)
            if wants:
                renew(
                    world,
                    player_id,
                    wage=wage,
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
    world: WorldState,
    calendar: WindowCalendar,
    rng: Rng,
    rules: Rules,
    *,
    academy: bool,
    skip: frozenset[str] = frozenset(),
    budgets: Budgets | None = None,
) -> int:
    """Sign free agents (same region first) until every team has a full senior roster.

    With ``budgets``, signings beyond the five starters must fit the wage budget.

    Teams pick in a seeded random order so no team always gets first choice.
    Returns the number of signings.
    """
    order = sorted(world.teams)
    rng.shuffle(order)
    signings = 0
    for team_id in order:
        if team_id in skip:
            continue
        team = world.teams[team_id]
        while len(team.senior) < SENIOR_TARGET:
            pool = _free_agents(world, rules)
            local = [player for player in pool if player.region is team.region]
            choices = (local or pool)[:10]
            if budgets is not None:  # affordable players first (a club in debt goes cheap)
                check = budgets
                choices.sort(key=lambda p: not check.allows(team_id, wage=market_wage(p)))
            signed = False
            for player in choices:
                if (
                    budgets is not None
                    and len(team.senior) >= rules.roster.starters
                    and not budgets.allows(team_id, wage=market_wage(player))
                ):
                    continue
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
                    if budgets is not None and not budgets.allows(
                        team_id, wage=youth_wage(player, rules), youth=True
                    ):
                        continue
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


BID_MIN_UPGRADE = 80  # hundredths: only bid for a clear upgrade on the weakest starter
BID_MAX_AGE = 28
BID_VALUE_MONTHS = 24  # valuation = wage x months when there is no release clause
BID_WAGE_RESERVE_MONTHS = 6
RICH_BUYS = 2  # upgrades a rich club may buy per window
BID_CANDIDATES = 3  # targets a club tries, best first
RICH_CANDIDATES = 8


def valuation(player: PlayerRecord) -> int:
    contract = player.contract
    assert contract is not None
    if contract.release_clause is not None:
        return contract.release_clause
    return contract.wage * BID_VALUE_MONTHS


def fee_bids(
    world: WorldState,
    calendar: WindowCalendar,
    rng: Rng,
    rules: Rules,
    *,
    skip: frozenset[str] = frozenset(),
    budgets: Budgets | None = None,
) -> int:
    """Each team may buy one clear upgrade from a rival in its own region per window.

    Rich clubs (see ``finance.is_rich``) look in every region and may buy two. Sellers
    keep their two best starters; the fee is the release clause or valuation. Returns
    the number of completed transfers.
    """
    order = sorted(world.teams)
    rng.shuffle(order)
    done = 0
    for team_id in order:
        if team_id in skip:
            continue
        team = world.teams[team_id]
        if not team.roster:
            continue
        rich = money.is_rich(world, team, rules.finance)
        for _ in range(RICH_BUYS if rich else 1):
            done += _one_bid(
                world, team, calendar, rng, rules, skip=skip, budgets=budgets, rich=rich
            )
    return done


def _one_bid(
    world: WorldState,
    team: TeamRecord,
    calendar: WindowCalendar,
    rng: Rng,
    rules: Rules,
    *,
    skip: frozenset[str],
    budgets: Budgets | None,
    rich: bool,
) -> int:
    """Try to buy one upgrade for ``team``. Returns 1 when a transfer happened."""
    team_id = team.id
    weakest = min(team.roster, key=lambda pid: (world.players[pid].average, pid))
    floor = world.players[weakest].average + BID_MIN_UPGRADE
    candidates: list[PlayerRecord] = []
    for seller in sorted(world.teams.values(), key=lambda t: t.id):
        if seller.id == team_id or seller.id in skip:
            continue
        if seller.region is not team.region and not rich:
            continue
        if len(seller.senior) <= rules.roster.starters:
            continue  # a club never sells below a full lineup
        protected = set(sorted(seller.roster, key=lambda pid: -world.players[pid].average)[:2])
        for pid in seller.senior:
            player = world.players[pid]
            if (
                pid not in protected
                and eligible_to_play(player, rules)
                and player.age <= BID_MAX_AGE
                and player.average >= floor
            ):
                candidates.append(player)
    tries = RICH_CANDIDATES if rich else BID_CANDIDATES
    window_id = calendar.window_id(world.season, world.week)
    if window_id is None:
        return 0
    for player in sorted(candidates, key=lambda p: (-p.average, p.id))[:tries]:
        fee = valuation(player)
        wage = market_wage(player)
        release_id: str | None = None
        release_cost = 0
        freed_wage = 0
        if len(team.senior) >= rules.roster.senior_max:
            if not rich or not team.bench:
                break  # no roster room; non-rich teams keep their squad this window
            release_id = min(team.bench, key=lambda pid: (world.players[pid].average, pid))
            bench_player = world.players[release_id]
            release_cost = termination_payout(
                world,
                release_id,
                payout_percent=rules.contracts.termination_min_percent,
                rules=rules,
            )
            freed_wage = bench_player.contract.wage if bench_player.contract else 0
        if team.funds < release_cost + fee + wage * BID_WAGE_RESERVE_MONTHS:
            continue
        if budgets is not None and not budgets.allows(team_id, wage=wage - freed_wage, fee=fee):
            continue
        try:
            check_movement(world, player, team_id, window_id, rules)
        except RuleViolationError:
            continue
        if release_id is not None:
            terminate(
                world,
                release_id,
                payout_percent=rules.contracts.termination_min_percent,
                rules=rules,
            )
        try:
            transfer(
                world,
                player.id,
                team_id,
                fee=fee,
                wage=wage,
                seasons=1 + rng.randbelow(3),
                calendar=calendar,
                rules=rules,
            )
        except RuleViolationError:
            continue
        if budgets is not None:
            budgets.spend(team_id, fee)
        set_lineup(world, team, rules)
        seller_id = player.history[-2].team_id if len(player.history) > 1 else None
        if seller_id in world.teams:
            set_lineup(world, world.teams[seller_id], rules)
        return 1
    return 0
