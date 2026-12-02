"""A multi-year career, week by week (docs/management.md, docs/competition.md).

Each week: transfer windows, the ZPC events scheduled that week (series spread over the
event's weeks), training, wages, and the season-close steps (contracts, retirement,
youth intake). Events are generators of bracket rounds (``tacsim.competition``), so a
half-finished event can be saved as its seeding plus the outcomes played so far.
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from multiprocessing import Pool
from multiprocessing.pool import Pool as WorkerPool

from tacsim.ai.roster_ai import (
    contract_decisions,
    emergency_fill,
    fee_bids,
    fill_rosters,
    set_lineup,
)
from tacsim.ai.series import SeriesResult, play_series
from tacsim.competition.events import (
    INTERNATIONAL,
    SeasonCircuit,
    qualify,
    regional_seeding,
    rewards,
    run_event,
)
from tacsim.competition.formats import Outcome, Pairing, Stage, StageResult
from tacsim.core.seeds import rng_for
from tacsim.management.contracts import PreContract, eligible_to_play, expire_contracts, pay_wages
from tacsim.management.development import (
    close_period,
    record_map,
    regional_means,
    weekly_condition,
    weekly_development,
)
from tacsim.management.lifecycle import age_up, intake_plan, run_retirements
from tacsim.management.views import team_profile
from tacsim.management.windows import SEASON_CLOSE_WEEK, WindowCalendar
from tacsim.models.catalog import Region
from tacsim.models.circuit import Circuit, EventDef
from tacsim.models.rules import Rules
from tacsim.models.runtime import GameContent, TeamProfile
from tacsim.models.world import PlayerRecord, Stint, WorldState
from tacsim.schema.convert import build_circuit, build_content, build_rules
from tacsim.schema.loader import DataSet
from tacsim.schema.world_state import build_world, player_record_from_dict
from tacsim.worldgen.generator import PlayerFactory, prospect_profile

CONTRACT_DECISION_WEEK = 40
INTAKE_WEEK = 44
WAGE_INTERVAL = 4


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
    potential_changes: list[int] = field(default_factory=list[int])
    champions: dict[str, str] = field(default_factory=dict[str, str])  # event -> champion


# ------------------------------------------------------------------ series tasks


@dataclass(frozen=True, slots=True)
class SeriesTask:
    a: TeamProfile
    b: TeamProfile
    best_of: int
    labels: tuple[str | int, ...]


def play_task(content: GameContent, seed: int, task: SeriesTask) -> SeriesResult:
    rng = rng_for(seed, "series", *task.labels)
    return play_series(content, task.a, task.b, best_of=task.best_of, rng=rng)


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
    pending: list[Pairing] | None = None
    result: StageResult | None = None
    estimated_rounds: int = 0
    stage: Stage | None = None

    def start(self) -> None:
        self.estimated_rounds = self._estimate()
        self.stage = run_event(self.event, self.seeded, self.regions)
        self.pending = next(self.stage)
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
        try:
            self.pending = self.stage.send(outcomes)
        except StopIteration as stop:
            self.pending = None
            self.result = stop.value

    @property
    def done(self) -> bool:
        return self.result is not None


# ------------------------------------------------------------------ career


class Career:
    """Owns the world and the circuit, and advances both one week at a time."""

    def __init__(self, data: DataSet, seed: int, *, workers: int = 1) -> None:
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
        self._profile = prospect_profile(data.rules)
        self._pool: WorkerPool | None = None
        if workers > 1:
            self._pool = Pool(workers, _init_worker, (self.content, seed))
        for team in self.world.teams.values():
            set_lineup(self.world, team, self.rules)

    @property
    def summary(self) -> SeasonSummary:
        return self.summaries[-1]

    def _event_at(self, week: int) -> EventDef | None:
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
        for runner in self.runners:
            if runner.event.id == event.id and runner.stage is None:
                runner.start()

    def _play_round(self, runners: list[EventRunner]) -> None:
        """Play the pending round of each runner (in parallel when a pool exists)."""
        world = self.world
        tasks: list[SeriesTask] = []
        owners: list[tuple[EventRunner, int]] = []
        for runner in runners:
            assert runner.pending is not None
            round_index = len(runner.history)
            for index, pairing in enumerate(runner.pending):
                labels = (world.season, runner.event.id, runner.group, round_index, index)
                tasks.append(
                    SeriesTask(
                        team_profile(world, pairing.a),
                        team_profile(world, pairing.b),
                        pairing.best_of,
                        labels,
                    )
                )
                owners.append((runner, index))
        results: list[SeriesResult]
        if self._pool is not None and len(tasks) > 1:
            results = self._pool.map(_play_task, tasks)
        else:
            results = [play_task(self.content, self.seed, task) for task in tasks]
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

    def _play_event_week(self, event: EventDef, week: int) -> None:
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
            self._play_round(ready)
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
            self.summary.champions[f"{event.id}:{runner.group}"] = order[0]
            reward = rewards(event, order, self.circuit_rules)
            for team_id, points in reward.points.items():
                self.circuit.points[team_id] = self.circuit.points.get(team_id, 0) + points
            for team_id, amount in reward.prize.items():
                world.teams[team_id].funds += amount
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
        self.summary.retirements = len(self.retired_this_season)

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

    # ------------------------------------------------------------ main loop

    def advance_week(self) -> None:
        world, rules = self.world, self.rules
        week = world.week
        window = self.calendar.window_id(world.season, week)
        window_start = window is not None and window.endswith(f"-W{week}")
        if window_start or week == 1:
            rng = rng_for(self.seed, "career", "transfers", world.season, week)
            if window_start:
                bid_rng = rng_for(self.seed, "career", "bids", world.season, week)
                self.summary.transfers += fee_bids(world, self.calendar, bid_rng, rules)
            academy = week in (1, INTAKE_WEEK)
            self.summary.signings += fill_rosters(world, self.calendar, rng, rules, academy=academy)

        event = self._event_at(week)
        if event is not None:
            for team in world.teams.values():
                eligible = sum(eligible_to_play(world.players[p], rules) for p in team.roster)
                if eligible < rules.roster.starters:
                    self.summary.signings += emergency_fill(world, self.calendar, rules)
                    break
            if week == event.first_week:
                self._start_event(event)
            self._play_event_week(event, week)
            if week == event.last_week:
                self._finish_event(event)

        dev_rng = rng_for(self.seed, "career", "development", world.season, week)
        weekly_development(world, dev_rng, rules)
        weekly_condition(world, rules)
        if week % WAGE_INTERVAL == 0:
            pay_wages(world)
        if week == CONTRACT_DECISION_WEEK:
            contract_rng = rng_for(self.seed, "career", "contracts", world.season)
            contract_decisions(world, contract_rng, rules)
        if week == SEASON_CLOSE_WEEK:
            self._season_close()
        if week == INTAKE_WEEK:
            self._youth_intake()
            rng = rng_for(self.seed, "career", "intake_signings", world.season)
            self.summary.signings += fill_rosters(world, self.calendar, rng, rules, academy=True)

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
