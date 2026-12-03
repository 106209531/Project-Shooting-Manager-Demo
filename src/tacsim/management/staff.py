"""Staff rules: hiring, roles, coaching bonuses, scouting missions, negotiation, wages, and
the coaches' monthly development report (docs/management.md section 8).

Randomness comes from the caller's ``Rng``.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass

from tacsim.core.rng import Rng
from tacsim.management import finance as money
from tacsim.models.finance import Category, FinanceState
from tacsim.models.rules import StaffRules
from tacsim.models.staff import (
    ATTRIBUTE_GROUPS,
    GROUP_SKILL,
    DevelopmentLine,
    Knowledge,
    ScoutMission,
    StaffMember,
    StaffRole,
    StaffState,
    staff_wage,
)
from tacsim.models.world import CORE_ATTRIBUTES, WorldState

# ------------------------------------------------------------------ hiring and roles


def staff_bill(state: StaffState, team_id: str) -> int:
    return sum(member.wage for member in state.team_staff(team_id))


def _check_slot(state: StaffState, team_id: str, role: StaffRole, rules: StaffRules) -> None:
    if len(state.in_role(team_id, role)) >= rules.slots[role.value]:
        label = role.value.replace("_", " ")
        raise ValueError(f"no free {label} slot ({rules.slots[role.value]} at most)")


def hire(
    state: StaffState,
    world: WorldState,
    member_id: str,
    team_id: str,
    *,
    role: StaffRole,
    rules: StaffRules,
) -> StaffMember:
    """Sign a free staff member into ``role`` at the wage that role is worth to them."""
    member = state.members[member_id]
    if member.team_id is not None:
        raise ValueError(f"{member.name} already works for a club")
    _check_slot(state, team_id, role, rules)
    wage = max(staff_wage(member, role, rules), member.wage)
    if world.teams[team_id].funds < wage * rules.hire_reserve_months:
        raise ValueError(f"funds must cover {rules.hire_reserve_months} months of the wage")
    member.team_id, member.role, member.wage = team_id, role, wage
    return member


def release(
    state: StaffState,
    finance: FinanceState,
    world: WorldState,
    member_id: str,
    rules: StaffRules,
) -> int:
    """Let a staff member go, paying ``severance_months`` of wages. Returns the payment."""
    member = state.members[member_id]
    if member.team_id is None:
        raise ValueError(f"{member.name} has no club")
    team_id = member.team_id
    payment = member.wage * rules.severance_months
    money.book(world.teams[team_id], finance.teams[team_id], Category.STAFF, -payment)
    state.missions = [m for m in state.missions if m.staff_id != member_id]
    member.team_id, member.role = None, None
    return payment


def set_role(state: StaffState, member_id: str, role: StaffRole, rules: StaffRules) -> None:
    member = state.members[member_id]
    if member.team_id is None:
        raise ValueError(f"{member.name} has no club")
    if member.role is role:
        return
    _check_slot(state, member.team_id, role, rules)
    if member.role is StaffRole.SCOUT:
        state.missions = [m for m in state.missions if m.staff_id != member_id]
    member.role = role


def pay_staff(state: StaffState, finance: FinanceState, world: WorldState) -> None:
    """Monthly staff wages for every club."""
    for team_id in sorted(world.teams):
        bill = staff_bill(state, team_id)
        if bill:
            money.book(world.teams[team_id], finance.teams[team_id], Category.STAFF, -bill)


def ai_fill_staff(
    state: StaffState,
    world: WorldState,
    rules: StaffRules,
    *,
    skip: Collection[str] = (),
) -> int:
    """AI clubs fill empty roles (up to their starting numbers) with the best free staff
    they can afford. Returns the number hired."""
    hired = 0
    for team_id in sorted(world.teams):
        if team_id in skip:
            continue
        for role in StaffRole:
            while len(state.in_role(team_id, role)) < rules.start_roles[role.value]:
                candidates = sorted(state.free_agents(), key=lambda m, r=role: (-m.rating(r), m.id))
                chosen = next(
                    (
                        m
                        for m in candidates
                        if world.teams[team_id].funds
                        >= staff_wage(m, role, rules) * rules.hire_reserve_months
                    ),
                    None,
                )
                if chosen is None:
                    break
                hire(state, world, chosen.id, team_id, role=role, rules=rules)
                hired += 1
    return hired


def ai_upgrade_staff(
    state: StaffState,
    finance: FinanceState,
    world: WorldState,
    rules: StaffRules,
    *,
    rich: Collection[str],
) -> int:
    """Rich AI clubs replace their weakest member of a role when a free one is clearly
    better (``ai_upgrade_gap`` rating points) and affordable. Returns the replacements."""
    replaced = 0
    for team_id in sorted(rich):
        for role in StaffRole:
            members = state.in_role(team_id, role)
            if not members:
                continue
            weakest = min(members, key=lambda m, r=role: (m.rating(r), m.id))
            best = max(state.free_agents(), key=lambda m, r=role: (m.rating(r), m.id), default=None)
            if best is None or best.rating(role) < weakest.rating(role) + rules.ai_upgrade_gap:
                continue
            cost = staff_wage(best, role, rules) * rules.hire_reserve_months
            if world.teams[team_id].funds < cost + weakest.wage * rules.severance_months:
                continue
            release(state, finance, world, weakest.id, rules)
            hire(state, world, best.id, team_id, role=role, rules=rules)
            replaced += 1
    return replaced


def age_staff(state: StaffState, rules: StaffRules) -> list[StaffMember]:
    """Season start: everyone ages a year; those at ``retire_age`` retire."""
    retired: list[StaffMember] = []
    for member_id in sorted(state.members):
        member = state.members[member_id]
        member.age += 1
        if member.age >= rules.retire_age:
            retired.append(member)
            del state.members[member_id]
    state.missions = [m for m in state.missions if m.staff_id in state.members]
    return retired


# ------------------------------------------------------------------ coaching


def coaching_bonus(state: StaffState, team_id: str, rules: StaffRules) -> dict[str, int]:
    """Extra growth (percent) per attribute group from the club's coaches.

    The best coach in a group gives skill x ``coach_bonus_at_100`` / 100; every other
    coach adds ``assistant_percent`` of their own bonus. Capped at ``coach_bonus_cap``.
    """
    coaches = state.in_role(team_id, StaffRole.COACH)
    bonuses: dict[str, int] = {}
    for group, skill in GROUP_SKILL.items():
        values = sorted((c.skills[skill] for c in coaches), reverse=True)
        if not values:
            bonuses[group] = 0
            continue
        total = values[0] * rules.coach_bonus_at_100
        total += sum(
            v * rules.coach_bonus_at_100 * rules.assistant_percent // 100 for v in values[1:]
        )
        bonuses[group] = min(rules.coach_bonus_cap, total // 100)
    return bonuses


def all_coaching(
    state: StaffState, world: WorldState, rules: StaffRules
) -> dict[str, dict[str, int]]:
    return {team_id: coaching_bonus(state, team_id, rules) for team_id in sorted(world.teams)}


# ------------------------------------------------------------------ scouting


def knowledge_of(state: StaffState, player_id: str, rules: StaffRules) -> Knowledge:
    return state.knowledge.get(player_id) or Knowledge(rules.base_knowledge, rules.base_knowledge)


def start_mission(
    state: StaffState, member_id: str, player_id: str, team_id: str, rules: StaffRules
) -> ScoutMission:
    member = state.members[member_id]
    if member.team_id != team_id or member.role is not StaffRole.SCOUT:
        raise ValueError(f"{member.name} is not one of your scouts")
    if any(m.staff_id == member_id for m in state.missions):
        raise ValueError(f"{member.name} is already on a mission")
    if any(m.player_id == player_id for m in state.missions):
        raise ValueError("a scout is already watching that player")
    mission = ScoutMission(member_id, player_id, rules.scout_weeks)
    state.missions.append(mission)
    return mission


def _learned(skill: int, rng: Rng, rules: StaffRules) -> int:
    """Knowledge from one mission: about the scout's skill, a little noisy. A perfect
    scout (100) always comes back with the exact numbers."""
    if skill >= 100:
        return 100
    noise = rules.scout_noise
    return max(0, min(99, skill + rng.randbelow(2 * noise + 1) - noise))


@dataclass(frozen=True, slots=True)
class ScoutReport:
    staff_id: str
    player_id: str
    knowledge: Knowledge


def advance_missions(
    state: StaffState, world: WorldState, rng: Rng, rules: StaffRules
) -> list[ScoutReport]:
    """One week of scouting. Finished missions raise what the club knows."""
    reports: list[ScoutReport] = []
    remaining: list[ScoutMission] = []
    for mission in state.missions:
        mission.weeks_left -= 1
        if mission.weeks_left > 0:
            remaining.append(mission)
            continue
        if mission.player_id not in world.players or mission.staff_id not in state.members:
            continue
        scout = state.members[mission.staff_id]
        old = knowledge_of(state, mission.player_id, rules)
        new = Knowledge(
            ability=max(old.ability, _learned(scout.skills["ability_analysis"], rng, rules)),
            potential=max(old.potential, _learned(scout.skills["potential_analysis"], rng, rules)),
        )
        state.knowledge[mission.player_id] = new
        reports.append(ScoutReport(mission.staff_id, mission.player_id, new))
    state.missions = remaining
    return reports


# ------------------------------------------------------------------ negotiation


@dataclass(frozen=True, slots=True)
class Negotiation:
    agreed: bool
    price: int  # what the other side settled on (0 when the talks collapsed)


def negotiate(skill: int, asking: int, rng: Rng, rules: StaffRules) -> Negotiation:
    """A scout talks a price down (or gets talked up). Weak negotiators may collapse.

    Price = asking x (1 + (50 - skill) x markup + noise); collapse chance below
    ``negotiation_fail_below``.
    """
    fail_hundredths = (
        max(0, rules.negotiation_fail_below - skill) * rules.negotiation_fail_per_point_hundredths
    )
    if fail_hundredths and rng.randbelow(10_000) < fail_hundredths:
        return Negotiation(False, 0)
    noise = rules.negotiation_noise_percent
    swing = (rng.randbelow(2 * noise + 1) - noise) * 100 if noise else 0
    markup = (50 - skill) * rules.negotiation_markup_per_point_hundredths + swing
    return Negotiation(True, max(0, asking * (10_000 + markup) // 10_000))


# ------------------------------------------------------------------ development report


def _snapshot(world: WorldState, player_ids: list[str]) -> dict[str, dict[str, int]]:
    shot: dict[str, dict[str, int]] = {}
    for player_id in player_ids:
        player = world.players[player_id]
        values = {name: player.ratings[name] for name in CORE_ATTRIBUTES}
        values["potential"] = player.potential
        shot[player_id] = values
    return shot


def development_lines(
    before: Mapping[str, Mapping[str, int]], world: WorldState, player_ids: list[str]
) -> list[DevelopmentLine]:
    """Change of every listed player since ``before`` (players not in it are skipped)."""
    lines: list[DevelopmentLine] = []
    for player_id in player_ids:
        old = before.get(player_id)
        if old is None:
            continue
        player = world.players[player_id]
        attributes = {name: player.ratings[name] - old[name] for name in CORE_ATTRIBUTES}
        groups = {
            group: sum(attributes[name] for name in names) // len(names)
            for group, names in ATTRIBUTE_GROUPS.items()
        }
        lines.append(
            DevelopmentLine(
                player_id=player_id,
                groups=groups,
                attributes=attributes,
                average=sum(attributes.values()) // len(attributes),
                potential=player.potential - old["potential"],
            )
        )
    return lines


def close_development_month(state: StaffState, world: WorldState, team_id: str, label: str) -> None:
    """Month close: the coaches compare every player with last month, then take a new
    snapshot."""
    team = world.teams[team_id]
    members = [*team.senior, *team.academy]
    state.report = development_lines(state.snapshot, world, members)
    state.report_label = label
    state.snapshot = _snapshot(world, members)


def take_snapshot(state: StaffState, world: WorldState, team_id: str) -> None:
    team = world.teams[team_id]
    state.snapshot = _snapshot(world, [*team.senior, *team.academy])
