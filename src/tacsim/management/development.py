"""Weekly growth and decline, form, morale, fatigue, and dynamic potential
(docs/management.md section 5). All rating changes are integer hundredths."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from tacsim.core.rng import Rng
from tacsim.models.catalog import Region
from tacsim.models.rules import Rules, TrainingRules, band_value
from tacsim.models.staff import group_of
from tacsim.models.world import (
    CORE_ATTRIBUTES,
    ContractType,
    PlayerRecord,
    TeamRecord,
    TrainingPlan,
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


def default_plan(rules: TrainingRules) -> TrainingPlan:
    return TrainingPlan(
        attributes=(),
        practice=rules.default_practice,
        rest=rules.default_rest,
        stream=rules.default_stream,
    )


def plan_for(team: TeamRecord, player_id: str, rules: TrainingRules) -> TrainingPlan:
    return team.training.get(player_id) or default_plan(rules)


def _plan_of(world: WorldState, player: PlayerRecord, rules: TrainingRules) -> TrainingPlan:
    contract = player.contract
    if contract is None:
        return default_plan(rules)
    return plan_for(world.teams[contract.team_id], player.id, rules)


def check_plan(plan: TrainingPlan, rules: TrainingRules) -> None:
    """Raise ``ValueError`` when a plan breaks the training rules."""
    shares = (plan.practice, plan.rest, plan.stream)
    if any(not 0 <= share <= 100 for share in shares) or sum(shares) != 100:
        raise ValueError("practice, rest and stream must add up to 100")
    if len(plan.attributes) > rules.max_focus_attributes:
        raise ValueError(f"choose at most {rules.max_focus_attributes} attributes")
    if len(set(plan.attributes)) != len(plan.attributes):
        raise ValueError("an attribute is chosen twice")
    for attribute in plan.attributes:
        if attribute not in CORE_ATTRIBUTES:
            raise ValueError(f"unknown attribute {attribute}")


def stream_income(player_stream: int, fans: int, rules: TrainingRules) -> int:
    """One player's weekly streaming income at ``player_stream`` percent of their time."""
    audience = rules.stream_income_base + fans * rules.stream_income_per_thousand_fans // 1000
    return audience * player_stream // 100


@dataclass(frozen=True, slots=True)
class PlanEffects:
    """What a plan does each week, for the Training page."""

    focused_growth: int  # percent of normal growth for chosen attributes
    other_growth: int  # percent for the rest
    recovery: int  # fatigue recovered
    strain: int  # fatigue added by extra practice
    morale_bonus: int
    stream_income: int  # funds
    stream_fans: int


def plan_effects(plan: TrainingPlan, fans: int, rules: Rules) -> PlanEffects:
    training = rules.training
    practice = 100 * plan.practice // training.default_practice
    focused = other = practice
    if plan.attributes:
        focused = practice * (100 + training.focus_bonus_percent) // 100
        other = practice * training.unfocused_growth_percent // 100
    return PlanEffects(
        focused_growth=focused,
        other_growth=other,
        recovery=rules.condition.fatigue_weekly_recovery * plan.rest // training.default_rest,
        strain=max(0, plan.practice - training.default_practice)
        * training.practice_fatigue_per_10
        // 10,
        morale_bonus=1 if plan.rest >= training.rest_morale_threshold else 0,
        stream_income=stream_income(plan.stream, fans, training),
        stream_fans=plan.stream * training.stream_fans_per_point,
    )


def prune_plans(world: WorldState) -> None:
    """Forget plans of players who left the team."""
    for team in world.teams.values():
        members = {*team.senior, *team.academy}
        for player_id in sorted(team.training):
            if player_id not in members:
                del team.training[player_id]


def _attribute_change(
    rng: Rng,
    base_tenths: int,
    attribute: str,
    plan: TrainingPlan,
    rules: Rules,
    *,
    coaching: Mapping[str, int],
) -> int:
    development, training = rules.development, rules.training
    tenths = base_tenths
    if base_tenths > 0:
        if plan.attributes:
            if attribute in plan.attributes:
                tenths = tenths * (100 + training.focus_bonus_percent) // 100
            else:
                tenths = tenths * training.unfocused_growth_percent // 100
        tenths = tenths * plan.practice // training.default_practice
        bonus = coaching.get(group_of(attribute), 0)
        if bonus:
            tenths = tenths * (100 + bonus) // 100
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


def weekly_development(
    world: WorldState,
    rng: Rng,
    rules: Rules,
    coaching: Mapping[str, Mapping[str, int]] | None = None,
) -> None:
    """Apply one week of training growth or age decline to every active player.

    ``coaching`` maps a team id to its coaches' extra growth per attribute group.
    """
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
        plan = _plan_of(world, player, rules.training)
        team_id = player.contract.team_id if player.contract else ""
        bonuses = (coaching or {}).get(team_id, {})
        for attribute in CORE_ATTRIBUTES:
            change = _attribute_change(rng, base, attribute, plan, rules, coaching=bonuses)
            if change:
                player.ratings[attribute] = _clamp(
                    player.ratings[attribute] + change, 0, RATING_MAX
                )


def weekly_condition(world: WorldState, rules: Rules) -> None:
    """Form drifts toward 0, morale toward its rest point, fatigue recovers.

    Rest speeds recovery (and lifts morale at a high share); practice above the
    default share adds fatigue.
    """
    condition, training = rules.condition, rules.training
    for player in world.active_players():
        plan = _plan_of(world, player, training)
        player.form *= (100 - condition.form_weekly_decay_percent) / 100
        if player.morale > condition.morale_rest_point:
            player.morale -= 1
        elif player.morale < condition.morale_rest_point:
            player.morale += 1
        if plan.rest >= training.rest_morale_threshold:
            player.morale = min(condition.morale_max, player.morale + 1)
        recovery = condition.fatigue_weekly_recovery * plan.rest // training.default_rest
        strain = (
            max(0, plan.practice - training.default_practice)
            * training.practice_fatigue_per_10
            // 10
        )
        player.fatigue = max(0, min(100, player.fatigue - recovery + strain))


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
