# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Training page: each player's weekly plan.

Pick up to three attributes to work on, then drag the bar to share the week between
practice (growth), rest (fatigue and morale), and streaming (income and fans). The three
shares always add up to 100.
"""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.widgets import Button, DataTable, Select, SelectionList, Static

from tacsim.career import manager
from tacsim.career.season import Career
from tacsim.core.ratings import format_rating
from tacsim.management import staff as crew
from tacsim.management.contracts import RuleViolationError
from tacsim.management.development import plan_effects
from tacsim.models.world import CORE_ATTRIBUTES, TrainingPlan
from tacsim.ui import strings
from tacsim.ui.sortable_table import SortableTable
from tacsim.ui.split_bar import SplitBar

COLUMNS = (
    "Player",
    "Squad",
    "Average",
    "Potential",
    "Focus",
    "Week split",
    "Fatigue",
    "Morale",
)
ACTIONS = ("train_apply", "train_apply_all", "train_reset")


def _range(low_high: tuple[int, int]) -> str:
    low, high = low_high
    return format_rating(low) if low == high else f"{format_rating(low)}-{format_rating(high)}"


class TrainingMessage(Message):
    """The result of an action on the Training page, for the hub's message line."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.text = text


class TrainingView(Horizontal):
    """Call ``refresh_view()`` after each week."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career
        self._editing: str | None = None
        self._loading = False

    def compose(self) -> ComposeResult:
        with Vertical(classes="main panel"):
            yield Static(strings.TRAIN_SQUAD, classes="panel-title")
            yield SortableTable(id="train_table", cursor_type="row")
        with Vertical(id="train_editor", classes="panel"):
            yield Static(id="train_player", classes="panel-title")
            yield Static(
                strings.TRAIN_FOCUS.format(count=self.career.rules.training.max_focus_attributes),
                classes="panel-body",
            )
            yield SelectionList[str](
                *[(strings.ATTRIBUTE_NAMES[name], name, False) for name in CORE_ATTRIBUTES],
                id="train_attributes",
            )
            yield Static(strings.TRAIN_SPLIT, classes="panel-title")
            yield SplitBar(id="train_bar")
            yield Static(id="train_effects", classes="panel-body")
            with Horizontal(classes="toolbar"):
                yield Select[str](
                    [
                        (strings.TRAIN_PRESETS.get(preset.name, preset.name.title()), preset.name)
                        for preset in self.career.rules.training.presets
                    ],
                    id="train_preset",
                    prompt=strings.TRAIN_PRESET_PROMPT,
                )
                yield Button(strings.TRAIN_RESET, id="train_reset")
            with Horizontal(classes="toolbar"):
                yield Button(strings.TRAIN_APPLY, id="train_apply", variant="primary")
                yield Button(strings.TRAIN_APPLY_ALL, id="train_apply_all", variant="warning")

    def on_mount(self) -> None:
        self.query_one("#train_table", SortableTable).add_columns(*COLUMNS)

    # ------------------------------------------------------------ refresh

    def refresh_view(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        table = self.query_one("#train_table", SortableTable)
        selected = table.selected_key()
        table.clear()
        keys: list[str] = []
        groups = (
            (team.roster, strings.TRAIN_STARTER),
            (team.bench, strings.TRAIN_BENCH),
            (team.academy, strings.TRAIN_ACADEMY),
        )
        for members, label in groups:
            for player_id in members:
                player = world.players[player_id]
                seen = manager.scouted(career, player)
                plan = manager.training_plan(career, player_id)
                focus = ", ".join(strings.ATTRIBUTE_NAMES[a] for a in plan.attributes) or "-"
                table.add_row(
                    player.handle,
                    label,
                    _range(seen["average"]),
                    _range(seen["potential"]),
                    focus,
                    f"{plan.practice} / {plan.rest} / {plan.stream}",
                    str(player.fatigue),
                    str(player.morale),
                    key=player_id,
                )
                keys.append(player_id)
        table.resort()
        if keys:
            if selected in keys:
                table.move_to_key(selected)
            if self._editing not in keys:
                self._load(table.selected_key() or keys[0])
        else:
            self._editing = None
            self._show_effects()

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        if event.data_table.id == "train_table" and event.row_key.value is not None:
            self._load(str(event.row_key.value))

    def _load(self, player_id: str) -> None:
        """Put this player's saved plan in the editor."""
        self._editing = player_id
        self._put(manager.training_plan(self.career, player_id))

    def _put(self, plan: TrainingPlan) -> None:
        self._loading = True
        try:
            choices = self.query_one("#train_attributes", SelectionList)
            choices.deselect_all()
            for name in plan.attributes:
                choices.select(name)
            self.query_one(SplitBar).load(practice=plan.practice, rest=plan.rest)
        finally:
            self._loading = False
        self._show_effects()

    def _plan(self) -> TrainingPlan:
        bar = self.query_one(SplitBar)
        chosen = set(self.query_one("#train_attributes", SelectionList).selected)
        return TrainingPlan(
            attributes=tuple(name for name in CORE_ATTRIBUTES if name in chosen),
            practice=bar.practice,
            rest=bar.rest,
            stream=bar.stream,
        )

    def _show_effects(self) -> None:
        title = self.query_one("#train_player", Static)
        effects = self.query_one("#train_effects", Static)
        if self._editing is None:
            title.update(strings.TRAIN_NO_PLAYER)
            effects.update("")
            return
        career = self.career
        player = career.world.players[self._editing]
        title.update(strings.TRAIN_PLAN_FOR.format(name=player.handle))
        plan = self._plan()
        fans = career.finance.teams[manager.my_team(career).id].fans
        result = plan_effects(plan, fans, career.rules)
        text = Text()
        if plan.attributes:
            text.append(strings.TRAIN_GROWTH_FOCUS.format(focused=result.focused_growth))
            text.append("   ")
            text.append(strings.TRAIN_GROWTH_OTHER.format(other=result.other_growth))
        else:
            text.append(strings.TRAIN_GROWTH_ALL.format(growth=result.focused_growth))
        text.append("\n")
        text.append(strings.TRAIN_FATIGUE.format(recovery=result.recovery, strain=result.strain))
        if result.morale_bonus:
            text.append("   " + strings.TRAIN_MORALE.format(bonus=result.morale_bonus))
        text.append("\n")
        text.append(
            strings.TRAIN_STREAMING.format(income=result.stream_income, fans=result.stream_fans)
        )
        bonus = crew.coaching_bonus(career.staff, manager.my_team(career).id, career.rules.staff)
        text.append("\n" + strings.TRAIN_COACHING.format(**bonus))
        effects.update(text)

    # ------------------------------------------------------------ editing

    def on_selection_list_selected_changed(self, event: SelectionList.SelectedChanged) -> None:
        if self._loading:
            return
        event.stop()
        choices = event.selection_list
        limit = self.career.rules.training.max_focus_attributes
        if len(choices.selected) > limit:
            saved = manager.training_plan(self.career, self._editing) if self._editing else None
            keep = [name for name in choices.selected if saved and name in saved.attributes]
            extra = [name for name in choices.selected if name not in keep]
            self._loading = True
            try:
                for name in (keep + extra)[limit:]:
                    choices.deselect(name)
            finally:
                self._loading = False
            self.post_message(TrainingMessage(strings.TRAIN_TOO_MANY.format(count=limit)))
        self._show_effects()

    def on_split_bar_changed(self, event: SplitBar.Changed) -> None:
        event.stop()
        if not self._loading:
            self._show_effects()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id != "train_preset" or event.value is Select.BLANK:
            return
        event.stop()
        for preset in self.career.rules.training.presets:
            if preset.name == event.value:
                self._put(
                    TrainingPlan(
                        attributes=preset.attributes,
                        practice=preset.practice,
                        rest=preset.rest,
                        stream=preset.stream,
                    )
                )
                self.post_message(TrainingMessage(strings.TRAIN_PRESET_LOADED))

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
        self.post_message(TrainingMessage(message))

    def _act(self, button: str) -> str:
        if self._editing is None:
            return strings.TRAIN_NO_PLAYER
        career = self.career
        if button == "train_reset":
            self._load(self._editing)
            return strings.TRAIN_RESET_DONE
        plan = self._plan()
        if button == "train_apply_all":
            team = manager.my_team(career)
            manager.set_training_plan(career, [*team.senior, *team.academy], plan)
            return strings.TRAIN_SAVED_ALL
        manager.set_training_plan(career, [self._editing], plan)
        name = career.world.players[self._editing].handle
        return strings.TRAIN_SAVED.format(name=name)
