# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Staff page: your head coach, coaches, analyst, and scouts; the staff market;
and your scouts' missions.

Every staff member has the same ten skills (0 to 100). The tables show the three skills
that matter most for the role; select a member to see all ten on the card.
"""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.widgets import Button, DataTable, Select, Static, TabbedContent, TabPane

from tacsim.career import manager
from tacsim.career.season import Career
from tacsim.management import staff as crew
from tacsim.management.contracts import RuleViolationError
from tacsim.models.staff import ROLE_SKILLS, STAFF_SKILLS, StaffMember, StaffRole, staff_wage
from tacsim.ui import strings
from tacsim.ui.sortable_table import SortableTable

#: The three skills shown in the tables for each role, most important first. The analyst
#: only uses Power Analysis; the other two describe how well they read players and plans.
KEY_SKILLS: dict[StaffRole, tuple[str, str, str]] = {
    StaffRole.HEAD_COACH: ("veto_pick", "tactics", "feedback"),
    StaffRole.COACH: ("control_coaching", "judgment_coaching", "mental_coaching"),
    StaffRole.ANALYST: ("power_analysis", "ability_analysis", "tactics"),
    StaffRole.SCOUT: ("negotiation", "ability_analysis", "potential_analysis"),
}
MINE_COLUMNS = (
    "Name",
    "Role",
    "Age",
    "Rating",
    "Key skill 1",
    "Key skill 2",
    "Key skill 3",
    "Wage",
)
MARKET_COLUMNS = (
    "Name",
    "Rated as",
    "Age",
    "Rating",
    "Key skill 1",
    "Key skill 2",
    "Key skill 3",
    "Asking wage",
)
ACTIONS = ("staff_role_apply", "staff_release", "staff_hire")
ANY_ROLE = "any"


def _skill_style(value: int) -> str:
    if value >= 75:
        return "bold #4ade80"
    if value >= 50:
        return "#facc15"
    if value >= 30:
        return "bold"
    return "#f87171"


def _skill_cell(name: str, value: int) -> Text:
    text = Text(f"{strings.STAFF_SKILL_NAMES[name]} ")
    text.append(str(value), style=_skill_style(value))
    return text


def _role_name(role: StaffRole | None) -> str:
    return strings.STAFF_ROLES[role.value] if role else "-"


def staff_card(member: StaffMember, career: Career) -> Text:
    """Everything about one staff member: all ten skills, next to a rating for each role."""
    card = Text()
    card.append(f"{member.name}  ", style="bold #f0c040")
    card.append(
        strings.STAFF_CARD_BIO.format(
            role=_role_name(member.role), age=member.age, wage=member.wage
        )
    )
    if member.team_id is not None and member.team_id != manager.my_team(career).id:
        card.append("  " + career.world.teams[member.team_id].name)
    card.append("\n")
    used = set(ROLE_SKILLS[member.role]) if member.role else set()
    roles = list(StaffRole)
    card.append(f"{strings.STAFF_CARD_SKILLS:<28}", style="bold underline")
    card.append(strings.STAFF_CARD_ROLES + "\n", style="bold underline")
    for index, name in enumerate(STAFF_SKILLS):
        value = member.skills[name]
        mark = "* " if name in used else "  "
        card.append(f"{mark}{strings.STAFF_SKILL_NAMES[name]:<20}")
        card.append(f"{value:>4}", style=_skill_style(value))
        card.append("  ")
        if index < len(roles):
            card.append(f"{_role_name(roles[index]):<14}{member.rating(roles[index]):>4}")
        elif index == len(roles) + 1 and used:
            card.append(strings.STAFF_CARD_USED, style="dim italic")
        card.append("\n")
    return card


class StaffMessage(Message):
    def __init__(self, text: str) -> None:
        super().__init__()
        self.text = text


class StaffView(Horizontal):
    """Call ``refresh_view()`` after each week."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career
        self._shown: str | None = None  # staff member on the card

    def compose(self) -> ComposeResult:
        with Vertical(classes="main"):
            yield Static(id="staff_summary", classes="toolbar-info")
            with TabbedContent(id="staff_tabs"):
                with (
                    TabPane(strings.STAFF_TAB_MINE, id="staff_tab_mine"),
                    Vertical(classes="panel"),
                ):
                    yield Static(strings.STAFF_MINE, classes="panel-title")
                    yield SortableTable(id="staff_mine", cursor_type="row")
                    with Horizontal(classes="toolbar"):
                        yield Select[str](
                            [(strings.STAFF_ROLES[r.value], r.value) for r in StaffRole],
                            id="staff_role",
                            allow_blank=False,
                        )
                        yield Button(
                            strings.STAFF_SET_ROLE, id="staff_role_apply", variant="primary"
                        )
                        yield Button(strings.STAFF_RELEASE, id="staff_release", variant="error")
                    yield Static(id="staff_missions", classes="panel-body")
                with (
                    TabPane(strings.STAFF_TAB_MARKET, id="staff_tab_market"),
                    Vertical(classes="panel"),
                ):
                    yield Static(strings.STAFF_MARKET, classes="panel-title")
                    with Horizontal(classes="toolbar"):
                        yield Select[str](
                            [(strings.STAFF_ANY_ROLE, ANY_ROLE)]
                            + [(strings.STAFF_ROLES[r.value], r.value) for r in StaffRole],
                            id="staff_filter",
                            value=ANY_ROLE,
                            allow_blank=False,
                        )
                        yield Select[str](
                            [(strings.STAFF_ROLES[r.value], r.value) for r in StaffRole],
                            id="staff_hire_role",
                            allow_blank=False,
                        )
                        yield Button(strings.STAFF_HIRE, id="staff_hire", variant="success")
                    yield SortableTable(id="staff_market", cursor_type="row")
            yield Static(strings.STAFF_CARD_EMPTY, id="staff_card", classes="card")

    def on_mount(self) -> None:
        self.query_one("#staff_mine", SortableTable).add_columns(*MINE_COLUMNS)
        self.query_one("#staff_market", SortableTable).add_columns(*MARKET_COLUMNS)

    # ------------------------------------------------------------ refresh

    def refresh_view(self) -> None:
        career = self.career
        team = manager.my_team(career)
        staff = career.staff
        rules = career.rules.staff
        filled = ", ".join(
            f"{strings.STAFF_ROLES[r.value]} "
            f"{len(staff.in_role(team.id, r))}/{rules.slots[r.value]}"
            for r in StaffRole
        )
        bonus = crew.coaching_bonus(staff, team.id, rules)
        coaching = ", ".join(
            f"{strings.GROUP_NAMES[group]} +{value}%" for group, value in bonus.items()
        )
        self.query_one("#staff_summary", Static).update(
            strings.STAFF_SUMMARY.format(
                filled=filled, bill=crew.staff_bill(staff, team.id), coaching=coaching
            )
        )
        table = self.query_one("#staff_mine", SortableTable)
        selected = table.selected_key()
        table.clear()
        for member in staff.team_staff(team.id):
            cells = (
                [_skill_cell(s, member.skills[s]) for s in KEY_SKILLS[member.role]]
                if member.role
                else [Text("-")] * 3
            )
            table.add_row(
                member.name,
                _role_name(member.role),
                str(member.age),
                str(member.rating(member.role)) if member.role else "-",
                *cells,
                f"{member.wage:,}",
                key=member.id,
            )
        table.resort()
        if selected is not None:
            table.move_to_key(selected)
        self._fill_market()
        self._fill_missions()
        self._show_card(self._shown)

    def _fill_market(self) -> None:
        career = self.career
        rules = career.rules.staff
        role_filter = str(self.query_one("#staff_filter", Select).value)
        table = self.query_one("#staff_market", SortableTable)
        selected = table.selected_key()
        table.clear()

        def role_for(member: StaffMember) -> StaffRole:
            return StaffRole(role_filter) if role_filter != ANY_ROLE else member.best_role

        members = sorted(career.staff.free_agents(), key=lambda m: (-m.rating(role_for(m)), m.id))
        for member in members:
            role = role_for(member)
            table.add_row(
                member.name,
                _role_name(role),
                str(member.age),
                str(member.rating(role)),
                *[_skill_cell(s, member.skills[s]) for s in KEY_SKILLS[role]],
                f"{max(member.wage, staff_wage(member, role, rules)):,}",
                key=member.id,
            )
        table.resort()
        if selected is not None:
            table.move_to_key(selected)

    def _fill_missions(self) -> None:
        career = self.career
        staff = career.staff
        lines = [
            strings.STAFF_MISSION.format(
                scout=staff.members[m.staff_id].name,
                player=career.world.players[m.player_id].handle,
                weeks=m.weeks_left,
            )
            for m in staff.missions
            if m.staff_id in staff.members
        ]
        self.query_one("#staff_missions", Static).update(
            "\n".join(lines) if lines else strings.STAFF_NO_MISSIONS
        )

    def _show_card(self, member_id: str | None) -> None:
        card = self.query_one("#staff_card", Static)
        member = self.career.staff.members.get(member_id or "")
        self._shown = member.id if member else None
        card.update(staff_card(member, self.career) if member else strings.STAFF_CARD_EMPTY)

    # ------------------------------------------------------------ actions

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "staff_filter":
            event.stop()
            self._fill_market()
            if event.value != ANY_ROLE:
                self.query_one("#staff_hire_role", Select).value = event.value
        elif event.select.id in ("staff_hire_role", "staff_role"):
            event.stop()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id not in ("staff_mine", "staff_market"):
            return
        event.stop()
        member_id = None if event.row_key.value is None else str(event.row_key.value)
        self._show_card(member_id)
        member = self.career.staff.members.get(member_id or "")
        if event.data_table.id == "staff_mine" and member is not None and member.role:
            self.query_one("#staff_role", Select).value = member.role.value

    def _selected(self, table_id: str) -> str:
        key = self.query_one(f"#{table_id}", SortableTable).selected_key()
        if key is None:
            raise RuleViolationError(strings.NOTHING_SELECTED)
        return key

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button = event.button.id or ""
        if button not in ACTIONS:
            return
        event.stop()
        try:
            message = self._act(button)
        except (RuleViolationError, ValueError) as error:
            message = str(error)
        self.refresh_view()
        self.post_message(StaffMessage(message))

    def _act(self, button: str) -> str:
        career = self.career
        if button == "staff_hire":
            member_id = self._selected("staff_market")
            role = StaffRole(str(self.query_one("#staff_hire_role", Select).value))
            member = manager.hire_staff(career, member_id, role)
            return strings.STAFF_HIRED.format(name=member.name, role=_role_name(role))
        member_id = self._selected("staff_mine")
        member = career.staff.members[member_id]
        if button == "staff_release":
            paid = manager.release_staff(career, member_id)
            return strings.STAFF_RELEASED.format(name=member.name, paid=paid)
        role = StaffRole(str(self.query_one("#staff_role", Select).value))
        manager.set_staff_role(career, member_id, role)
        return strings.STAFF_ROLE_SET.format(name=member.name, role=_role_name(role))
