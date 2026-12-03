"""Club staff: head coach, coaches, analyst, scouts (docs/management.md section 8).

Every staff member has the same ten skills (0 to 100); the role decides which ones
matter. A member can be moved to another role at any time.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from tacsim.models.rules import StaffRules

STAFF_SKILLS = (
    "veto_pick",
    "tactics",
    "feedback",
    "negotiation",
    "ability_analysis",
    "potential_analysis",
    "power_analysis",
    "control_coaching",
    "judgment_coaching",
    "mental_coaching",
)
SKILL_MAX = 100


class StaffRole(StrEnum):
    HEAD_COACH = "head_coach"
    COACH = "coach"
    ANALYST = "analyst"
    SCOUT = "scout"


#: The skills each role uses.
ROLE_SKILLS: dict[StaffRole, tuple[str, ...]] = {
    StaffRole.HEAD_COACH: ("veto_pick", "tactics", "feedback"),
    StaffRole.SCOUT: ("negotiation", "ability_analysis", "potential_analysis"),
    StaffRole.ANALYST: ("power_analysis",),
    StaffRole.COACH: ("control_coaching", "judgment_coaching", "mental_coaching"),
}

#: The three kinds of player attribute, each helped by one coaching skill.
ATTRIBUTE_GROUPS: dict[str, tuple[str, ...]] = {
    "control": ("aim", "reflexes", "clutch"),
    "judgment": ("game_sense", "positioning", "utility"),
    "mental": ("communication", "mentality", "consistency"),
}
GROUP_SKILL = {
    "control": "control_coaching",
    "judgment": "judgment_coaching",
    "mental": "mental_coaching",
}


def group_of(attribute: str) -> str:
    for group, attributes in ATTRIBUTE_GROUPS.items():
        if attribute in attributes:
            return group
    raise KeyError(attribute)


@dataclass(slots=True)
class StaffMember:
    id: str  # "st_0001"
    name: str
    age: int
    skills: dict[str, int]
    wage: int  # funds per month
    team_id: str | None = None
    role: StaffRole | None = None

    def rating(self, role: StaffRole) -> int:
        """Average of the skills the role uses."""
        names = ROLE_SKILLS[role]
        return sum(self.skills[name] for name in names) // len(names)

    @property
    def best_role(self) -> StaffRole:
        return max(StaffRole, key=lambda role: (self.rating(role), role.value))


def staff_wage(member: StaffMember, role: StaffRole, rules: StaffRules) -> int:
    """Monthly wage a staff member asks for in ``role``, rounded to 50."""
    raw = rules.wage_base + member.rating(role) * rules.wage_per_point
    return (raw + 25) // 50 * 50


def asking_wage(member: StaffMember, rules: StaffRules) -> int:
    """What a free staff member asks: priced on their best role."""
    return staff_wage(member, member.best_role, rules)


@dataclass(slots=True)
class ScoutMission:
    staff_id: str
    player_id: str
    weeks_left: int


@dataclass(slots=True)
class Knowledge:
    """How well the manager's club knows a player (0 = ±5.00, 100 = exact)."""

    ability: int = 0
    potential: int = 0


@dataclass(slots=True)
class DevelopmentLine:
    """One player's change over the last month (hundredths)."""

    player_id: str
    groups: dict[str, int]  # control / judgment / mental average change
    attributes: dict[str, int]
    average: int
    potential: int


@dataclass(slots=True)
class StaffState:
    members: dict[str, StaffMember] = field(default_factory=dict[str, StaffMember])
    next_number: int = 1
    knowledge: dict[str, Knowledge] = field(default_factory=dict[str, Knowledge])
    missions: list[ScoutMission] = field(default_factory=list[ScoutMission])
    talks_blocked: dict[str, int] = field(default_factory=dict[str, int])  # player -> abs week
    #: manager's players at the last month close: ratings plus "potential"
    snapshot: dict[str, dict[str, int]] = field(default_factory=dict[str, dict[str, int]])
    report: list[DevelopmentLine] = field(default_factory=list[DevelopmentLine])
    report_label: str = ""  # e.g. "2027 W04-W08"

    def team_staff(self, team_id: str) -> list[StaffMember]:
        return sorted(
            (m for m in self.members.values() if m.team_id == team_id),
            key=lambda m: (list(StaffRole).index(m.role) if m.role else 9, m.id),
        )

    def in_role(self, team_id: str, role: StaffRole) -> list[StaffMember]:
        return [m for m in self.team_staff(team_id) if m.role is role]

    def head_coach(self, team_id: str) -> StaffMember | None:
        found = self.in_role(team_id, StaffRole.HEAD_COACH)
        return found[0] if found else None

    def analyst(self, team_id: str) -> StaffMember | None:
        found = self.in_role(team_id, StaffRole.ANALYST)
        return found[0] if found else None

    def free_agents(self) -> list[StaffMember]:
        return sorted((m for m in self.members.values() if m.team_id is None), key=lambda m: m.id)
