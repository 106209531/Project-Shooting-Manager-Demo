# pyright: basic
# Textual widgets are loosely typed generics; strict mode only adds noise for UI code.
"""Play the manager's series: veto, side choice, agents, then each map per round or per half.

Nothing is decided by the AI. The manager makes every choice, or delegates to the head
coach (``d``), who then runs the veto, sides, agents, tactics, and timeouts. The coach's
choices are fast-forwarded on screen one by one, not skipped, so the manager sees what
the coach did with the analyst's report.
"""

from __future__ import annotations

from typing import ClassVar

from textual.app import ComposeResult
from textual.binding import BindingType
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.timer import Timer
from textual.widgets import Button, Footer, Header, RichLog, Select, Static

from tacsim.ai.head_coach import HeadCoachController
from tacsim.ai.manual import BuyPolicy, HalfPlan, ManualController, RoundOrders, UltimatePolicy
from tacsim.ai.match_ai import AiController, choose_lineup
from tacsim.ai.series import SeriesResult, SeriesRunner
from tacsim.career.opponent import OpponentReport, opponent_report
from tacsim.career.season import Career, SeriesTask, coach_rngs
from tacsim.core.ratings import format_rating
from tacsim.core.seeds import rng_for
from tacsim.models.catalog import AttackPlan, BuyStrategy, DefenseSetup, Side
from tacsim.sim.events import MatchEvent
from tacsim.sim.match import MatchRunner
from tacsim.ui import keys, strings
from tacsim.ui.commentary import render_events, render_scoreboard

STANDARD = "auto"  # buy / ultimates by the standard rules
ROUND_MODE = "round"
HALF_MODE = "half"
FAST_FORWARD_SECONDS = 0.35  # between two of the head coach's choices on screen
ROWS = (
    "veto_row",
    "side_row",
    "lineup_box",
    "mode_row",
    "round_row",
    "half_row",
    "coach_play_row",
    "end_row",
)


def _options(values: list[str], *, standard: bool = False) -> list[tuple[str, str]]:
    choices = [(value.replace("_", " ").title(), value) for value in values]
    return ([(strings.STANDARD, STANDARD)] if standard else []) + choices


class SeriesScreen(Screen[SeriesResult]):
    BINDINGS: ClassVar[list[BindingType]] = keys.bindings(keys.SERIES_KEYS)

    def __init__(self, career: Career, task: SeriesTask) -> None:
        super().__init__()
        self.career = career
        self.series_task = task
        manager = career.manager_team_id
        assert manager is not None
        self.manager = manager
        mine = task.a if task.a.id == manager else task.b
        self.mine = mine
        self.opponent = task.b if mine is task.a else task.a
        self._lineup_map: str | None = None
        config = career.content.config
        coaches = dict(task.coaches)
        self.coach_setup = coaches.get(manager) if career.staff.head_coach(manager) else None
        coach = (
            HeadCoachController(mine, config, self.coach_setup)
            if self.coach_setup is not None
            else None
        )
        self.controller = ManualController(AiController(mine, config), coach=coach)
        if self.coach_setup is None:
            coaches.pop(manager, None)
        self.series = SeriesRunner(
            career.content,
            task.a,
            task.b,
            best_of=task.best_of,
            rng=rng_for(career.seed, "series", *task.labels),
            manual={manager: self.controller},
            coaches=coaches,
            coach_rngs=coach_rngs(career.seed, task),
        )
        self.match: MatchRunner | None = None
        self.names = self._names()
        event_id = str(task.labels[1])
        self.event_name = career.circuit_rules.event(event_id).name
        self.report: OpponentReport | None = opponent_report(career, self.opponent.id, task.labels)
        self._logged_steps = 0
        self._fast_forward: Timer | None = None
        self._streak = 0  # rounds lost in a row on the current map

    @property
    def has_coach(self) -> bool:
        return self.coach_setup is not None

    @property
    def delegated(self) -> bool:
        return self.controller.coach_in_charge

    def _names(self) -> dict[str, str]:
        career = self.career
        names = {pid: p.handle for pid, p in career.world.players.items()}
        names.update({tid: t.name for tid, t in career.world.teams.items()})
        names.update({aid: a.name for aid, a in career.content.agents.items()})
        names.update({w.id: w.name for w in career.content.armory.weapons})
        names.update({mid: m.name for mid, m in career.content.maps.items()})
        return names

    # ------------------------------------------------------------ layout

    def compose(self) -> ComposeResult:
        yield Header()
        yield Static(id="title")
        yield Static(id="score")
        yield RichLog(id="log", wrap=True, max_lines=2000)
        with Vertical(id="controls"):
            with Horizontal(id="coach_row"):
                yield Static(id="prompt")
                yield Button("", id="delegate", variant="warning")
            with Horizontal(id="veto_row"):
                yield Select[str]([("-", "-")], id="veto_map", allow_blank=False)
                yield Button(strings.VETO_CONFIRM, id="veto_confirm", variant="primary")
            with Horizontal(id="side_row"):
                yield Select[str](
                    [("Attack", Side.ATTACK.value), ("Defense", Side.DEFENSE.value)],
                    id="side",
                    allow_blank=False,
                )
                yield Button("", id="start_map", variant="primary")
            with Vertical(id="lineup_box"):
                yield Static(id="lineup_heading")
                for index in range(len(self.mine.players)):
                    with Horizontal():
                        yield Static(id=f"lineup_name_{index}", classes="lineup_name")
                        yield Select[str]([("-", "-")], id=f"agent_{index}", allow_blank=False)
                with Horizontal():
                    yield Button(strings.LINEUP_RESET, id="lineup_reset")
                    yield Static(id="expected")
            with Horizontal(id="mode_row"):
                yield Select[str](
                    [(strings.MODE_ROUND, ROUND_MODE), (strings.MODE_HALF, HALF_MODE)],
                    id="mode",
                    value=ROUND_MODE,
                    allow_blank=False,
                )
            with Horizontal(id="round_row"):
                buys = [s.value for s in BuyStrategy if s is not BuyStrategy.PISTOL]
                yield Select[str](
                    _options(buys, standard=True), id="buy", value=STANDARD, allow_blank=False
                )
                yield Select[str](
                    _options([p.value for p in AttackPlan]), id="tactic", allow_blank=False
                )
                yield Select[str](
                    [
                        (strings.STANDARD, STANDARD),
                        (strings.USE_ULTS, "use"),
                        (strings.HOLD_ULTS, "hold"),
                    ],
                    id="ults",
                    value=STANDARD,
                    allow_blank=False,
                )
                yield Button(strings.PLAY_ROUND, id="play_round", variant="primary")
            with Horizontal(id="half_row"):
                yield Select[str](
                    _options([p.value for p in AttackPlan]),
                    id="h_plan",
                    value=AttackPlan.DEFAULT.value,
                    allow_blank=False,
                )
                yield Select[str](
                    _options([s.value for s in DefenseSetup]),
                    id="h_setup",
                    value=DefenseSetup.BALANCED.value,
                    allow_blank=False,
                )
                yield Select[str](
                    [
                        (strings.STANDARD if b is BuyPolicy.AUTO else b.value.title(), b.value)
                        for b in BuyPolicy
                    ],
                    id="h_buy",
                    value=BuyPolicy.AUTO.value,
                    allow_blank=False,
                )
                yield Select[str](
                    [
                        (strings.STANDARD if u is UltimatePolicy.AUTO else u.value.title(), u.value)
                        for u in UltimatePolicy
                    ],
                    id="h_ults",
                    value=UltimatePolicy.AUTO.value,
                    allow_blank=False,
                )
                yield Button(strings.PLAY_HALF, id="play_half", variant="primary")
            with Horizontal(id="coach_play_row"):
                yield Static(strings.COACH_IN_CHARGE, id="coach_note")
                yield Button(strings.PLAY_ROUND, id="c_round", variant="primary")
                yield Button(strings.PLAY_HALF, id="c_half", variant="primary")
            with Horizontal(id="end_row"):
                yield Button("", id="timeout", variant="warning")
                yield Button(strings.SIM_TO_END, id="sim_end")
                yield Button(strings.NEXT_MAP, id="next", variant="success")
        yield Footer()

    def on_mount(self) -> None:
        a, b = self.series_task.a.name, self.series_task.b.name
        title = strings.SERIES_TITLE.format(
            event=self.event_name, a=a, b=b, best_of=self.series_task.best_of
        )
        self.query_one("#title", Static).update(title)
        self._write_report()
        self.series.auto_veto()
        self._log_veto()
        self.refresh_view()

    # ------------------------------------------------------------ report

    def _write_report(self) -> None:
        log = self.query_one("#log", RichLog)
        report = self.report
        if report is None:
            log.write(strings.NO_ANALYST)
            return
        names = self.names
        log.write(
            strings.REPORT_HEADING.format(
                name=report.name,
                tag=report.tag,
                region=report.region,
                rep=report.reputation,
                cp=report.circuit_points,
            )
        )
        log.write(strings.REPORT_BY.format(analyst=report.analyst, power=report.power))
        for player in report.players:
            low, high = player.average
            average = (
                format_rating(low) if low == high else f"{format_rating(low)}-{format_rating(high)}"
            )
            log.write(
                strings.REPORT_PLAYER.format(
                    handle=player.handle,
                    role=player.role,
                    avg=average,
                    agents=", ".join(names.get(a, a) for a in player.agents),
                )
                + strings.REPORT_CONDITION.format(
                    form=player.form, morale=player.morale, fatigue=player.fatigue
                )
            )

        def habits(items: tuple[tuple[str, int], ...]) -> str:
            return ", ".join(f"{k.replace('_', ' ')} {v}%" for k, v in items)

        log.write(strings.REPORT_ATTACK.format(plans=habits(report.attack_plans)))
        log.write(strings.REPORT_DEFENSE.format(setups=habits(report.defense_setups)))
        log.write(
            strings.REPORT_MAPS.format(
                strong=", ".join(names[m] for m in report.strong_maps),
                weak=", ".join(names[m] for m in report.weak_maps),
            )
        )
        log.write(
            strings.REPORT_FORM.format(
                recent=", ".join(report.recent) or strings.REPORT_NO_RESULTS,
                form=report.theirs.form,
                morale=report.theirs.morale,
                fatigue=report.theirs.fatigue,
            )
        )
        log.write(
            strings.REPORT_OURS.format(
                form=report.ours.form, morale=report.ours.morale, fatigue=report.ours.fatigue
            )
        )
        results = ", ".join(
            strings.REPORT_PLACE.format(
                event=self.career.circuit_rules.event(event_id).name, place=place, teams=teams
            )
            for event_id, place, teams in report.placements
        )
        log.write(strings.REPORT_RESULTS.format(results=results or strings.REPORT_NO_RESULTS))

    def action_report(self) -> None:
        self._write_report()

    # ------------------------------------------------------------ agents

    def _comfort_picks(self) -> dict[str, str]:
        """Each player's most familiar agent, in roster order, without repeats."""
        agents = self.career.content.agents
        picks: dict[str, str] = {}
        taken: set[str] = set()
        for player in self.mine.players:
            ranked = sorted(agents, key=lambda a, p=player: (-p.mastery.get(a, 0), a))
            choice = next(a for a in ranked if a not in taken)
            picks[player.id] = choice
            taken.add(choice)
        return picks

    def _fill_lineup(self, map_id: str) -> None:
        if self._lineup_map == map_id:
            return
        self._lineup_map = map_id
        content = self.career.content
        picks = self._comfort_picks()
        self.query_one("#lineup_heading", Static).update(
            strings.LINEUP_HEADING.format(map=self.names[map_id])
        )
        for index, player in enumerate(self.mine.players):
            self.query_one(f"#lineup_name_{index}", Static).update(
                f"{player.handle} ({player.primary_role.value})"
            )
            agents = sorted(
                content.agents.values(),
                key=lambda a, p=player: (-p.mastery.get(a.id, 0), a.name),
            )
            options = [
                (
                    strings.AGENT_OPTION.format(
                        agent=agent.name,
                        role=agent.role.value,
                        mastery=(
                            format_rating(player.mastery[agent.id])
                            if agent.id in player.mastery
                            else "-"
                        ),
                    ),
                    agent.id,
                )
                for agent in agents
            ]
            select = self.query_one(f"#agent_{index}", Select)
            select.set_options(options)
            select.value = picks[player.id]
        expected = self.query_one("#expected", Static)
        if self.report is None:
            expected.update(strings.EXPECTED_UNKNOWN)
            return
        theirs = choose_lineup(self.opponent, content.agents, content.maps[map_id])
        comp = ", ".join(
            f"{p.handle}: {self.names[theirs.agents[p.id]]}" for p in self.opponent.players
        )
        expected.update(strings.EXPECTED_COMP.format(tag=self.opponent.tag, agents=comp))

    def _picks(self) -> dict[str, str]:
        return {
            player.id: self._value(f"agent_{index}")
            for index, player in enumerate(self.mine.players)
        }

    # ------------------------------------------------------------ helpers

    def _show(self, **rows: bool) -> None:
        for row in ROWS:
            self.query_one(f"#{row}").display = rows.get(row, False)

    def _value(self, widget_id: str) -> str:
        return str(self.query_one(f"#{widget_id}", Select).value)

    def _write(self, text: str) -> None:
        self.query_one("#log", RichLog).write(text)

    def _log(self, events: list[MatchEvent]) -> None:
        log = self.query_one("#log", RichLog)
        for line in render_events(events, self.names):
            log.write(line)

    def _log_veto(self) -> None:
        """Write every veto step not written yet."""
        teams = self.career.world.teams
        for step in self.series.steps[self._logged_steps :]:
            if step.action == "decider":
                text = strings.VETO_DECIDER.format(map=self.names[step.map_id])
            elif step.team == self.manager and self.delegated:
                text = strings.COACH_VETO.format(action=step.action, map=self.names[step.map_id])
            else:
                text = strings.VETO_STEP.format(
                    team=teams[step.team].tag, action=step.action, map=self.names[step.map_id]
                )
            self._write(text)
        self._logged_steps = len(self.series.steps)

    def _my_side(self) -> Side:
        assert self.match is not None
        preview = self.match.prepare()
        home = self.series_task.a.id == self.manager
        return preview.home_side if home else preview.home_side.other

    def _update_score(self) -> None:
        series = self.series
        a, b = self.series_task.a, self.series_task.b
        text = ""
        if self.match is not None:
            match = self.match
            text = strings.SCORE_LINE.format(
                map=self.names.get(match.setup.map_id, match.setup.map_id),
                a=a.tag,
                b=b.tag,
                a_score=match.home.score,
                b_score=match.away.score,
                a_maps=series.wins[a.id],
                b_maps=series.wins[b.id],
            )
        self.query_one("#score", Static).update(text)

    def _update_delegate_button(self) -> None:
        button = self.query_one("#delegate", Button)
        button.display = self.has_coach and not self.series.done
        button.label = strings.DELEGATE_ON if self.delegated else strings.DELEGATE_OFF

    # ------------------------------------------------------------ view

    def refresh_view(self) -> None:
        series = self.series
        prompt = self.query_one("#prompt", Static)
        self._update_score()
        self._update_delegate_button()
        if self._fast_forward is not None:
            prompt.update(strings.COACH_WORKING)
            self._show()
            return
        if not series.veto_done:
            turn = series.turn()
            assert turn is not None
            maps = self.query_one("#veto_map", Select)
            maps.set_options([(self.names[m], m) for m in series.remaining])
            maps.value = series.suggestion() if self.has_coach else series.remaining[0]
            text = strings.VETO_YOUR_TURN.format(action=turn[1])
            if self.has_coach:
                text += "  " + strings.COACH_SUGGESTS.format(map=self.names[str(maps.value)])
            prompt.update(text)
            self._show(veto_row=True)
            return
        if self.match is None and not series.done:
            upcoming = series.next_map()
            assert upcoming is not None
            map_id, chooser = upcoming
            index = len(series.maps) + 1
            start = self.query_one("#start_map", Button)
            start.label = strings.START_MAP.format(index=index, map=self.names[map_id])
            self.query_one("#side").display = chooser == self.manager
            played = ", ".join(self.names[m] for m, _ in series.order)
            text = strings.VETO_DONE.format(maps=played)
            if chooser == self.manager:
                text += "  " + strings.SIDE_PROMPT.format(map=self.names[map_id])
            prompt.update(text)
            self._fill_lineup(map_id)
            self._show(side_row=True, lineup_box=True)
            return
        if self.match is not None and not self.match.done:
            side = self._my_side()
            tactic = self.query_one("#tactic", Select)
            current = str(tactic.value)
            if side is Side.ATTACK:
                tactic.set_options(_options([p.value for p in AttackPlan]))
                values = [p.value for p in AttackPlan]
                tactic.value = current if current in values else AttackPlan.DEFAULT.value
            else:
                tactic.set_options(_options([s.value for s in DefenseSetup]))
                values = [s.value for s in DefenseSetup]
                tactic.value = current if current in values else DefenseSetup.BALANCED.value
            me = self.match.team(self.manager)
            left = self.match.timeouts_left(self.manager)
            text = strings.ROUND_PROMPT.format(
                number=self.match.number,
                side=side.value,
                scrip=sum(p.scrip for p in me.players),
            )
            if left and me.timeout_rounds_left == 0 and not self.delegated:
                bonus = self.match.timeout_bonus(self.manager)
                text += "  " + strings.TIMEOUT_HINT.format(bonus=bonus)
            prompt.update(text)
            timeout = self.query_one("#timeout", Button)
            timeout.label = strings.TIMEOUT.format(left=left)
            timeout.disabled = left == 0 or me.timeout_rounds_left > 0
            if self.delegated:
                self._show(coach_play_row=True, end_row=True)
            else:
                mode = self._value("mode")
                self._show(
                    mode_row=True,
                    round_row=mode == ROUND_MODE,
                    half_row=mode == HALF_MODE,
                    end_row=True,
                )
            self.query_one("#next").display = False
            self.query_one("#sim_end").display = True
            self.query_one("#timeout").display = not self.delegated
            return
        # map over (or series over)
        next_button = self.query_one("#next", Button)
        next_button.label = strings.FINISH_SERIES if series.done else strings.NEXT_MAP
        next_button.display = True
        self.query_one("#sim_end").display = False
        self.query_one("#timeout").display = False
        if series.done:
            result = series.result()
            score = f"{result.winner_maps}-{result.loser_maps}"
            won = result.winner == self.manager
            prompt.update((strings.SERIES_WON if won else strings.SERIES_LOST).format(score=score))
        else:
            prompt.update("")
        self._show(end_row=True)

    # ------------------------------------------------------------ head coach

    def _start_fast_forward(self) -> None:
        if self._fast_forward is None and self._before_map():
            self._fast_forward = self.set_interval(FAST_FORWARD_SECONDS, self._coach_step)
            self.refresh_view()

    def _stop_fast_forward(self) -> None:
        if self._fast_forward is not None:
            self._fast_forward.stop()
            self._fast_forward = None

    def _before_map(self) -> bool:
        return self.match is None and not self.series.done

    def _coach_step(self) -> None:
        """One of the head coach's pre-map choices: a veto step, or sides and agents."""
        series = self.series
        if not self.delegated or not self._before_map():
            self._stop_fast_forward()
            self.refresh_view()
            return
        if not series.veto_done:
            series.choose(series.suggestion())
            self._log_veto()
            self.refresh_view()
            return
        upcoming = series.next_map()
        assert upcoming is not None
        map_id, chooser = upcoming
        side = None
        if chooser == self.manager:
            bias = self.career.content.maps[map_id].attacker_bias
            side = Side.ATTACK if bias > 0.5 else Side.DEFENSE
            self._write(strings.COACH_SIDE.format(side=side.value, map=self.names[map_id]))
        lineup = series.suggested_lineup(self.manager, map_id)
        picks = ", ".join(
            f"{p.handle}: {self.names[lineup.agents[p.id]]}" for p in self.mine.players
        )
        self._write(strings.COACH_AGENTS.format(agents=picks))
        self._begin_map(side, dict(lineup.agents))
        self._stop_fast_forward()
        self.refresh_view()

    def _begin_map(self, side: Side | None, picks: dict[str, str]) -> bool:
        series = self.series
        upcoming = series.next_map()
        assert upcoming is not None
        try:
            self.match = series.start_map(side, {self.manager: picks})
        except ValueError as error:
            self.query_one("#prompt", Static).update(strings.LINEUP_INVALID.format(error=error))
            return False
        self._streak = 0
        index = len(series.maps) + 1
        self._write(f"--- {strings.START_MAP.format(index=index, map=self.names[upcoming[0]])}")
        return True

    def _coach_timeout(self) -> None:
        """A delegated head coach calls a timeout after a losing streak."""
        match, setup = self.match, self.coach_setup
        if match is None or setup is None or not self.delegated:
            return
        me = match.team(self.manager)
        if (
            self._streak >= setup.timeout_after()
            and match.timeouts_left(self.manager) > 0
            and me.timeout_rounds_left == 0
        ):
            match.call_timeout(self.manager)
            self._write(strings.COACH_TIMEOUT.format(losses=self._streak))

    # ------------------------------------------------------------ actions

    def _round_orders(self) -> RoundOrders:
        buy = self._value("buy")
        tactic = self._value("tactic")
        ults = self._value("ults")
        side = self._my_side()
        orders = RoundOrders(
            buy=None if buy == STANDARD else BuyStrategy(buy),
            use_ultimates=None if ults == STANDARD else ults == "use",
        )
        if side is Side.ATTACK:
            orders.attack_plan = AttackPlan(tactic)
        else:
            orders.defense_setup = DefenseSetup(tactic)
        return orders

    def _half_plan(self) -> HalfPlan:
        return HalfPlan(
            attack_plan=AttackPlan(self._value("h_plan")),
            defense_setup=DefenseSetup(self._value("h_setup")),
            buy=BuyPolicy(self._value("h_buy")),
            ultimates=UltimatePolicy(self._value("h_ults")),
        )

    def _play(self, *, until: str) -> None:
        """Play one round, the rest of the half, or the rest of the map."""
        match = self.match
        assert match is not None
        if not self.delegated:
            if until == "round":
                self.controller.next_round = self._round_orders()
            else:
                self.controller.half_plan = self._half_plan()
        while True:
            self._coach_timeout()
            self.series.coach_timeouts(match)  # shown by the commentary
            before = match.team(self.manager).score
            events = match.play_round()
            self.controller.next_round = None
            self._streak = 0 if match.team(self.manager).score > before else self._streak + 1
            self._log(events)
            if match.done or until == "round":
                break
            if until == "half" and match.prepare().half_started:
                break
        if match.done:
            result = match.result()
            self.series.finish_map(result)
            log = self.query_one("#log", RichLog)
            for line in render_scoreboard(result, self.names):
                log.write(line)
        self.refresh_view()

    def _in_map(self) -> bool:
        return self.match is not None and not self.match.done

    def action_advance(self) -> None:
        """Space: the main step of whatever phase the series is in."""
        if self._fast_forward is not None:
            return
        if self._in_map():
            if self.delegated:
                self._play(until="round")
            else:
                self._play(until="round" if self._value("mode") == ROUND_MODE else "half")
            return
        series = self.series
        if not series.veto_done:
            self._press("veto_confirm")
        elif self.match is None and not series.done:
            self._press("start_map")
        else:
            self._press("next")

    def _press(self, button_id: str) -> None:
        self.query_one(f"#{button_id}", Button).press()

    def action_play_half(self) -> None:
        if self._in_map():
            self._play(until="half")

    def action_sim_end(self) -> None:
        if self._in_map():
            self._play(until="end")

    def action_timeout(self) -> None:
        if self._in_map() and not self.delegated:
            self._press("timeout")

    def action_delegate(self) -> None:
        if self.has_coach and not self.series.done:
            self._press("delegate")

    def action_toggle_mode(self) -> None:
        if self._in_map() and not self.delegated:
            mode = self.query_one("#mode", Select)
            mode.value = HALF_MODE if mode.value == ROUND_MODE else ROUND_MODE

    def action_help(self) -> None:
        self.app.push_screen(
            keys.HelpScreen(strings.KEY_HELP_TITLE_SERIES, keys.SERIES_KEYS, common=False)
        )

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "mode" and self._in_map():
            self.refresh_view()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        button = event.button.id
        series = self.series
        if button == "delegate":
            self.controller.delegated = not self.controller.delegated
            self._write(strings.DELEGATED if self.delegated else strings.TAKEN_BACK)
            if self.delegated:
                self._start_fast_forward()
            else:
                self._stop_fast_forward()
        elif button == "veto_confirm":
            series.choose(self._value("veto_map"))
            series.auto_veto()
            self._log_veto()
        elif button == "start_map":
            upcoming = series.next_map()
            assert upcoming is not None
            side = Side(self._value("side")) if upcoming[1] == self.manager else None
            if not self._begin_map(side, self._picks()):
                return
        elif button == "lineup_reset":
            self._lineup_map = None
        elif button == "timeout":
            if self._in_map():
                assert self.match is not None
                try:
                    self.match.call_timeout(self.manager)
                except ValueError as error:
                    self.query_one("#prompt", Static).update(str(error))
                    return
        elif button in ("play_round", "c_round"):
            self._play(until="round")
            return
        elif button in ("play_half", "c_half"):
            self._play(until="half")
            return
        elif button == "sim_end":
            self._play(until="end")
            return
        elif button == "next":
            if series.done:
                self._stop_fast_forward()
                self.dismiss(series.result())
                return
            self.match = None
            if self.delegated:
                self._start_fast_forward()
                return
        self.refresh_view()
