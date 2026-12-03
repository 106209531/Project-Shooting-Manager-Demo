# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""The Home page: everything the manager needs to know this week, at a glance.

Next match, recent results, the regional standings, a to-do list, the club's money,
the squad's condition, what is coming up in the next two weeks, and the latest news.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from rich.text import Text
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.widgets import Static

from tacsim.career import manager
from tacsim.career.club import board_status
from tacsim.career.opponent import next_opponent, opponent_report
from tacsim.career.schedule import MATCH_DAY, ItemKind, upcoming, week_items
from tacsim.career.season import Career
from tacsim.core.ratings import format_rating
from tacsim.management import finance as money
from tacsim.management import staff as crew
from tacsim.management.board import mood
from tacsim.models.staff import StaffRole
from tacsim.ui import strings
from tacsim.ui.schedule_view import ITEM_STYLES, describe, item_day, week_start

DAY_FORMAT = "%a %d %b"
STANDINGS_SHOWN = 6
RESULTS_SHOWN = 5
NEWS_SHOWN = 10
TIRED = 50
WORRIED = 50  # board confidence below this puts missed goals on the to-do list
COMING_UP_WEEKS = 2
PANELS = (
    ("home_next", strings.HOME_NEXT_MATCH),
    ("home_results", strings.HOME_RECENT),
    ("home_standings", ""),
    ("home_todo", strings.HOME_TODO),
    ("home_club", strings.HOME_CLUB),
    ("home_condition", strings.HOME_CONDITION),
    ("home_coming", strings.HOME_COMING_UP),
    ("home_news", strings.HOME_NEWS),
)


class HomeView(Vertical):
    """Call ``refresh_view()`` after each week."""

    def __init__(self, career: Career, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.career = career

    def compose(self) -> ComposeResult:
        for row in (PANELS[:3], PANELS[3:6], PANELS[6:]):
            with Horizontal(classes="home_row"):
                for panel_id, title in row:
                    with Vertical(classes="panel"):
                        yield Static(title, id=f"{panel_id}_title", classes="panel-title")
                        yield Static(id=panel_id, classes="panel-body")

    def refresh_view(self) -> None:
        self._next_match()
        self._results()
        self._standings()
        self._todo()
        self._club()
        self._condition()
        self._coming_up()
        news = self.career.world.news[-NEWS_SHOWN:]
        self.query_one("#home_news", Static).update("\n".join(reversed(news)) or "-")

    # ------------------------------------------------------------ panels

    def _next_match(self) -> None:
        career = self.career
        world = career.world
        text = Text()
        opponent = next_opponent(career)
        event = career.event_at(world.week)
        if opponent is not None and event is not None:
            team = world.teams[opponent]
            day = week_start(world.season, world.week)
            match_day = next(
                (
                    item_day(world.season, world.week, item)
                    for item in week_items(career, world.season, world.week)
                    if item.kind is ItemKind.MATCH
                ),
                day,
            )
            text.append(
                strings.HOME_NEXT_LINE.format(
                    event=event.name,
                    name=team.name,
                    tag=team.tag,
                    day=match_day.strftime(DAY_FORMAT),
                )
                + "\n",
                style="bold #f0c040",
            )
            report = opponent_report(career, opponent)
            if report is None:
                text.append(strings.NO_ANALYST, style="dim")
            else:
                text.append(
                    strings.HOME_OPPONENT.format(
                        name=report.name,
                        tag=report.tag,
                        recent=", ".join(report.recent) or "-",
                        form=report.theirs.form,
                        fatigue=report.theirs.fatigue,
                    )
                )
        else:
            later = [e for e in career.circuit_rules.events if e.first_week > world.week]
            if event is not None:
                text.append(strings.HOME_EVENT.format(event=event.name) + "\n")
            if later:
                start = week_start(world.season, later[0].first_week)
                text.append(
                    strings.HOME_NEXT_EVENT.format(
                        event=later[0].name, day=start.strftime(DAY_FORMAT)
                    )
                )
            elif event is None:
                text.append(strings.HOME_NO_OPPONENT)
        self.query_one("#home_next", Static).update(text)

    def _results(self) -> None:
        career = self.career
        world = career.world
        entries = career.match_log[-RESULTS_SHOWN:]
        if not entries:
            self.query_one("#home_results", Static).update(strings.HOME_NO_RESULTS)
            return
        text = Text()
        for entry in reversed(entries):
            day = week_start(entry.season, entry.week) + timedelta(days=MATCH_DAY)
            verdict = strings.SCHED_WIN if entry.won else strings.SCHED_LOSS
            event = career.circuit_rules.event(entry.event_id).name if entry.event_id else ""
            text.append(
                strings.HOME_RESULT_LINE.format(
                    day=day.strftime(DAY_FORMAT),
                    verdict=verdict,
                    score=entry.score,
                    tag=world.teams[entry.opponent].tag,
                    event=event.removeprefix("ZPC "),
                )
                + "\n",
                style="#4ade80" if entry.won else "#f87171",
            )
        self.query_one("#home_results", Static).update(text)

    def _standings(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        self.query_one("#home_standings_title", Static).update(
            strings.HOME_STANDINGS.format(region=team.region.value)
        )
        rivals = sorted(
            (t for t in world.teams.values() if t.region is team.region),
            key=lambda t: (-career.circuit.points.get(t.id, 0), -t.reputation, t.id),
        )
        mine = [t.id for t in rivals].index(team.id)
        shown = list(range(min(STANDINGS_SHOWN, len(rivals))))
        if mine not in shown:
            shown[-1] = mine
        text = Text()
        for index in shown:
            rival = rivals[index]
            line = (
                f"{index + 1:>2}. {rival.name:<24}{career.circuit.points.get(rival.id, 0):>5} CP\n"
            )
            text.append(line, style="bold #f0c040" if rival.id == team.id else "")
        self.query_one("#home_standings", Static).update(text)

    def _todo(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        lines: list[str] = []
        finance = career.finance
        if finance.sponsor_offers:
            lines.append(strings.HOME_TODO_OFFERS.format(count=len(finance.sponsor_offers)))
        if finance.shoot_offers:
            lines.append(strings.HOME_TODO_SHOOTS.format(count=len(finance.shoot_offers)))
        ending = [
            pid
            for pid in [*team.senior, *team.academy]
            if (c := world.players[pid].contract) is not None and c.end_season == world.season
        ]
        if ending:
            lines.append(strings.HOME_TODO_CONTRACTS.format(count=len(ending)))
        for role in StaffRole:
            if not career.staff.in_role(team.id, role):
                lines.append(
                    strings.HOME_TODO_STAFF.format(role=strings.STAFF_ROLES[role.value].lower())
                )
        busy = {m.staff_id for m in career.staff.missions}
        idle = [s for s in career.staff.in_role(team.id, StaffRole.SCOUT) if s.id not in busy]
        if idle:
            lines.append(strings.HOME_TODO_SCOUTS.format(count=len(idle)))
        tired = [
            world.players[pid].handle for pid in team.roster if world.players[pid].fatigue > TIRED
        ]
        if tired:
            lines.append(strings.HOME_TODO_TIRED.format(names=", ".join(tired)))
        for week, item in upcoming(career, 8):
            if item.kind is ItemKind.WINDOW_CLOSE and career.calendar.is_open(
                world.season, world.week
            ):
                day = item_day(world.season, week, item)
                lines.append(strings.HOME_TODO_WINDOW.format(day=day.strftime(DAY_FORMAT)))
                break
        lines.extend(money.warnings(finance, world, team.id, career.rules.finance)[:2])
        missed = [s for s in board_status(career) if not s.on_track]
        if missed and career.board.confidence < WORRIED:
            lines.append(strings.HOME_TODO_BOARD.format(goal=missed[0].text))
        self.query_one("#home_todo", Static).update(
            "\n".join(f"- {line}" for line in lines) if lines else strings.HOME_TODO_NONE
        )

    def _club(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        finance = career.finance.teams[team.id]
        wages = money.wage_bill(world, team.id)
        lines = [
            strings.HOME_BOARD.format(
                confidence=career.board.confidence, mood=mood(career.board.confidence)
            ),
            strings.LEAGUE_LINE.format(
                region=team.region.value,
                rep=career.finance.league_reputation.get(team.region.value, 50),
                subsidy=finance.subsidy,
            ),
            strings.HOME_FUNDS.format(funds=team.funds),
            strings.HOME_WAGES.format(wages=wages),
            strings.HOME_STAFF_BILL.format(bill=crew.staff_bill(career.staff, team.id)),
            strings.HOME_SPONSORS.format(
                count=len(finance.sponsors),
                fans=finance.fans,
                offers=len(career.finance.sponsor_offers) + len(career.finance.shoot_offers),
            ),
        ]
        self.query_one("#home_club", Static).update("\n".join(lines))

    def _condition(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        starters = [world.players[pid] for pid in team.roster]
        count = max(1, len(starters))
        text = Text(
            strings.HOME_CONDITION_LINE.format(
                average=format_rating(sum(p.average for p in starters) // count),
                form=sum(p.form for p in starters) / count,
                morale=sum(p.morale for p in starters) // count,
                fatigue=sum(p.fatigue for p in starters) // count,
            )
            + "\n\n"
        )
        for player in starters:
            style = "#f87171" if player.fatigue > TIRED else ""
            text.append(
                f"{player.handle:<14} form {player.form:+.2f}  morale {player.morale:>3}  "
                f"fatigue {player.fatigue:>3}\n",
                style=style,
            )
        text.append(
            "\n"
            + strings.HOME_SQUAD_LINE.format(
                average=format_rating(sum(p.average for p in starters) // count),
                senior=len(team.senior),
                academy=len(team.academy),
            )
        )
        self.query_one("#home_condition", Static).update(text)

    def _coming_up(self) -> None:
        career = self.career
        world = career.world
        items = upcoming(career, COMING_UP_WEEKS)
        if not items:
            self.query_one("#home_coming", Static).update(strings.HOME_NOTHING_SOON)
            return
        text = Text()
        for week, item in items:
            day = item_day(world.season, week, item)
            text.append(f"{day.strftime(DAY_FORMAT)}  ", style="dim")
            text.append(describe(career, item) + "\n", style=ITEM_STYLES.get(item.kind, ""))
        self.query_one("#home_coming", Static).update(text)
