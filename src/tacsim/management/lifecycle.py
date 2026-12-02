"""Retirement and the youth-intake plan (docs/management.md section 4)."""

from __future__ import annotations

from collections import Counter

from tacsim.core.rng import Rng
from tacsim.models.catalog import Region
from tacsim.models.rules import Rules, band_value
from tacsim.models.world import PlayerRecord, WorldState


def retirement_chance(player: PlayerRecord, season: int, rules: Rules) -> int:
    """Percent chance to retire at this season close. 0 while under contract next season."""
    contract = player.contract
    if contract is not None and contract.end_season > season:
        return 0
    retirement = rules.retirement
    chance = band_value(retirement.age_bands, player.age)
    if player.age < rules.ages.pro_min:
        if contract is None:
            chance += retirement.prospect_bonus
    elif contract is None:
        chance += retirement.free_agent_bonus
    if player.average < retirement.low_rating_threshold:
        chance += retirement.low_rating_bonus
    if player.hidden["ambition"] >= retirement.high_ambition_threshold:
        chance += retirement.high_ambition_bonus
    return max(0, min(100, chance))


def run_retirements(world: WorldState, rng: Rng, rules: Rules) -> list[PlayerRecord]:
    """Season close, after contract expiry. Players are checked in sorted ID order."""
    retired: list[PlayerRecord] = []
    for player in world.active_players():
        chance = retirement_chance(player, world.season, rules)
        if chance and rng.randbelow(100) < chance:
            player.retired = True
            player.contract = None
            for team in world.teams.values():
                for group in (team.roster, team.bench, team.academy):
                    if player.id in group:
                        group.remove(player.id)
            retired.append(player)
    return retired


def intake_delta(world: WorldState, rng: Rng, rules: Rules) -> int:
    """d in [delta_min, delta_max], with the drift guard on the total pool size."""
    intake = rules.youth_intake
    pool = len(world.active_players())
    low = world.starting_pool * intake.guard_low_percent // 100
    high = world.starting_pool * intake.guard_high_percent // 100
    lowest, highest = intake.delta_min, intake.delta_max
    if pool < low:
        lowest = 0
    elif pool > high:
        highest = 0
    return rng.randint(lowest, highest)


def intake_plan(
    world: WorldState, retired: list[PlayerRecord], rng: Rng, rules: Rules
) -> dict[Region, int]:
    """How many prospects each region gets: retirements ± d, split by region."""
    total = max(0, len(retired) + intake_delta(world, rng, rules))
    by_region = Counter(player.region for player in retired)
    regions = list(Region)
    plan = dict.fromkeys(regions, 0)
    if by_region:
        weight_total = sum(by_region.values())
        quotas = {region: total * by_region[region] / weight_total for region in regions}
        plan = {region: int(quotas[region]) for region in regions}
        leftover = total - sum(plan.values())
        order = sorted(regions, key=lambda region: (-(quotas[region] - plan[region]), region.value))
        for region in order[:leftover]:
            plan[region] += 1
    else:
        order = list(regions)
        rng.shuffle(order)
        for index in range(total):
            plan[order[index % len(order)]] += 1

    active = Counter(player.region for player in world.active_players())
    for region in regions:
        shortfall = rules.youth_intake.region_min_players - (active[region] + plan[region])
        if shortfall > 0:
            plan[region] += shortfall
    return plan


def age_up(world: WorldState) -> None:
    """New calendar year: every active player is one year older."""
    for player in world.active_players():
        player.age += 1
        player.potential_change_season = 0
        player.season_maps = 0
