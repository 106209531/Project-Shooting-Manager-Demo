"""One map: halves, side swaps, economy, overtime (formulas.md sections 2 and 4)."""

from __future__ import annotations

from dataclasses import dataclass

from tacsim.core.ratings import RATING_MAX
from tacsim.core.rng import Rng
from tacsim.models.catalog import AttackPlan, DefenseSetup, Side
from tacsim.models.runtime import GameContent, Lineup
from tacsim.sim.controller import RoundView, TeamController
from tacsim.sim.economy import buy, pay_round
from tacsim.sim.events import (
    HalfStarted,
    MatchEnded,
    MatchEvent,
    RoundEnded,
    RoundEndReason,
    RoundStarted,
    TimeoutCalled,
)
from tacsim.sim.round import RoundSetup, play_round
from tacsim.sim.state import PlayerState, TeamState

#: Mastery used when a player is assigned an agent outside their pool (5.00).
UNFAMILIAR_MASTERY = 500


@dataclass(frozen=True, slots=True)
class MatchSetup:
    content: GameContent
    map_id: str
    home: Lineup
    away: Lineup
    home_controller: TeamController
    away_controller: TeamController
    home_starts_on: Side = Side.ATTACK


@dataclass(frozen=True, slots=True)
class RoundSummary:
    number: int
    winner_team: str
    winner_side: Side
    reason: RoundEndReason
    attack_team: str
    activated: bool


@dataclass(frozen=True, slots=True)
class PlayerLine:
    player_id: str
    handle: str
    team_id: str
    agent_id: str
    kills: int
    deaths: int
    first_kills: int
    activations: int
    disarms: int
    rating: float


@dataclass(frozen=True, slots=True)
class MatchResult:
    map_id: str
    home_team: str
    away_team: str
    home_score: int
    away_score: int
    winner_team: str
    overtime_rounds: int
    mvp: str
    rounds: tuple[RoundSummary, ...]
    players: tuple[PlayerLine, ...]
    events: tuple[MatchEvent, ...]

    @property
    def total_rounds(self) -> int:
        return self.home_score + self.away_score


def _team_state(
    lineup: Lineup, controller: TeamController, side: Side, content: GameContent, rng: Rng
) -> TeamState:
    config = content.config
    players: list[PlayerState] = []
    for profile in lineup.team.players:
        agent = content.agents[lineup.agents[profile.id]]
        consistency = profile.ratings["consistency"]
        noise = config.sigma_form * (1 - consistency / RATING_MAX)
        players.append(
            PlayerState(
                profile=profile,
                agent=agent,
                mastery=profile.mastery.get(agent.id, UNFAMILIAR_MASTERY),
                match_form=profile.form + rng.normal(0.0, noise),
                is_sniper=profile.id == lineup.sniper_id,
                weapon=content.armory.default_weapon,
                shield=content.armory.no_shield,
            )
        )
    return TeamState(lineup=lineup, controller=controller, players=players, side=side)


def _reset_half(team: TeamState, content: GameContent) -> None:
    for player in team.players:
        player.scrip = content.config.half_start
        player.weapon = content.armory.default_weapon
        player.shield = content.armory.no_shield
        player.basic_charges = 0
    team.loss_streak = 0


def _carry_over(team: TeamState, content: GameContent, rng: Rng) -> None:
    for player in team.players:
        if not player.alive:
            player.weapon = content.armory.default_weapon
            player.shield = content.armory.no_shield
        elif not rng.chance(content.config.shield_keep_chance):
            player.shield = content.armory.no_shield


def _tick_timeout(team: TeamState) -> None:
    if team.timeout_rounds_left <= 0:
        return
    team.timeout_rounds_left -= 1
    if team.timeout_rounds_left == 0:
        for player in team.players:
            player.match_form -= team.timeout_bonus
        team.timeout_bonus = 0.0


def _match_over(home: int, away: int, rounds_to_win: int, lead: int) -> bool:
    high, low = max(home, away), min(home, away)
    if high < rounds_to_win:
        return False
    return low < rounds_to_win - 1 or high - low >= lead


def _rating(player: PlayerState, rounds: int) -> float:
    stats = player.stats
    impact = stats.kills + 0.5 * stats.first_kills + 0.5 * (stats.activations + stats.disarms)
    return round((impact + 0.2 * rounds) / (stats.deaths + 0.2 * rounds), 2)


@dataclass(frozen=True, slots=True)
class RoundPreview:
    """What the next round looks like before anyone decides anything."""

    number: int
    half_started: bool
    overtime: bool
    home_side: Side
    home_score: int
    away_score: int
    home_average_scrip: int
    away_average_scrip: int


class MatchRunner:
    """Plays one map a round at a time, so a human can decide between rounds.

    ``prepare()`` applies side swaps and economy resets for the next round (no randomness)
    and returns a preview; ``play_round()`` asks both controllers, buys, and plays it.
    """

    def __init__(self, setup: MatchSetup, rng: Rng) -> None:
        self.setup = setup
        self.rng = rng
        self.content = setup.content
        self.config = setup.content.config
        self.game_map = self.content.maps[setup.map_id]
        self.home = _team_state(
            setup.home, setup.home_controller, setup.home_starts_on, self.content, rng
        )
        self.away = _team_state(
            setup.away, setup.away_controller, setup.home_starts_on.other, self.content, rng
        )
        self.events: list[MatchEvent] = []
        self.summaries: list[RoundSummary] = []
        self.regulation = 2 * self.config.half_length
        self.number = 0
        self.done = False
        self._prepared = False
        self._half_started = False
        self._first_event = 0  # index of the first event of the round being prepared
        self.plans: dict[str, list[AttackPlan]] = {self.home.id: [], self.away.id: []}
        self.setups: dict[str, list[DefenseSetup]] = {self.home.id: [], self.away.id: []}

    def team(self, team_id: str) -> TeamState:
        return self.home if self.home.id == team_id else self.away

    def prepare(self) -> RoundPreview:
        if self.done:
            raise RuntimeError("the match is over")
        config, content = self.config, self.content
        home, away = self.home, self.away
        half_started = False
        if not self._prepared:
            self._first_event = len(self.events)
            self.number += 1
            number = self.number
            overtime = number > self.regulation
            if number - self.regulation > config.overtime_guard:
                raise RuntimeError(f"overtime exceeded the guard of {config.overtime_guard} rounds")
            if number == 1 or number == config.half_length + 1:
                if number > 1:
                    home.side, away.side = away.side, home.side
                _reset_half(home, content)
                _reset_half(away, content)
                self.events.append(HalfStarted(1 if number == 1 else 2, overtime=False))
                half_started = True
            elif overtime:
                home.side, away.side = away.side, home.side
                if number == self.regulation + 1:
                    self.events.append(HalfStarted(3, overtime=True))
                    half_started = True
                for team in (home, away):
                    for player in team.players:
                        player.scrip = config.overtime_scrip
            self._prepared = True
            self._half_started = half_started
        return RoundPreview(
            number=self.number,
            half_started=self._half_started,
            overtime=self.number > self.regulation,
            home_side=home.side,
            home_score=home.score,
            away_score=away.score,
            home_average_scrip=home.average_scrip(),
            away_average_scrip=away.average_scrip(),
        )

    def timeouts_left(self, team_id: str) -> int:
        allowed = self.config.tactical_timeouts
        if self.number > self.regulation:
            allowed += self.config.overtime_timeouts
        return max(0, allowed - self.team(team_id).timeouts_used)

    def timeout_bonus(self, team_id: str) -> float:
        """The match-form boost a timeout would give right now (formulas.md section 4)."""
        config = self.config
        streak = min(self.team(team_id).loss_streak, config.timeout_max_losses)
        return round(config.timeout_form_per_loss * streak, 4)

    def call_timeout(self, team_id: str) -> TimeoutCalled:
        """Call a tactical timeout before the next round.

        The team regroups: every player gains match form in proportion to the team's
        current losing streak, for ``timeout_rounds`` rounds. Uses no randomness.
        """
        self.prepare()
        team = self.team(team_id)
        if self.timeouts_left(team_id) <= 0:
            raise ValueError("no tactical timeouts left")
        if team.timeout_rounds_left > 0:
            raise ValueError("a timeout is already in effect")
        bonus = self.timeout_bonus(team_id)
        team.timeouts_used += 1
        team.timeout_bonus = bonus
        team.timeout_rounds_left = self.config.timeout_rounds
        for player in team.players:
            player.match_form += bonus
        event = TimeoutCalled(
            self.number, team.id, bonus, self.config.timeout_rounds, self.timeouts_left(team_id)
        )
        self.events.append(event)
        return event

    def play_round(self) -> list[MatchEvent]:
        """Play the next round. Returns the events it produced."""
        self.prepare()
        self._prepared = False
        config, content, rng = self.config, self.content, self.rng
        home, away = self.home, self.away
        number = self.number
        overtime = number > self.regulation
        first_event = self._first_event

        attack, defense = (home, away) if home.side is Side.ATTACK else (away, home)
        half_index = (number - 1) % config.half_length if not overtime else 1
        views: dict[Side, RoundView] = {}
        for team, enemy in ((attack, defense), (defense, attack)):
            views[team.side] = RoundView(
                round_number=number,
                half_round_index=half_index,
                side=team.side,
                own_score=team.score,
                enemy_score=enemy.score,
                own_average_scrip=team.average_scrip(),
                is_overtime=overtime,
                is_last_round_of_half=not overtime and half_index == config.half_length - 1,
                rounds_to_win=config.rounds_to_win,
                enemy_plans=tuple(self.plans[enemy.id]),
                enemy_setups=tuple(self.setups[enemy.id]),
            )
        attack_strategy = attack.controller.buy_strategy(views[Side.ATTACK])
        defense_strategy = defense.controller.buy_strategy(views[Side.DEFENSE])
        for team, strategy in ((attack, attack_strategy), (defense, defense_strategy)):
            for player in team.players:
                buy(player, strategy, content.armory, config)
        plan = attack.controller.attack_plan(views[Side.ATTACK], rng)
        defense_setup = defense.controller.defense_setup(views[Side.DEFENSE], rng)
        self.plans[attack.id].append(plan)
        self.setups[defense.id].append(defense_setup)
        self.events.append(
            RoundStarted(
                number,
                attack.id,
                defense.id,
                attack_strategy,
                defense_strategy,
                plan,
                defense_setup,
            )
        )

        outcome = play_round(
            RoundSetup(
                number=number,
                attack=attack,
                defense=defense,
                attack_view=views[Side.ATTACK],
                defense_view=views[Side.DEFENSE],
                attack_strategy=attack_strategy,
                defense_strategy=defense_strategy,
                plan=plan,
                setup=defense_setup,
            ),
            game_map=self.game_map,
            matchups=content.matchups,
            config=config,
            rng=rng,
        )
        self.events.extend(outcome.events)

        winner = attack if outcome.winner is Side.ATTACK else defense
        loser = defense if winner is attack else attack
        winner.score += 1
        pay_round(winner, loser, config)
        _carry_over(attack, content, rng)
        _carry_over(defense, content, rng)
        for team in (home, away):
            _tick_timeout(team)
        self.summaries.append(
            RoundSummary(
                number, winner.id, outcome.winner, outcome.reason, attack.id, outcome.activated
            )
        )
        self.events.append(
            RoundEnded(number, winner.id, outcome.winner, outcome.reason, home.score, away.score)
        )
        if _match_over(home.score, away.score, config.rounds_to_win, config.overtime_lead):
            self.done = True
            self.events.append(self._match_ended())
        return self.events[first_event:]

    def _lines(self) -> list[PlayerLine]:
        lines: list[PlayerLine] = []
        for team in (self.home, self.away):
            for player in team.players:
                stats = player.stats
                lines.append(
                    PlayerLine(
                        player.id,
                        player.handle,
                        team.id,
                        player.agent.id,
                        stats.kills,
                        stats.deaths,
                        stats.first_kills,
                        stats.activations,
                        stats.disarms,
                        _rating(player, self.number),
                    )
                )
        return lines

    def _match_ended(self) -> MatchEnded:
        winner_team = self.home if self.home.score > self.away.score else self.away
        winners = [line for line in self._lines() if line.team_id == winner_team.id]
        mvp = max(winners, key=lambda line: (line.rating, line.kills, line.player_id)).player_id
        overtime_rounds = max(0, self.number - self.regulation)
        return MatchEnded(winner_team.id, self.home.score, self.away.score, overtime_rounds, mvp)

    def result(self) -> MatchResult:
        if not self.done:
            raise RuntimeError("the match is not over yet")
        ended = self.events[-1]
        assert isinstance(ended, MatchEnded)
        return MatchResult(
            map_id=self.setup.map_id,
            home_team=self.home.id,
            away_team=self.away.id,
            home_score=self.home.score,
            away_score=self.away.score,
            winner_team=ended.winner_team,
            overtime_rounds=ended.overtime_rounds,
            mvp=ended.mvp,
            rounds=tuple(self.summaries),
            players=tuple(self._lines()),
            events=tuple(self.events),
        )


def simulate_match(setup: MatchSetup, rng: Rng) -> MatchResult:
    """Play one map to completion. ``rng`` should come from ``rng_for(seed, "match", id)``."""
    runner = MatchRunner(setup, rng)
    while not runner.done:
        runner.play_round()
    return runner.result()
