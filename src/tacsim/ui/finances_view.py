# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Finances page.

Overview: ledger, the finance director's notes, and the budget bar (drag to re-split the
board's season pool). Sponsors: current sponsors, offers waiting for an answer, and every
brand from tier D to S, which the manager can ask for a sponsorship."""

from __future__ import annotations

from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.widgets import Button, Select, Static, TabbedContent, TabPane

from tacsim.career import manager
from tacsim.career.season import Career
from tacsim.management import finance as money
from tacsim.management.contracts import RuleViolationError
from tacsim.models.finance import TIERS, Budget, Category, ShootKind
from tacsim.ui import strings
from tacsim.ui.budget_bar import BudgetBar
from tacsim.ui.sortable_table import SortableTable

COLUMNS: dict[str, tuple[str, ...]] = {
    "ledger": ("Line", "This month", "Last month", "This season", "Last season"),
    "budgets": ("Budget", "Limit", "Used", "Left"),
    "sponsor_table": ("Sponsor", "Per month", "Months left", "Bonuses"),
    "offers": ("Offer", "From", "Details", "Value", "Expires"),
    "brands": (
        "Tier",
        "Brand",
        "Minimum reputation",
        "Per month",
        "Months",
        "Chance",
        "Status",
    ),
}
ACTIONS = (
    "budget_apply",
    "budget_reset",
    "offer_accept",
    "offer_day",
    "offer_campaign",
    "offer_decline",
    "brand_request",
)
ANY_TIER = "any"
RUNWAY_SHOWN = 36  # months; beyond this the estimate is just "years"
INCOME_STYLE = "#4ade80"
TIER_COLORS = {"S": "#F0C040", "A": "#C084FC", "B": "#60A5FA", "C": "#4ADE80", "D": "#A3A3A3"}
EXPENSE_STYLE = "#f87171"


def _money(amount: int) -> Text:
    style = INCOME_STYLE if amount > 0 else EXPENSE_STYLE if amount < 0 else ""
    return Text(f"{amount:+,}" if amount else "0", style=style, justify="right")


class FinanceMessage(Message):
    """The result of an action on the Finances page, for the hub's message line."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.text = text


class FinancesView(Vertical):
    """Call ``refresh_view()`` after each week. Actions report through ``on_message``."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career

    def compose(self) -> ComposeResult:
        yield Static(id="fin_summary", classes="toolbar-info")
        with TabbedContent(id="fin_tabs"):
            with TabPane(strings.FIN_TAB_OVERVIEW, id="fin_overview"), Vertical(classes="panel"):
                yield Static(strings.FIN_LEDGER, classes="panel-title")
                yield SortableTable(id="ledger", cursor_type="row")
                yield Static(id="fin_net", classes="panel-body")
                yield Static(strings.FIN_NOTES, classes="panel-title")
                yield Static(id="fin_notes", classes="panel-body")
            with (
                TabPane(strings.FIN_TAB_BUDGETS, id="fin_budgets"),
                Vertical(id="fin_right", classes="panel"),
            ):
                yield Static(strings.FIN_BUDGETS, classes="panel-title")
                yield SortableTable(id="budgets", cursor_type="row")
                yield Static(strings.FIN_SPLIT, classes="panel-title")
                yield BudgetBar(id="budget_bar")
                with Horizontal(classes="toolbar"):
                    yield Button(strings.FIN_APPLY, id="budget_apply", variant="primary")
                    yield Button(strings.FIN_RESET, id="budget_reset")
            with TabPane(strings.FIN_TAB_SPONSORS, id="fin_sponsors"), Vertical(id="spon_body"):
                with Vertical(classes="panel"):
                    yield Static(id="sponsor_title", classes="panel-title")
                    yield SortableTable(id="sponsor_table", cursor_type="row")
                with Vertical(classes="panel"):
                    yield Static(strings.FIN_OFFERS, classes="panel-title")
                    yield SortableTable(id="offers", cursor_type="row")
                    with Horizontal(classes="toolbar"):
                        yield Button(strings.FIN_ACCEPT, id="offer_accept", variant="success")
                        yield Button(strings.FIN_DAY_SHOOT, id="offer_day", variant="primary")
                        yield Button(strings.FIN_CAMPAIGN, id="offer_campaign", variant="warning")
                        yield Button(strings.FIN_DECLINE, id="offer_decline", variant="error")
            with (
                TabPane(strings.FIN_TAB_BRANDS, id="fin_brands"),
                Vertical(id="spon_right", classes="panel"),
            ):
                yield Static(id="brands_title", classes="panel-title")
                with Horizontal(classes="toolbar"):
                    yield Select[str](
                        [(strings.FIN_ANY_TIER, ANY_TIER)]
                        + [(f"Tier {t}", t) for t in reversed(TIERS)],
                        id="brand_tier",
                        value=ANY_TIER,
                        allow_blank=False,
                    )
                    yield Button(strings.FIN_REQUEST, id="brand_request", variant="success")
                yield SortableTable(id="brands", cursor_type="row")

    def on_mount(self) -> None:
        for table_id, columns in COLUMNS.items():
            self.query_one(f"#{table_id}", SortableTable).add_columns(*columns)

    # ------------------------------------------------------------ refresh

    def refresh_view(self) -> None:
        career = self.career
        world = career.world
        rules = career.rules.finance
        team = manager.my_team(career)
        finance = career.finance.teams[team.id]
        runway = money.runway_months(world, team, finance, rules)
        value = money.club_value(
            world,
            team,
            finance,
            rules,
            lambda pid: manager.valuation(world.players[pid]) if world.players[pid].contract else 0,
        )
        self.query_one("#fin_summary", Static).update(
            strings.FIN_SUMMARY.format(
                funds=team.funds,
                value=value,
                fans=finance.fans,
                runway=(
                    strings.FIN_STABLE
                    if runway is None
                    else strings.FIN_RUNWAY_LONG
                    if runway > RUNWAY_SHOWN
                    else strings.FIN_RUNWAY.format(months=runway)
                ),
                income=money.monthly_income(team, finance, rules),
                costs=money.monthly_costs(world, team, rules),
            )
        )
        self._fill_ledger(finance)
        self._fill_budgets()
        self._load_bar()
        self._fill_sponsors()
        self._fill_offers()
        self._fill_brands()
        notes = money.warnings(career.finance, world, team.id, rules)
        self.query_one("#fin_notes", Static).update("\n".join(notes) or strings.FIN_ALL_GOOD)

    def _fill_ledger(self, finance: Any) -> None:
        table = self.query_one("#ledger", SortableTable)
        table.clear()
        last_month = finance.history[-1].lines if finance.history else {}
        totals = [0, 0, 0, 0]
        for category in Category:
            values = [
                finance.month.get(category.value, 0),
                last_month.get(category.value, 0),
                finance.season.get(category.value, 0),
                finance.last_season.get(category.value, 0),
            ]
            if not any(values):
                continue
            totals = [a + b for a, b in zip(totals, values, strict=True)]
            table.add_row(
                strings.FIN_LINES[category.value], *map(_money, values), key=category.value
            )
        table.resort()
        net = Text(strings.FIN_NET + ": ", style="bold")
        for label, value in zip(strings.FIN_NET_LABELS, totals, strict=True):
            net.append(f"{label} ")
            net.append_text(_money(value))
            net.append("   ")
        self.query_one("#fin_net", Static).update(net)

    def _fill_budgets(self) -> None:
        career = self.career
        team_id = manager.my_team(career).id
        finance = career.finance.teams[team_id]
        rows = (
            (
                Budget.WAGES,
                finance.wage_budget,
                money.wage_bill(career.world, team_id, youth=False),
            ),
            (Budget.TRANSFERS, finance.transfer_budget, finance.transfer_spent),
            (
                Budget.ACADEMY,
                finance.academy_budget,
                money.wage_bill(career.world, team_id, youth=True),
            ),
        )
        table = self.query_one("#budgets", SortableTable)
        table.clear()
        for budget, limit, used in rows:
            left = limit - used
            table.add_row(
                strings.FIN_BUDGET_NAMES[budget.value],
                f"{limit:,}",
                f"{used:,}",
                Text(f"{left:,}", style=INCOME_STYLE if left >= 0 else EXPENSE_STYLE),
                key=budget.value,
            )
        table.resort()

    def _load_bar(self) -> None:
        career = self.career
        team_id = manager.my_team(career).id
        finance = career.finance.teams[team_id]
        minimum = money.budget_minimums(career.finance, career.world, team_id)
        self.query_one(BudgetBar).load(
            pool=money.budget_pool(finance),
            wages=finance.wage_budget,
            academy=finance.academy_budget,
            minimum=(minimum[Budget.WAGES], minimum[Budget.TRANSFERS], minimum[Budget.ACADEMY]),
        )

    def _fill_brands(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        finance = career.finance.teams[team.id]
        rules = career.rules.finance
        state = career.finance
        now = money.absolute_week(world.season, world.week)
        tier = str(self.query_one("#brand_tier", Select).value)
        active = {c.sponsor_id for c in finance.sponsors}
        table = self.query_one("#brands", SortableTable)
        table.clear()
        brands = sorted(
            career.sponsors, key=lambda s: (-TIERS.index(s.tier), -s.base_per_month, s.name)
        )
        for sponsor in brands:
            if tier not in (ANY_TIER, sponsor.tier):
                continue
            if sponsor.id in active:
                status = Text(strings.FIN_BRAND_ACTIVE, style=INCOME_STYLE)
            elif state.request_cooldowns.get(sponsor.id, 0) > now:
                weeks = state.request_cooldowns[sponsor.id] - now
                status = Text(strings.FIN_BRAND_WAIT.format(weeks=weeks), style=EXPENSE_STYLE)
            else:
                status = Text(strings.FIN_BRAND_OPEN)
            table.add_row(
                Text(sponsor.tier, style=f"bold {TIER_COLORS[sponsor.tier]}"),
                sponsor.name,
                str(sponsor.min_reputation),
                f"{money.sponsor_monthly(sponsor, team, rules):,}",
                str(sponsor.duration_months),
                f"{money.request_chance(sponsor, team, rules)}%",
                status,
                key=sponsor.id,
            )
        table.resort()
        self.query_one("#brands_title", Static).update(
            strings.FIN_BRANDS.format(
                used=state.requests_this_month, limit=rules.requests_per_month
            )
        )

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "brand_tier":
            event.stop()
            self._fill_brands()

    def _fill_sponsors(self) -> None:
        career = self.career
        finance = career.finance.teams[manager.my_team(career).id]
        by_id = {s.id: s for s in career.sponsors}
        self.query_one("#sponsor_title", Static).update(
            strings.FIN_SPONSORS.format(
                used=len(finance.sponsors), slots=career.rules.finance.sponsor_slots
            )
        )
        table = self.query_one("#sponsor_table", SortableTable)
        table.clear()
        for contract in finance.sponsors:
            sponsor = by_id[contract.sponsor_id]
            clauses = []
            for clause in sponsor.clauses:
                if clause.kind == "placement" and clause.event:
                    event = career.circuit_rules.event(clause.event).name
                    clauses.append(
                        strings.FIN_CLAUSE_PLACE.format(place=clause.threshold, event=event)
                    )
                else:
                    clauses.append(strings.FIN_CLAUSE_REP.format(rep=clause.threshold))
            table.add_row(
                sponsor.name,
                f"{contract.monthly:,}",
                str(contract.months_left),
                "; ".join(clauses) or "-",
                key=f"{contract.sponsor_id}:{contract.months_left}:{len(table.rows)}",
            )
        table.resort()

    def _fill_offers(self) -> None:
        career = self.career
        state = career.finance
        table = self.query_one("#offers", SortableTable)
        table.clear()
        week_now = money.absolute_week(career.world.season, career.world.week)
        rules = career.rules.finance
        for index, offer in enumerate(state.sponsor_offers):
            table.add_row(
                strings.FIN_OFFER_SPONSOR,
                manager.sponsor_name(career, offer.sponsor_id),
                strings.FIN_OFFER_SPONSOR_DETAIL.format(months=offer.months),
                f"{offer.monthly:,} / month",
                strings.FIN_WEEKS.format(weeks=offer.expires - week_now),
                key=f"sponsor:{index}",
            )
        for index, offer in enumerate(state.shoot_offers):
            player = career.world.players[offer.player_id]
            day = offer.month_value * rules.shoot_day_percent // 100
            campaign = offer.month_value * rules.shoot_campaign_percent // 100
            table.add_row(
                strings.FIN_OFFER_SHOOT,
                manager.sponsor_name(career, offer.sponsor_id),
                strings.FIN_OFFER_SHOOT_DETAIL.format(
                    player=player.handle,
                    fatigue=player.fatigue,
                    day_fatigue=rules.shoot_day_fatigue,
                    campaign_fatigue=rules.shoot_campaign_fatigue,
                    fans=rules.shoot_campaign_fans,
                ),
                f"{day:,} / {campaign:,}",
                strings.FIN_WEEKS.format(weeks=offer.expires - week_now),
                key=f"shoot:{index}",
            )
        table.resort()

    # ------------------------------------------------------------ actions

    def _selected_offer(self) -> tuple[str, int] | None:
        key = self.query_one("#offers", SortableTable).selected_key()
        if key is None:
            return None
        kind, index = key.split(":")
        return kind, int(index)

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
        self.post_message(FinanceMessage(message))

    def _act(self, button: str) -> str:
        career = self.career
        if button == "budget_apply":
            bar = self.query_one(BudgetBar)
            manager.set_budget_split(career, wages=bar.wages, academy=bar.academy)
            return strings.FIN_SPLIT_DONE
        if button == "budget_reset":
            return strings.DONE
        if button == "brand_request":
            sponsor_id = self.query_one("#brands", SortableTable).selected_key()
            if sponsor_id is None:
                raise RuleViolationError(strings.NOTHING_SELECTED)
            name = manager.sponsor_name(career, sponsor_id)
            if manager.request_sponsor(career, sponsor_id):
                return strings.FIN_REQUEST_YES.format(name=name)
            return strings.FIN_REQUEST_NO.format(
                name=name, weeks=career.rules.finance.request_cooldown_weeks
            )
        selected = self._selected_offer()
        if selected is None:
            raise RuleViolationError(strings.NOTHING_SELECTED)
        kind, index = selected
        if kind == "sponsor":
            if button == "offer_decline":
                manager.decline_sponsor(career, index)
                return strings.DONE
            if button != "offer_accept":
                raise RuleViolationError(strings.FIN_NOT_A_SHOOT)
            return strings.FIN_SIGNED.format(name=manager.accept_sponsor(career, index))
        if button == "offer_decline":
            manager.answer_shoot(career, index, None)
            return strings.DONE
        shoot = ShootKind.CAMPAIGN if button == "offer_campaign" else ShootKind.DAY
        value = manager.answer_shoot(career, index, shoot)
        return strings.FIN_SHOOT_DONE.format(value=value)
