"""Weekly growth and decline, form, morale, fatigue, and dynamic potential
(docs/management.md section 5). All rating changes are integer hundredths."""

from __future__ import annotations

from collections.abc import Mapping

from tacsim.core.rng import Rng
from tacsim.models.catalog import Region
from tacsim.models.rules import Rules, band_value
from tacsim.models.world import (
    CORE_ATTRIBUTES,
    FOCUS_ATTRIBUTES,
    ContractType,
    PlayerRecord,
    TrainingFocus,
    WorldState,
)

RATING_MAX = 2000


def _clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def regional_means(world: WorldState) -> dict[Region, int]:
    """Average core rating of senior starters per region (hundredths)."""
    totals: dict[Region, list[int]] = {}
    for team in world.teams.values():
        for player_id in team.roster:
            totals.setdefault(team.region, []).append(world.players[player_id].average)
    return {region: sum(values) // len(values) for region, values in sorted(totals.items())}


# ------------------------------------------------------------------ weekly growth


def _focus_of(world: WorldState, player: PlayerRecord) -> TrainingFocus:
    contract = player.contract
    if contract is None:
        return TrainingFocus.BALANCED
    return world.teams[contract.team_id].training_focus


def _attribute_change(
    rng: Rng, base_tenths: int, attribute: str, focus: TrainingFocus, rules: Rules
) -> int:
    development = rules.development
    tenths = base_tenths
    if base_tenths > 0:
        if attribute in FOCUS_ATTRIBUTES[focus]:
            tenths = tenths * (100 + development.focus_bonus_percent) // 100
        if focus is TrainingFocus.REST:
            tenths = tenths * development.rest_growth_percent // 100
    elif base_tenths < 0:
        if attribute in development.decline_heavy:
            tenths = tenths * 3 // 2
        elif attribute in development.decline_light:
            tenths = tenths // 2
    sign = 1 if tenths >= 0 else -1
    whole, fraction = divmod(abs(tenths), 10)
    if fraction and rng.randbelow(10) < fraction:
        whole += 1
    return sign * whole


def weekly_development(world: WorldState, rng: Rng, rules: Rules) -> None:
    """Apply one week of training growth or age decline to every active player."""
    development = rules.development
    for player in world.active_players():
        base = band_value(development.weekly_growth_tenths, player.age)
        if player.contract is None:
            base = base // 2 if base > 0 else base  # no team: half the training
        if base > 0:
            headroom = player.potential - player.average
            if headroom <= 0:
                base = 0
            elif headroom < development.headroom_full:
                base = base * headroom // development.headroom_full
        focus = _focus_of(world, player)
        for attribute in CORE_ATTRIBUTES:
            change = _attribute_change(rng, base, attribute, focus, rules)
            if change:
                player.ratings[attribute] = _clamp(
                    player.ratings[attribute] + change, 0, RATING_MAX
                )


def weekly_condition(world: WorldState, rules: Rules) -> None:
    """Form drifts toward 0, morale toward its rest point, fatigue recovers."""
    condition = rules.condition
    for player in world.active_players():
        player.form *= (100 - condition.form_weekly_decay_percent) / 100
        if player.morale > condition.morale_rest_point:
            player.morale -= 1
        elif player.morale < condition.morale_rest_point:
            player.morale += 1
        recovery = condition.fatigue_weekly_recovery
        if _focus_of(world, player) is TrainingFocus.REST:
            recovery = condition.fatigue_rest_recovery
        player.fatigue = max(0, player.fatigue - recovery)


# ------------------------------------------------------------------ after a map


def expected_rating(
    player: PlayerRecord, regional_mean: int, rules: Rules, *, baseline: float = 1.0
) -> float:
    """E = baseline + slope * (ability - regional mean) / 100 (management.md section 5.2).

    ``baseline`` is the average match rating actually observed in the region, so the
    gaps of all players in a region add up to about zero.
    """
    return baseline + rules.potential.expectation_slope * (player.average - regional_mean) / 100


def record_map(
    player: PlayerRecord,
    *,
    rating: float,
    won: bool,
    agent_id: str,
    regional_mean: int,
    rules: Rules,
    baseline: float = 1.0,
) -> None:
    """Update form, morale, fatigue, mastery, and the potential period after one map."""
    condition = rules.condition
    mentality_factor = 1.0 + (1000 - player.ratings["mentality"]) / 1000
    gap = rating - expected_rating(player, regional_mean, rules, baseline=baseline)
    player.form = max(-1.0, min(1.0, player.form + condition.form_rate * mentality_factor * gap))
    player.morale = _clamp(
        player.morale + (condition.morale_win if won else condition.morale_loss),
        condition.morale_min,
        condition.morale_max,
    )
    player.fatigue = min(100, player.fatigue + condition.fatigue_per_map)
    player.mastery[agent_id] = min(
        RATING_MAX, player.mastery.get(agent_id, 500) + rules.development.mastery_per_map
    )
    player.period_maps += 1
    player.period_rating_total += rating
    player.season_maps += 1


# ------------------------------------------------------------------ dynamic potential


def potential_change(
    player: PlayerRecord, regional_mean: int, rules: Rules, *, baseline: float = 1.0
) -> int:
    """Change for one period, before the season and lifetime limits."""
    potential = rules.potential
    if player.period_maps >= potential.min_maps and player.contract is not None:
        mean_rating = player.period_rating_total / player.period_maps
        gap = mean_rating - expected_rating(player, regional_mean, rules, baseline=baseline)
        gain = band_value(potential.gain_by_age, player.age)
        raw = round(gain * gap * 100)
        return _clamp(raw, -potential.per_period_cap, potential.per_period_cap)
    drift = (player.hidden["professionalism"] - 1000) // 100
    return _clamp(drift, -potential.training_drift_cap, potential.training_drift_cap)


def apply_potential(player: PlayerRecord, change: int, rules: Rules) -> int:
    """Apply a change within the season (±1.50) and lifetime (±3.00) limits. Returns it."""
    potential = rules.potential
    if player.age >= potential.freeze_age:
        player.potential = max(player.average, min(player.potential, player.average))
        return 0
    season_room_up = potential.per_season_cap - player.potential_change_season
    season_room_down = potential.per_season_cap + player.potential_change_season
    change = _clamp(change, -season_room_down, season_room_up)
    low = player.start_potential - potential.lifetime_cap
    high = player.start_potential + potential.lifetime_cap
    target = _clamp(player.potential + change, max(low, player.average), min(high, RATING_MAX))
    target = max(target, player.average)
    applied = target - player.potential
    player.potential = target
    player.potential_change_season += applied
    return applied


def close_period(
    players: list[PlayerRecord], means: Mapping[Region, int], rules: Rules
) -> dict[str, int]:
    """End of an event: update potential for the given players and reset their period.

    The expected rating is anchored to each region's observed average match rating in
    this period, which keeps potential roughly zero-sum inside a region.
    """
    maps: dict[Region, int] = {}
    totals: dict[Region, float] = {}
    for player in players:
        maps[player.region] = maps.get(player.region, 0) + player.period_maps
        totals[player.region] = totals.get(player.region, 0.0) + player.period_rating_total
    baselines = {region: totals[region] / maps[region] for region in maps if maps[region] > 0}
    changes: dict[str, int] = {}
    for player in players:
        if player.retired:
            continue
        change = potential_change(
            player,
            means.get(player.region, 1000),
            rules,
            baseline=baselines.get(player.region, 1.0),
        )
        applied = apply_potential(player, change, rules)
        if applied:
            changes[player.id] = applied
        player.period_maps = 0
        player.period_rating_total = 0.0
    return changes


def is_youth(player: PlayerRecord) -> bool:
    return player.contract is not None and player.contract.type is ContractType.YOUTH
