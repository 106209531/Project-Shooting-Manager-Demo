"""A multi-year career, week by week (docs/management.md, docs/competition.md).

Each week: transfer windows, the ZPC events scheduled that week (series spread over the
event's weeks), training, wages, and the season-close steps (contracts, retirement,
youth intake). Events are generators of bracket rounds (``tacsim.competition``), so a
half-finished event can be saved as its seeding plus the outcomes played so far.
"""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Generator
from dataclasses import dataclass, field
from multiprocessing import Pool
from multiprocessing.pool import Pool as WorkerPool
from typing import Any

from tacsim.ai.head_coach import CoachSetup
from tacsim.ai.roster_ai import (
    contract_decisions,
    emergency_fill,
    fee_bids,
    fill_rosters,
    set_lineup,
)
from tacsim.ai.series import SeriesResult, play_series
from tacsim.career.guide import ASSISTANT, LETTERS, TOPICS
from tacsim.career.inbox import FOLDER_HINTS, SENDERS, classify, subject_of
from tacsim.career.staffing import coach_setup
from tacsim.competition.events import (
    INTERNATIONAL,
    SeasonCircuit,
    qualify,
    regional_seeding,
    rewards,
    run_event,
)
from tacsim.competition.formats import Outcome, Pairing, Stage, StageResult
from tacsim.competition.progress import SeriesLine, last_series, series_lines, still_in
from tacsim.core.rng import Rng
from tacsim.core.seeds import rng_for
from tacsim.events.engine import heal, weekly_events
from tacsim.events.texts import letter
from tacsim.management import board
from tacsim.management import finance as money
from tacsim.management import staff as crew
from tacsim.management.contracts import (
    PreContract,
    available_to_play,
    eligible_to_play,
    expire_contracts,
    pay_wages,
)
from tacsim.management.development import (
    close_period,
    prune_plans,
    record_map,
    regional_means,
    weekly_condition,
    weekly_development,
)
from tacsim.management.lifecycle import age_up, intake_plan, run_retirements
from tacsim.management.views import team_profile
from tacsim.management.windows import SEASON_CLOSE_WEEK, WindowCalendar
from tacsim.models.board import BoardGoal, BoardState, GoalKind
from tacsim.models.catalog import Region
from tacsim.models.circuit import Circuit, EventDef
from tacsim.models.events import RandomEvent
from tacsim.models.finance import Category, FinanceState, SponsorDef
from tacsim.models.inbox import Folder, InboxMessage
from tacsim.models.rules import Rules
from tacsim.models.runtime import GameContent, TeamProfile
from tacsim.models.staff import StaffRole, StaffState
from tacsim.models.world import PlayerRecord, Stint, WorldState
from tacsim.schema.convert import (
    build_circuit,
    build_content,
    build_events,
    build_rules,
    build_sponsors,
)
from tacsim.schema.loader import DataSet
from tacsim.schema.world_state import build_world, player_record_from_dict
from tacsim.worldgen.generator import PlayerFactory, prospect_profile
from tacsim.worldgen.staff import add_free_staff, init_staff

CONTRACT_DECISION_WEEK = 40
CONTRACT_NOTICE_WEEK = 30

#: A week that may pause for the manager's series: yields tasks, receives results.
type WeekSteps = Generator[SeriesTask, SeriesResult, None]
INTAKE_WEEK = 44
WAGE_INTERVAL = 4
FIRST_DAY, MATCH_DAY, LAST_DAY = 0, 5, 6  # days of a career week
INBOX_LIMIT = 400  # oldest messages are dropped beyond this


@dataclass(slots=True)
class SeasonSummary:
    season: int
    retirements: int = 0
    intake: int = 0
    signings: int = 0
    expired: int = 0
    maps: int = 0
    series: int = 0
    transfers: int = 0
    staff_hires: int = 0
    random_events: int = 0
    potential_changes: list[int] = field(default_factory=list[int])
    champions: dict[str, str] = field(default_factory=dict[str, str])  # event -> champion


def goal_text(goal: BoardGoal) -> str:
    if goal.kind is GoalKind.PLACE:
        return f"Finish in the top {goal.target} of your region (Circuit Points)"
    if goal.kind is GoalKind.QUALIFY:
        return "Reach at least one international event"
    return "End the season without debt"


@dataclass(frozen=True, slots=True)
class MatchLog:
    """One of the manager's series, for the schedule and the Home page."""

    season: int
    week: int
    event_id: str
    opponent: str
    won: bool
    score: str  # winner's maps first, e.g. "2-1"


# ------------------------------------------------------------------ series tasks


@dataclass(frozen=True, slots=True)
class SeriesTask:
    a: TeamProfile
    b: TeamProfile
    best_of: int
    labels: tuple[str | int, ...]
    coaches: tuple[tuple[str, CoachSetup], ...] = ()


def play_task(content: GameContent, seed: int, task: SeriesTask) -> SeriesResult:
    rng = rng_for(seed, "series", *task.labels)
    return play_series(
        content,
        task.a,
        task.b,
        best_of=task.best_of,
        rng=rng,
        coaches=dict(task.coaches),
        coach_rngs=coach_rngs(seed, task),
    )


def coach_rngs(seed: int, task: SeriesTask) -> dict[str, Rng]:
    """Each head coach's own random stream for one series."""
    return {team_id: rng_for(seed, "coach", team_id, *task.labels) for team_id, _ in task.coaches}


_worker_content: GameContent | None = None
_worker_seed = 0


def _init_worker(content: GameContent, seed: int) -> None:
    global _worker_content, _worker_seed
    _worker_content, _worker_seed = content, seed


def _play_task(task: SeriesTask) -> SeriesResult:
    assert _worker_content is not None
    return play_task(_worker_content, _worker_seed, task)


# ------------------------------------------------------------------ event runners


def _seed_outcomes(pairings: list[Pairing], seeds: list[str]) -> list[Outcome]:
    """Higher seed wins: used to estimate how many rounds a stage needs."""
    outcomes: list[Outcome] = []
    for pairing in pairings:
        a_first = seeds.index(pairing.a) < seeds.index(pairing.b)
        winner, loser = (pairing.a, pairing.b) if a_first else (pairing.b, pairing.a)
        outcomes.append(Outcome(winner, loser, pairing.best_of // 2 + 1, 0, 0))
    return outcomes


@dataclass(slots=True)
class EventRunner:
    """One running bracket: a regional event in one region, or an international event."""

    event: EventDef
    group: str  # region code, or INTERNATIONAL
    seeded: list[str]
    regions: dict[str, Region]
    history: list[list[Outcome]] = field(default_factory=list[list[Outcome]])
    rounds: list[list[Pairing]] = field(default_factory=list[list[Pairing]])  # played rounds
    pending: list[Pairing] | None = None
    result: StageResult | None = None
    estimated_rounds: int = 0
    stage: Stage | None = None

    def start(self) -> None:
        self.estimated_rounds = self._estimate()
        self.stage = run_event(self.event, self.seeded, self.regions)
        self.pending = next(self.stage)
        self.rounds = []
        for outcomes in list(self.history):  # replay after loading a save
            self.advance(outcomes, record=False)

    def _estimate(self) -> int:
        stage = run_event(self.event, self.seeded, self.regions)
        rounds = 0
        try:
            request = next(stage)
            while True:
                rounds += 1
                request = stage.send(_seed_outcomes(request, self.seeded))
        except StopIteration:
            return rounds

    def advance(self, outcomes: list[Outcome], *, record: bool = True) -> None:
        assert self.stage is not None
        if record:
            self.history.append(outcomes)
        self.rounds.append(list(self.pending or []))
        try:
            self.pending = self.stage.send(outcomes)
        except StopIteration as stop:
            self.pending = None
            self.result = stop.value

    @property
    def done(self) -> bool:
        return self.result is not None

    def lines(self) -> list[SeriesLine]:
        return series_lines(self.rounds, self.history, self.pending)

    def still_in(self, team_id: str) -> bool:
        if self.done:
            return False
        return still_in(self.event, self.seeded, self.regions, self.history, team_id)


# ------------------------------------------------------------------ career


@dataclass(slots=True)
class CareerBudgets:
    """Lets the roster AI check and spend club budgets."""

    finance: FinanceState
    world: WorldState

    def allows(self, team_id: str, *, wage: int, fee: int = 0, youth: bool = False) -> bool:
        return money.can_afford(self.finance, self.world, team_id, wage=wage, fee=fee, youth=youth)

    def spend(self, team_id: str, fee: int) -> None:
        money.spend_transfer(self.finance, team_id, fee)


class Career:
    """Owns the world and the circuit, and advances both one week at a time."""

    def __init__(
        self,
        data: DataSet,
        seed: int,
        *,
        workers: int = 1,
        manager_team_id: str | None = None,
    ) -> None:
        if data.rules is None or data.tournaments is None or data.names is None:
            raise ValueError("rules.json, tournaments.json, and names/pools.json are required")
        self.seed = seed
        self.data = data
        self.content: GameContent = build_content(data)
        self.rules: Rules = build_rules(data.rules)
        self.circuit_rules: Circuit = build_circuit(data.tournaments)
        self.calendar = WindowCalendar.from_ranges(data.tournaments.transfer_windows)
        self.world: WorldState = build_world(data, seed)
        self.pre_contracts: dict[str, PreContract] = {}
        self.circuit = SeasonCircuit(self.world.season)
        self.circuit_history: list[SeasonCircuit] = []
        self.runners: list[EventRunner] = []
        self.participants: dict[str, set[str]] = {}
        self.summaries: list[SeasonSummary] = [SeasonSummary(self.world.season)]
        self.rating_baseline: float = 1.0  # running average match rating (for form)
        self.retired_this_season: list[PlayerRecord] = []
        self.match_log: list[MatchLog] = []
        self.day = 0  # day of the current week, 0 to 6
        self.inbox: list[InboxMessage] = []
        self.next_message_id = 1
        self.hints = True  # first-visit page hints and the guide letters
        self.seen_hints: set[str] = set()
        if manager_team_id is not None and manager_team_id not in self.world.teams:
            raise ValueError(f"unknown team {manager_team_id}")
        self.manager_team_id = manager_team_id
        self.sponsors: tuple[SponsorDef, ...] = build_sponsors(data)
        self.events: tuple[RandomEvent, ...] = build_events(data)
        self.board: BoardState = (
            board.init_board(self.world, manager_team_id, self.rules.board)
            if manager_team_id is not None
            else BoardState(0, 0)
        )
        self.finance: FinanceState = money.init_finance(
            self.world, self.sponsors, self.rules.finance, rng_for(seed, "finance", "init")
        )
        self.staff: StaffState = init_staff(
            self.world, data.names, self.rules.staff, rng_for(seed, "staff", "init")
        )
        if manager_team_id is not None:
            crew.take_snapshot(self.staff, self.world, manager_team_id)
            self._welcome()
        self._profile = prospect_profile(data.rules)
        self._pool: WorkerPool | None = None
        if workers > 1:
            self._pool = Pool(workers, _init_worker, (self.content, seed))
        for team in self.world.teams.values():
            set_lineup(self.world, team, self.rules)

    @property
    def summary(self) -> SeasonSummary:
        return self.summaries[-1]

    @property
    def ai_skip(self) -> frozenset[str]:
        """Teams the roster AI must leave alone (the human manager's team)."""
        return frozenset({self.manager_team_id}) if self.manager_team_id else frozenset()

    @property
    def budgets(self) -> CareerBudgets:
        return CareerBudgets(self.finance, self.world)

    def _welcome(self) -> None:
        """The assistant manager's welcome letters for a new career."""
        topics = {topic: (title, text) for topic, title, text in TOPICS}
        for topic in LETTERS:
            title, text = topics[topic]
            self.news(
                title, folder=Folder.GUIDE, sender=ASSISTANT, subject=title, body=text, stops=False
            )

    def _random_events(self) -> None:
        """Heal last week's injuries, then roll this week's random events."""
        world = self.world
        for player_id in heal(world):
            player = world.players[player_id]
            if player.team_id is not None and self.is_manager(player.team_id):
                self.news(
                    f"{player.handle} is fit again",
                    folder=Folder.CLUB,
                    sender="Medical Team",
                    body=f"{player.handle} has recovered and can play again.",
                )
        rng = rng_for(self.seed, "events", world.season, world.week)
        for outcome in weekly_events(world, self.finance, self.events, rng, self.rules):
            self.summary.random_events += 1
            if not self.is_manager(outcome.team_id):
                continue
            player = world.players[outcome.player_id] if outcome.player_id else None
            weeks = max((e.duration_weeks for e in outcome.event.effects), default=0)
            sender, subject, body = letter(
                outcome.event.text_key,
                player=player.handle if player else "",
                team=world.teams[outcome.team_id].name,
                weeks=weeks,
            )
            self.news(subject, folder=Folder.CLUB, sender=sender, subject=subject, body=body)

    def _cover_absences(self) -> None:
        """Before a match day: AI clubs rest unavailable starters; the manager's team
        swaps them for the best available bench player (with a note)."""
        world, rules = self.world, self.rules
        for team in world.teams.values():
            out = [p for p in team.roster if not available_to_play(world.players[p], rules)]
            if not out:
                continue
            if not self.is_manager(team.id):
                set_lineup(world, team, rules)
                continue
            for player_id in out:
                bench = sorted(
                    (p for p in team.bench if available_to_play(world.players[p], rules)),
                    key=lambda p: (-world.players[p].average, p),
                )
                if not bench:
                    break
                replacement = bench[0]
                team.roster[team.roster.index(player_id)] = replacement
                team.bench[team.bench.index(replacement)] = player_id
                self.news(
                    f"{world.players[replacement].handle} starts for the unavailable "
                    f"{world.players[player_id].handle}",
                    folder=Folder.CLUB,
                    sender="Head Coach",
                )

    def coach_for(
        self, team_id: str, opponent: TeamProfile, labels: tuple[str | int, ...]
    ) -> CoachSetup:
        """The team's head coach for a series, briefed by its analyst."""
        return coach_setup(
            self.staff, team_id, opponent, self.rules.staff, seed=self.seed, labels=labels
        )

    def news(
        self,
        text: str,
        *,
        folder: Folder | None = None,
        sender: str | None = None,
        subject: str | None = None,
        body: str | None = None,
        stops: bool = True,
    ) -> InboxMessage:
        """Record news for the manager: a line in the world's news and an inbox message."""
        world = self.world
        world.news.append(f"{world.season} W{world.week:02d}: {text}")
        chosen = folder or classify(text)
        message = InboxMessage(
            id=self.next_message_id,
            season=world.season,
            week=world.week,
            day=self.day,
            folder=chosen,
            sender=sender or SENDERS[chosen],
            subject=subject or subject_of(text),
            body=body or f"{text}\n\n{FOLDER_HINTS[chosen]}",
            stops=stops,
        )
        self.next_message_id += 1
        self.inbox.append(message)
        if len(self.inbox) > INBOX_LIMIT:
            del self.inbox[: len(self.inbox) - INBOX_LIMIT]
        return message

    def is_manager(self, team_id: str) -> bool:
        return team_id == self.manager_team_id

    def runner_for(self, event_id: str, team_id: str) -> EventRunner | None:
        """The running bracket of ``event_id`` that ``team_id`` is part of."""
        for runner in self.runners:
            if runner.event.id == event_id and team_id in runner.seeded:
                return runner
        return None

    def event_at(self, week: int) -> EventDef | None:
        for event in self.circuit_rules.events:
            if event.first_week <= week <= event.last_week:
                return event
        return None

    def _regions(self) -> dict[str, Region]:
        return {team.id: team.region for team in self.world.teams.values()}

    # ------------------------------------------------------------ events

    def _start_event(self, event: EventDef) -> None:
        world, circuit = self.world, self.circuit
        reputation = {team.id: team.reputation for team in world.teams.values()}
        regions = self._regions()
        by_region = {
            region: sorted(t.id for t in world.teams.values() if t.region is region)
            for region in Region
        }
        if event.regional:
            for region in Region:
                use_previous = event.id == self.circuit_rules.events[0].id
                seeded = regional_seeding(
                    by_region[region], circuit, reputation, use_previous=use_previous
                )
                self.runners.append(EventRunner(event, region.value, seeded, regions))
        else:
            seeded = qualify(event, circuit, by_region, reputation)
            self.runners.append(EventRunner(event, INTERNATIONAL, seeded, regions))
            money.international_trip(self.finance, world, seeded, event.id, self.rules.finance)
            if self.manager_team_id in seeded:
                self.news(f"Qualified for {event.name}: travel paid, event collection on sale")
                board.qualified(self.board, self.rules.board)
        for runner in self.runners:
            if runner.event.id == event.id and runner.stage is None:
                runner.start()

    def _play_round(self, runners: list[EventRunner]) -> WeekSteps:
        """Play the pending round of each runner (in parallel when a pool exists).

        The manager's own series are yielded so the caller can play them.
        """
        world = self.world
        tasks: list[SeriesTask] = []
        owners: list[tuple[EventRunner, int]] = []
        for runner in runners:
            assert runner.pending is not None
            round_index = len(runner.history)
            for index, pairing in enumerate(runner.pending):
                labels = (world.season, runner.event.id, runner.group, round_index, index)
                a, b = team_profile(world, pairing.a), team_profile(world, pairing.b)
                tasks.append(
                    SeriesTask(
                        a,
                        b,
                        pairing.best_of,
                        labels,
                        (
                            (a.id, self.coach_for(a.id, b, labels)),
                            (b.id, self.coach_for(b.id, a, labels)),
                        ),
                    )
                )
                owners.append((runner, index))
        manual = [
            i
            for i, task in enumerate(tasks)
            if self.is_manager(task.a.id) or self.is_manager(task.b.id)
        ]
        auto = [i for i in range(len(tasks)) if i not in manual]
        auto_tasks = [tasks[i] for i in auto]
        auto_results: list[SeriesResult]
        if self._pool is not None and len(auto_tasks) > 1:
            auto_results = self._pool.map(_play_task, auto_tasks)
        else:
            auto_results = [play_task(self.content, self.seed, task) for task in auto_tasks]
        by_index = dict(zip(auto, auto_results, strict=True))
        for i in manual:
            by_index[i] = yield tasks[i]
        results = [by_index[i] for i in range(len(tasks))]
        for result in results:
            if self.manager_team_id in (result.a, result.b):
                won = result.winner == self.manager_team_id
                opponent = result.loser if won else result.winner
                score = f"{result.winner_maps}-{result.loser_maps}"
                verdict = "won" if won else "lost"
                rival = self.world.teams[opponent].name
                event_name = runners[0].event.name if runners else ""
                maps = "\n".join(
                    f"  Map {index}: {self.content.maps[m.map_id].name} "
                    f"{m.home_score}-{m.away_score}"
                    for index, m in enumerate(result.maps, start=1)
                )
                self.news(
                    f"{event_name}: {verdict} {score} vs {rival}",
                    folder=Folder.MATCHES,
                    subject=f"{'Win' if won else 'Loss'} {score} vs {rival}",
                    body=(
                        f"{event_name}: your team {verdict} {score} against {rival}.\n\n"
                        f"{maps}\n\n{FOLDER_HINTS[Folder.MATCHES]}"
                    ),
                    stops=False,
                )
                self.match_log.append(
                    MatchLog(
                        self.world.season,
                        self.world.week,
                        runners[0].event.id if runners else "",
                        opponent,
                        won,
                        score,
                    )
                )
        self._record_series(results, runners[0].event.id if runners else "")
        outcomes: dict[int, list[Outcome]] = {}
        for (runner, _), result in zip(owners, results, strict=True):
            outcomes.setdefault(id(runner), []).append(
                Outcome(
                    result.winner,
                    result.loser,
                    result.winner_maps,
                    result.loser_maps,
                    result.round_diff,
                )
            )
        for runner in runners:
            runner.advance(outcomes.get(id(runner), []))

    def _record_series(self, results: list[SeriesResult], event_id: str) -> None:
        world, rules = self.world, self.rules
        means = regional_means(world)
        total = 0.0
        count = 0
        for series in results:
            for match in series.maps:
                for line in match.players:
                    total += line.rating
                    count += 1
        if count:
            self.rating_baseline = 0.9 * self.rating_baseline + 0.1 * (total / count)
        regional = bool(event_id) and self.circuit_rules.event(event_id).regional
        for index, series in enumerate(results):
            money.series_fans(self.finance, series.winner, series.loser, rules.finance)
            if regional:  # the takings are split equally between both teams
                ticket_rng = rng_for(
                    self.seed, "finance", "tickets", world.season, world.week, event_id, index
                )
                sale = money.match_tickets(
                    self.finance, world, series.a, series.b, rng=ticket_rng, rules=rules.finance
                )
                if self.is_manager(series.a) or self.is_manager(series.b):
                    self.news(
                        f"Attendance {sale.attendance:,} at {sale.price / 100:.2f} a ticket: "
                        f"{sale.gross:,} in ticket sales, {sale.share:,} to each team"
                    )
        for series in results:
            self.summary.series += 1
            for match in series.maps:
                self.summary.maps += 1
                for line in match.players:
                    player = world.players[line.player_id]
                    record_map(
                        player,
                        rating=line.rating,
                        won=line.team_id == match.winner_team,
                        agent_id=line.agent_id,
                        regional_mean=means.get(player.region, 1000),
                        rules=rules,
                        baseline=self.rating_baseline,
                    )
                    self.participants.setdefault(event_id, set()).add(player.id)

    def _play_event_week(self, event: EventDef, week: int) -> WeekSteps:
        runners = [r for r in self.runners if r.event.id == event.id and not r.done]
        weeks_left = event.last_week - week + 1
        quotas = {
            id(r): (
                10_000
                if weeks_left == 1
                else max(1, math.ceil((r.estimated_rounds - len(r.history)) / weeks_left))
            )
            for r in runners
        }
        while True:
            ready = [r for r in runners if not r.done and quotas[id(r)] > 0]
            if not ready:
                break
            yield from self._play_round(ready)
            for runner in ready:
                quotas[id(runner)] -= 1

    def _finish_event(self, event: EventDef) -> None:
        world = self.world
        runners = [r for r in self.runners if r.event.id == event.id]
        placements = self.circuit.placements.setdefault(event.id, {})
        for runner in runners:
            assert runner.result is not None
            order = runner.result.order
            placements[runner.group] = order
            exits = self.circuit.exits.setdefault(event.id, {})
            for team_id in order:
                last = last_series(runner.rounds, runner.history, team_id)
                if last is not None:
                    exits[team_id] = last
            if self.manager_team_id in order:
                place = order.index(self.manager_team_id) + 1
                self.news(f"{event.name} finished: you placed {place} of {len(order)}")
                self._board_event(event, order, place)
            self.summary.champions[f"{event.id}:{runner.group}"] = order[0]
            reward = rewards(event, order, self.circuit_rules)
            for team_id, points in reward.points.items():
                self.circuit.points[team_id] = self.circuit.points.get(team_id, 0) + points
            for team_id, amount in reward.prize.items():
                world.teams[team_id].funds += amount
                money.note(self.finance.teams[team_id], Category.PRIZES, amount)
            money.placement_fans(
                self.finance, order, international=not event.regional, rules=self.rules.finance
            )
            by_id = {sponsor.id: sponsor for sponsor in self.sponsors}
            bonuses = money.placement_bonuses(
                self.finance,
                world,
                sponsors=by_id,
                event_id=event.id,
                order=order,
                rules=self.rules.finance,
            )
            if not event.regional:
                regions = {t.id: t.region.value for t in world.teams.values()}
                changes = money.update_league_reputation(
                    self.finance, regions, order, self.rules.finance
                )
                if self.manager_team_id is not None:
                    own = world.teams[self.manager_team_id].region.value
                    if changes.get(own):
                        level = self.finance.league_reputation[own]
                        self.news(
                            f"{event.name}: {own} league reputation {changes[own]:+d} (now {level})"
                        )
            if self.manager_team_id in bonuses:
                amount = bonuses[self.manager_team_id]
                self.news(f"Sponsor bonus for your {event.name} result: {amount:,}")
            limits = self.circuit_rules.reputation
            for team_id, change in reward.reputation.items():
                team = world.teams[team_id]
                team.reputation = max(limits.minimum, min(limits.maximum, team.reputation + change))
        self.runners = [r for r in self.runners if r.event.id != event.id]
        ids = sorted(self.participants.pop(event.id, set()))
        changes = close_period(
            [world.players[pid] for pid in ids], regional_means(world), self.rules
        )
        self.summary.potential_changes += list(changes.values())

    # ------------------------------------------------------------ season steps

    def _contract_notice(self) -> None:
        world = self.world
        assert self.manager_team_id is not None
        team = world.teams[self.manager_team_id]
        for player_id in sorted([*team.senior, *team.academy]):
            contract = world.players[player_id].contract
            if contract is not None and contract.end_season == world.season:
                handle = world.players[player_id].handle
                self.news(f"{handle}'s contract ends at season close (week 41): renew or let go")

    def _season_close(self) -> None:
        world, rules = self.world, self.rules
        idle = [p for p in world.active_players() if p.season_maps == 0]
        changes = close_period(idle, regional_means(world), rules)
        self.summary.potential_changes += list(changes.values())
        self.summary.expired = len(
            expire_contracts(world, self.pre_contracts, self.calendar, rules)
        )
        rng = rng_for(self.seed, "retire", world.season)
        self.retired_this_season = run_retirements(world, rng, rules)
        for player in self.retired_this_season:
            if any(s.team_id == self.manager_team_id for s in player.history[-1:]):
                self.news(f"{player.handle} has retired")
        self.summary.retirements = len(self.retired_this_season)
        self._board_review()

    # ------------------------------------------------------------ board

    def standings(self, team_id: str) -> int:
        """The team's place in its region by Circuit Points (reputation breaks ties)."""
        team = self.world.teams[team_id]
        rivals = sorted(
            (t for t in self.world.teams.values() if t.region is team.region),
            key=lambda t: (-self.circuit.points.get(t.id, 0), -t.reputation, t.id),
        )
        return [t.id for t in rivals].index(team_id) + 1

    def _board_event(self, event: EventDef, order: list[str], place: int) -> None:
        if self.manager_team_id is None:
            return
        expected = (
            board.reputation_rank(self.world, self.manager_team_id)
            if event.regional
            else (len(order) + 1) // 2
        )
        change = board.event_result(
            self.board,
            place=place,
            expected=expected,
            champion=place == 1,
            rules=self.rules.board,
        )
        if change:
            verdict = "pleased" if change > 0 else "disappointed"
            self.news(
                f"The board is {verdict} with {event.name}",
                folder=Folder.CLUB,
                sender="Club Board",
                body=(
                    f"You placed {place} of {len(order)} in {event.name}; the board expected "
                    f"about {expected}. Board confidence: {self.board.confidence} "
                    f"({board.mood(self.board.confidence)})."
                ),
            )
        self._board_emergency()

    def _board_emergency(self) -> None:
        if (
            self.manager_team_id is not None
            and not self.board.fired
            and self.board.confidence < self.rules.board.emergency_threshold
        ):
            self._dismiss("The board has lost all confidence in you.")

    def _board_month(self) -> None:
        if self.manager_team_id is None or self.board.fired:
            return
        funds = self.world.teams[self.manager_team_id].funds
        if board.month_check(self.board, funds, self.rules.board):
            reason = (
                "The club cannot pay its debts."
                if funds < self.rules.board.bankrupt_limit
                else "The board has lost all confidence in you."
            )
            self._dismiss(reason)

    def _board_review(self) -> None:
        team_id = self.manager_team_id
        if team_id is None or self.board.fired:
            return
        review = board.season_review(
            self.board,
            season=self.world.season,
            team_id=team_id,
            place=self.standings(team_id),
            funds=self.world.teams[team_id].funds,
            rules=self.rules.board,
        )
        lines = [f"{'Met' if goal.met else 'Missed'}: {goal_text(goal)}" for goal in review.goals]
        self.news(
            f"Season review: board confidence {review.confidence_after}",
            folder=Folder.CLUB,
            sender="Club Board",
            subject=f"Season review {review.season}",
            body=(
                "\n".join(lines) + f"\n\nBoard confidence: {review.confidence_before} -> "
                f"{review.confidence_after} ({board.mood(review.confidence_after)})."
            ),
        )
        if review.fired:
            self._dismiss("You missed too many of this season's goals.")

    def _dismiss(self, reason: str) -> None:
        team_id = self.manager_team_id
        assert team_id is not None
        world = self.world
        standings = {t: self.standings(t) for t in world.teams}
        rng = rng_for(self.seed, "board", "offers", world.season, world.week)
        offers = board.dismiss(
            self.board, world, team_id, standings, rng=rng, rules=self.rules.board
        )
        names = ", ".join(world.teams[t].name for t in offers)
        self.news(
            f"You have been dismissed by {world.teams[team_id].name}",
            folder=Folder.CLUB,
            sender="Club Board",
            body=(
                f"{reason} Your contract with {world.teams[team_id].name} ends today.\n\n"
                f"Clubs that want to talk to you: {names}. Choose one to continue."
            ),
        )

    def accept_job(self, team_id: str) -> None:
        """Take over a club that offered the dismissed manager a job."""
        board.take_job(self.board, self.world, team_id, self.rules.board)
        self.manager_team_id = team_id
        crew.take_snapshot(self.staff, self.world, team_id)
        self.news(
            f"Welcome to {self.world.teams[team_id].name}",
            folder=Folder.CLUB,
            sender="Club Board",
            body=(
                "The board looks forward to working with you. This season's goals:\n"
                + "\n".join(goal_text(goal) for goal in self.board.goals)
            ),
        )

    def _youth_intake(self) -> None:
        world = self.world
        rng = rng_for(self.seed, "youth", world.season)
        plan = intake_plan(world, self.retired_this_season, rng, self.rules)
        assert self.data.names is not None
        factory = PlayerFactory(
            self.seed,
            self.data.names,
            self.data.agents,
            used_handles=[player.handle for player in world.players.values()],
            next_player=world.next_player_number,
        )
        for region in Region:
            for _ in range(plan[region]):
                record = player_record_from_dict(factory.make_prospect(rng, region, self._profile))
                world.players[record.id] = record
                self.summary.intake += 1
        world.next_player_number = factory.next_player

    def _new_season(self) -> None:
        world = self.world
        world.season += 1
        world.week = 1
        age_up(world)
        for member in crew.age_staff(self.staff, self.rules.staff):
            if member.team_id is not None and self.is_manager(member.team_id):
                self.news(f"{member.name} has retired from your staff")
        assert self.data.names is not None
        add_free_staff(
            self.staff,
            self.data.names,
            self.rules.staff,
            rng_for(self.seed, "staff", world.season),
            self.rules.staff.yearly_newcomers,
        )
        for player in world.active_players():
            contract = player.contract
            if contract is not None and not any(
                stint.season == world.season and stint.team_id == contract.team_id
                for stint in player.history
            ):
                player.history.append(Stint(world.season, contract.team_id, player.age))
        self.circuit_history.append(self.circuit)
        self.circuit = SeasonCircuit(world.season, previous_points=dict(self.circuit.points))
        self.summaries.append(SeasonSummary(world.season))
        money.new_season(self.finance, world, self.rules.finance)
        if self.manager_team_id is not None and not self.board.fired:
            board.new_season(self.board, world, self.manager_team_id, self.rules.board)
            change = board.adjust_budget(
                self.finance.teams[self.manager_team_id], self.board.confidence, self.rules.board
            )
            goals = "\n".join(goal_text(goal) for goal in self.board.goals)
            budget = (
                f"\n\nThe board {'added' if change > 0 else 'cut'} {abs(change):,} "
                f"{'to' if change > 0 else 'from'} the transfer budget."
                if change
                else ""
            )
            self.news(
                f"Board goals for {world.season}",
                folder=Folder.CLUB,
                sender="Club Board",
                body=f"This season the board expects:\n{goals}{budget}",
            )

    # ------------------------------------------------------------ main loop

    def advance_week(self) -> None:
        """Play one week; the manager's series (if any) are played by the AI. A dismissed
        manager (headless) takes the first offer."""
        if self.board.fired and self.board.offers:
            self.accept_job(self.board.offers[0])
        steps = self.week_steps()
        try:
            task = next(steps)
            while True:
                task = steps.send(play_task(self.content, self.seed, task))
        except StopIteration:
            return

    def week_steps(self) -> WeekSteps:
        """One week as a generator: yields each of the manager's series to be played.

        The same three parts run on the days of the week with ``day_steps``.
        """
        self._week_open()
        yield from self._week_matches()
        self._week_close()
        self.day = 0

    def day_steps(self) -> WeekSteps:
        """Play today and move to tomorrow (docs/management.md section 9).

        The first day of a week opens it (transfers, subsidy, event start), the match day
        plays the week's series (the manager's are yielded), and the last day closes it
        (training, wages, contracts) and moves to the next week.
        """
        if self.day == FIRST_DAY:
            self._week_open()
        elif self.day == MATCH_DAY:
            yield from self._week_matches()
        elif self.day == LAST_DAY:
            self._week_close()
            self.day = 0
            return
        self.day += 1

    def advance_day(self) -> None:
        """One day; the manager's series (if any) are played by their head coach. A
        dismissed manager (headless) takes the first offer."""
        if self.board.fired and self.board.offers:
            self.accept_job(self.board.offers[0])
        steps = self.day_steps()
        try:
            task = next(steps)
            while True:
                task = steps.send(play_task(self.content, self.seed, task))
        except StopIteration:
            return

    def has_match_today(self) -> bool:
        """Whether today is match day and the manager's team is still in this week's event."""
        if self.day != MATCH_DAY or self.manager_team_id is None:
            return False
        event = self.event_at(self.world.week)
        if event is None:
            return False
        runner = self.runner_for(event.id, self.manager_team_id)
        return runner is not None and runner.still_in(self.manager_team_id)

    def _week_open(self) -> None:
        world, rules = self.world, self.rules
        week = world.week
        window = self.calendar.window_id(world.season, week)
        window_start = window is not None and window.endswith(f"-W{week}")
        if window_start or week == 1:
            rng = rng_for(self.seed, "career", "transfers", world.season, week)
            if window_start:
                bid_rng = rng_for(self.seed, "career", "bids", world.season, week)
                self.summary.transfers += fee_bids(
                    world, self.calendar, bid_rng, rules, skip=self.ai_skip, budgets=self.budgets
                )
            academy = week in (1, INTAKE_WEEK)
            self.summary.signings += fill_rosters(
                world,
                self.calendar,
                rng,
                rules,
                academy=academy,
                skip=self.ai_skip,
                budgets=self.budgets,
            )

        if week == 1:
            hired = crew.ai_fill_staff(self.staff, world, rules.staff, skip=self.ai_skip)
            rich = [
                t
                for t in sorted(world.teams)
                if t not in self.ai_skip and money.is_rich(world, world.teams[t], rules.finance)
            ]
            hired += crew.ai_upgrade_staff(self.staff, self.finance, world, rules.staff, rich=rich)
            self.summary.staff_hires += hired
            money.pay_league_subsidies(self.finance, world, rules.finance)
            if self.manager_team_id is not None:
                own = world.teams[self.manager_team_id]
                paid = self.finance.teams[own.id].subsidy
                level = self.finance.league_reputation[own.region.value]
                self.news(
                    f"{own.region.value} league subsidy received: {paid:,} "
                    f"(league reputation {level})"
                )

        event = self.event_at(week)
        if event is not None and week == event.first_week:
            self._start_event(event)

    def _week_matches(self) -> WeekSteps:
        world, rules = self.world, self.rules
        week = world.week
        event = self.event_at(week)
        if event is not None:
            self._cover_absences()
            for team in world.teams.values():
                eligible = sum(eligible_to_play(world.players[p], rules) for p in team.roster)
                if eligible < rules.roster.starters:
                    if self.is_manager(team.id):
                        self.news("Fewer than 5 eligible starters: emergency signing made for you")
                    self.summary.signings += emergency_fill(world, self.calendar, rules)
                    break
            yield from self._play_event_week(event, week)
            if week == event.last_week:
                self._finish_event(event)

    def _week_close(self) -> None:
        world, rules = self.world, self.rules
        week = world.week
        self._random_events()
        dev_rng = rng_for(self.seed, "career", "development", world.season, week)
        prune_plans(world)
        weekly_development(world, dev_rng, rules, crew.all_coaching(self.staff, world, rules.staff))
        scout_rng = rng_for(self.seed, "scouting", world.season, week)
        for report in crew.advance_missions(self.staff, world, scout_rng, rules.staff):
            scout = self.staff.members[report.staff_id]
            player = world.players[report.player_id]
            self.news(
                f"Scout {scout.name} reported on {player.handle} (ability "
                f"{report.knowledge.ability}%, potential {report.knowledge.potential}% known)",
                folder=Folder.SCOUTING,
                sender=scout.name,
                subject=f"Scouting report: {player.handle}",
                body=(
                    f"I have watched {player.handle} ({player.primary_role.value}, "
                    f"age {player.age}).\n\nAbility: {report.knowledge.ability}% known\n"
                    f"Potential: {report.knowledge.potential}% known\n\n"
                    "Their rating ranges are narrower now on the Transfers page."
                ),
            )
        weekly_condition(world, rules)
        money.weekly_streams(self.finance, world, rules.training)  # in the monthly ledger
        if week % WAGE_INTERVAL == 0:
            wages = {team_id: money.wage_bill(world, team_id) for team_id in world.teams}
            pay_wages(world)
            crew.pay_staff(self.staff, self.finance, world)
            if self.manager_team_id is not None:
                label = f"{world.season} W{max(1, week - WAGE_INTERVAL + 1):02d}-W{week:02d}"
                crew.close_development_month(self.staff, world, self.manager_team_id, label)
                coaches = self.staff.in_role(self.manager_team_id, StaffRole.COACH)
                if coaches:
                    up = sorted(self.staff.report, key=lambda line: -line.average)
                    improved = [line for line in up if line.average > 0]
                    declined = [line for line in reversed(up) if line.average < 0]

                    def names(lines: list[Any]) -> str:
                        return (
                            ", ".join(
                                f"{world.players[line.player_id].handle} {line.average / 100:+.2f}"
                                for line in lines[:3]
                            )
                            or "nobody"
                        )

                    self.news(
                        f"Coaches' report: {len(improved)} players improved, "
                        f"{len(declined)} declined (Development)",
                        folder=Folder.DEVELOPMENT,
                        sender=coaches[0].name,
                        subject=f"Monthly development report ({label})",
                        body=(
                            f"Our report for {label}.\n\n"
                            f"Improved: {len(improved)} (best: {names(improved)})\n"
                            f"Declined: {len(declined)} (most: {names(declined)})\n\n"
                            "The full report is on the Development page."
                        ),
                    )
            report = money.close_month(
                self.finance,
                world,
                self.sponsors,
                rules.finance,
                rng_for(self.seed, "finance", world.season, week),
                self.manager_team_id,
                wages,
            )
            for line in report.news:
                self.news(line)
            self._board_month()
        if week == CONTRACT_DECISION_WEEK:
            contract_rng = rng_for(self.seed, "career", "contracts", world.season)
            contract_decisions(world, contract_rng, rules, skip=self.ai_skip, budgets=self.budgets)
        if week == CONTRACT_NOTICE_WEEK and self.manager_team_id:
            self._contract_notice()
        if week == SEASON_CLOSE_WEEK:
            self._season_close()
        if week == INTAKE_WEEK:
            self._youth_intake()
            rng = rng_for(self.seed, "career", "intake_signings", world.season)
            self.summary.signings += fill_rosters(
                world,
                self.calendar,
                rng,
                rules,
                academy=True,
                skip=self.ai_skip,
                budgets=self.budgets,
            )

        if week >= 52:
            self._new_season()
        else:
            world.week += 1

    def close(self) -> None:
        if self._pool is not None:
            self._pool.close()
            self._pool.join()
            self._pool = None

    def run_seasons(self, seasons: int) -> list[SeasonSummary]:
        target = self.world.season + seasons
        while self.world.season < target:
            self.advance_week()
        return self.summaries[:-1] if self.world.week == 1 else self.summaries


def pool_by_region(world: WorldState) -> dict[str, int]:
    counts = Counter(player.region.value for player in world.active_players())
    return {region.value: counts[region.value] for region in Region}


def starter_means(world: WorldState) -> dict[str, float]:
    return {region.value: value / 100 for region, value in regional_means(world).items()}


def prospects(world: WorldState) -> list[PlayerRecord]:
    return [p for p in world.active_players() if p.age < 18]
