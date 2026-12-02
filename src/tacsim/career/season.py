"""A multi-year career, week by week (docs/management.md, docs/competition.md).

M4 scope: the management year is complete (development, potential periods, contracts,
retirement, youth intake, AI rosters). Matches use a **placeholder schedule** during
event weeks: regional pairings, and the top teams by reputation for international
events. The real ZPC brackets and standings replace it in M5.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from multiprocessing import Pool
from multiprocessing.pool import Pool as WorkerPool

from tacsim.ai.quick_match import play_ai_match
from tacsim.ai.roster_ai import contract_decisions, emergency_fill, fill_rosters, set_lineup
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
from tacsim.models.catalog import EventKind, Region
from tacsim.models.rules import Rules
from tacsim.models.runtime import GameContent, TeamProfile
from tacsim.models.world import PlayerRecord, Stint, WorldState
from tacsim.schema.convert import build_content, build_rules
from tacsim.schema.loader import DataSet
from tacsim.schema.world_state import build_world, player_record_from_dict
from tacsim.sim.match import MatchResult
from tacsim.worldgen.generator import PlayerFactory, prospect_profile

CONTRACT_DECISION_WEEK = 40
INTAKE_WEEK = 44
WAGE_INTERVAL = 4


@dataclass(frozen=True, slots=True)
class EventInfo:
    id: str
    kind: EventKind
    teams: int
    last_week: int


@dataclass(slots=True)
class SeasonSummary:
    season: int
    retirements: int = 0
    intake: int = 0
    signings: int = 0
    expired: int = 0
    maps: int = 0
    potential_changes: list[int] = field(default_factory=list[int])


@dataclass(frozen=True, slots=True)
class MatchTask:
    home: TeamProfile
    away: TeamProfile
    labels: tuple[int, int, int]  # season, week, index


def play_task(content: GameContent, seed: int, task: MatchTask) -> MatchResult:
    rng = rng_for(seed, "career", "match", *task.labels)
    maps = sorted(content.maps)
    map_id = maps[rng.randbelow(len(maps))]
    return play_ai_match(content, task.home, task.away, map_id=map_id, rng=rng)


_worker_content: GameContent | None = None
_worker_seed = 0


def _init_worker(content: GameContent, seed: int) -> None:
    global _worker_content, _worker_seed
    _worker_content, _worker_seed = content, seed


def _play_task(task: MatchTask) -> MatchResult:
    assert _worker_content is not None
    return play_task(_worker_content, _worker_seed, task)


class Career:
    """Owns the world and advances it one week at a time."""

    def __init__(
        self, data: DataSet, seed: int, *, maps_per_week: int = 2, workers: int = 1
    ) -> None:
        if data.rules is None or data.tournaments is None or data.names is None:
            raise ValueError("rules.json, tournaments.json, and names/pools.json are required")
        self.seed = seed
        self.maps_per_week = maps_per_week
        self.data = data
        self.content: GameContent = build_content(data)
        self.rules: Rules = build_rules(data.rules)
        self.calendar = WindowCalendar.from_ranges(data.tournaments.transfer_windows)
        self.world: WorldState = build_world(data, seed)
        self.pre_contracts: dict[str, PreContract] = {}
        self.events: dict[int, EventInfo] = {}
        for event in data.tournaments.events:
            info = EventInfo(event.id, event.kind, event.teams, event.weeks[1])
            for week in range(event.weeks[0], event.weeks[1] + 1):
                self.events[week] = info
        self.participants: dict[str, set[str]] = {}
        self.summaries: list[SeasonSummary] = [SeasonSummary(self.world.season)]
        self._profile = prospect_profile(data.rules)
        self.rating_baseline: float = 1.0  # running average match rating (for form)
        self._pool: WorkerPool | None = None
        if workers > 1:
            self._pool = Pool(workers, _init_worker, (self.content, seed))
        for team in self.world.teams.values():
            set_lineup(self.world, team, self.rules)

    @property
    def summary(self) -> SeasonSummary:
        return self.summaries[-1]

    # ------------------------------------------------------------ matches

    def _pairs(self, week: int, info: EventInfo) -> list[tuple[str, str]]:
        world = self.world
        rng = rng_for(self.seed, "career", "pairs", world.season, week)
        if info.kind is EventKind.REGIONAL:
            groups = [
                sorted(team.id for team in world.teams.values() if team.region is region)
                for region in Region
            ]
        else:
            per_region = info.teams // len(Region)
            chosen: list[str] = []
            for region in Region:
                teams = sorted(
                    (team for team in world.teams.values() if team.region is region),
                    key=lambda team: (-team.reputation, team.id),
                )
                chosen += [team.id for team in teams[:per_region]]
            groups = [sorted(chosen)]
        pairs: list[tuple[str, str]] = []
        for group in groups:
            order = list(group)
            rng.shuffle(order)
            pairs += [(order[i], order[i + 1]) for i in range(0, len(order) - 1, 2)]
        return pairs

    def _play_week(self, week: int, info: EventInfo) -> None:
        world, rules = self.world, self.rules
        means = regional_means(world)
        tasks: list[MatchTask] = []
        for home_id, away_id in self._pairs(week, info):
            home, away = team_profile(world, home_id), team_profile(world, away_id)
            for _ in range(self.maps_per_week):
                tasks.append(MatchTask(home, away, (world.season, week, len(tasks))))
        results: list[MatchResult]
        if self._pool is not None:
            results = self._pool.map(_play_task, tasks)
        else:
            results = [play_task(self.content, self.seed, task) for task in tasks]
        total = 0.0
        count = 0
        for result in results:
            for line in result.players:
                total += line.rating
                count += 1
        if count:
            self.rating_baseline = 0.9 * self.rating_baseline + 0.1 * (total / count)
        for result in results:
            for line in result.players:
                player = world.players[line.player_id]
                record_map(
                    player,
                    rating=line.rating,
                    won=line.team_id == result.winner_team,
                    agent_id=line.agent_id,
                    regional_mean=means.get(player.region, 1000),
                    rules=rules,
                    baseline=self.rating_baseline,
                )
                self.participants.setdefault(info.id, set()).add(player.id)
            self.summary.maps += 1

    # ------------------------------------------------------------ season events

    def _close_event(self, info: EventInfo) -> None:
        ids = sorted(self.participants.pop(info.id, set()))
        changes = close_period(
            [self.world.players[pid] for pid in ids], regional_means(self.world), self.rules
        )
        self.summary.potential_changes += list(changes.values())

    def _season_close(self) -> None:
        world, rules = self.world, self.rules
        idle = [p for p in world.active_players() if p.season_maps == 0]
        changes = close_period(idle, regional_means(world), rules)
        self.summary.potential_changes += list(changes.values())
        self.summary.expired = len(
            expire_contracts(world, self.pre_contracts, self.calendar, rules)
        )
        rng = rng_for(self.seed, "retire", world.season)
        retired = run_retirements(world, rng, rules)
        self.summary.retirements = len(retired)
        self._retired_this_season = retired

    def _youth_intake(self) -> None:
        world = self.world
        rng = rng_for(self.seed, "youth", world.season)
        plan = intake_plan(world, getattr(self, "_retired_this_season", []), rng, self.rules)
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
        self.summaries.append(SeasonSummary(world.season))

    # ------------------------------------------------------------ main loop

    def advance_week(self) -> None:
        world, rules = self.world, self.rules
        week = world.week
        window = self.calendar.window_id(world.season, week)
        window_start = window is not None and window.endswith(f"-W{week}")
        if window_start or week == 1:
            rng = rng_for(self.seed, "career", "transfers", world.season, week)
            academy = week in (1, INTAKE_WEEK)
            self.summary.signings += fill_rosters(world, self.calendar, rng, rules, academy=academy)

        info = self.events.get(week)
        if info is not None:
            for team in world.teams.values():
                eligible = sum(eligible_to_play(world.players[p], rules) for p in team.roster)
                if eligible < rules.roster.starters:
                    self.summary.signings += emergency_fill(world, self.calendar, rules)
                    break
            self._play_week(week, info)
            if week == info.last_week:
                self._close_event(info)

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
