"""Seeded generation of club staff (docs/management.md section 8)."""

from __future__ import annotations

from tacsim.core.rng import Rng
from tacsim.models.catalog import Region
from tacsim.models.rules import StaffRules
from tacsim.models.staff import (
    ROLE_SKILLS,
    SKILL_MAX,
    STAFF_SKILLS,
    StaffMember,
    StaffRole,
    StaffState,
    asking_wage,
    staff_wage,
)
from tacsim.models.world import WorldState
from tacsim.schema.world import NamePoolsSchema
from tacsim.worldgen.generator import clamp, int_normal, syllable_word


def new_member(
    state: StaffState,
    rng: Rng,
    pools: NamePoolsSchema,
    rules: StaffRules,
    *,
    role: StaffRole,
    main_mean: int,
    region: Region | None = None,
) -> StaffMember:
    """A staff member who is good at ``role`` (around ``main_mean``) and weaker elsewhere."""
    regions = sorted(pools.regions)
    home = region or regions[rng.randbelow(len(regions))]
    names = pools.regions[home]
    name = f"{syllable_word(rng, names.given, 0.4)} {syllable_word(rng, names.family, 0.3)}"
    main = set(ROLE_SKILLS[role])
    skills: dict[str, int] = {}
    for skill in STAFF_SKILLS:
        mean = main_mean if skill in main else main_mean - rules.other_skill_gap
        skills[skill] = clamp(int_normal(rng, mean, rules.skill_stddev), 1, SKILL_MAX)
    age = rules.age_min + rng.randbelow(rules.age_max - rules.age_min + 1)
    member = StaffMember(
        id=f"st_{state.next_number:04d}", name=name, age=age, skills=skills, wage=0
    )
    state.next_number += 1
    member.wage = asking_wage(member, rules)
    state.members[member.id] = member
    return member


def _role_order(rules: StaffRules) -> list[StaffRole]:
    order: list[StaffRole] = []
    for role in StaffRole:
        order.extend([role] * rules.start_roles[role.value])
    return order


def init_staff(
    world: WorldState, pools: NamePoolsSchema, rules: StaffRules, rng: Rng
) -> StaffState:
    """Every club gets its starting staff (better at bigger clubs); the rest are free."""
    state = StaffState()
    for team_id in sorted(world.teams):
        team = world.teams[team_id]
        mean = (
            rules.main_skill_base + team.reputation * rules.main_skill_per_reputation_percent // 100
        )
        for role in _role_order(rules):
            member = new_member(
                state, rng, pools, rules, role=role, main_mean=mean, region=team.region
            )
            member.team_id, member.role = team_id, role
            member.wage = staff_wage(member, role, rules)
    add_free_staff(state, pools, rules, rng, rules.free_pool)
    return state


def add_free_staff(
    state: StaffState, pools: NamePoolsSchema, rules: StaffRules, rng: Rng, count: int
) -> None:
    roles = list(StaffRole)
    for index in range(count):
        new_member(
            state,
            rng,
            pools,
            rules,
            role=roles[index % len(roles)],
            main_mean=rules.free_main_skill_mean,
        )
