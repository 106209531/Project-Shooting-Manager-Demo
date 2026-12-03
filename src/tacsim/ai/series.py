"""Map veto and best-of series between two AI-managed teams (formulas.md section 2).

Team ``a`` is the higher seed and acts first. Veto orders on a 7-map pool:
  Bo1: ban A, ban B, ban A, ban B, ban A, ban B, decider
  Bo3: ban A, ban B, pick A, pick B, ban A, ban B, decider
  Bo5: ban A, ban B, pick A, pick B, pick A, pick B, decider
The opponent of the team that picked a map chooses the starting side; team A chooses on
the decider. AI teams start on attack when the map favors attackers.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from tacsim.ai.head_coach import CoachSetup, HeadCoachController, coach_lineup
from tacsim.ai.match_ai import AiController, choose_lineup, lineup_from
from tacsim.core.rng import Rng
from tacsim.models.catalog import Side
from tacsim.models.runtime import GameContent, Lineup, TeamProfile
from tacsim.sim.controller import TeamController
from tacsim.sim.match import MatchResult, MatchRunner, MatchSetup

VETO_ORDERS: dict[int, tuple[tuple[str, str], ...]] = {
    1: (("a", "ban"), ("b", "ban"), ("a", "ban"), ("b", "ban"), ("a", "ban"), ("b", "ban")),
    3: (("a", "ban"), ("b", "ban"), ("a", "pick"), ("b", "pick"), ("a", "ban"), ("b", "ban")),
    5: (("a", "ban"), ("b", "ban"), ("a", "pick"), ("b", "pick"), ("a", "pick"), ("b", "pick")),
}
PREFERENCE_NOISE = 60


@dataclass(frozen=True, slots=True)
class VetoStep:
    team: str  # team id, or "" for the decider
    action: str  # "ban", "pick", or "decider"
    map_id: str


@dataclass(frozen=True, slots=True)
class SeriesResult:
    a: str
    b: str
    best_of: int
    veto: tuple[VetoStep, ...]
    maps: tuple[MatchResult, ...]
    winner: str
    loser: str
    winner_maps: int
    loser_maps: int
    round_diff: int  # from the winner's side


def map_preferences(team: TeamProfile, content: GameContent) -> dict[str, int]:
    """How much a team likes each map: mastery of the lineup it would field plus map fit."""
    scores: dict[str, int] = {}
    for map_id in sorted(content.maps):
        game_map = content.maps[map_id]
        lineup = choose_lineup(team, content.agents, game_map)
        total = 0
        for player in team.players:
            agent_id = lineup.agents[player.id]
            total += player.mastery.get(agent_id, 500)
            total += round(game_map.agent_affinity.get(agent_id, 0.0) * 1000)
            total += round(game_map.role_affinity.get(content.agents[agent_id].role, 0.0) * 1000)
        scores[map_id] = total
    return scores


def veto(
    a: str,
    b: str,
    preferences: Mapping[str, Mapping[str, int]],
    *,
    pool: list[str],
    best_of: int,
    rng: Rng,
) -> tuple[list[tuple[str, str | None]], list[VetoStep]]:
    """Return the maps to play in order, each with the team that picked it (None = decider)."""
    if best_of not in VETO_ORDERS:
        raise ValueError(f"unsupported best_of {best_of}")
    remaining = sorted(pool)
    noise = {team: {m: rng.randbelow(PREFERENCE_NOISE) for m in remaining} for team in (a, b)}
    played: list[tuple[str, str | None]] = []
    steps: list[VetoStep] = []
    for actor_key, action in VETO_ORDERS[best_of]:
        actor, other = (a, b) if actor_key == "a" else (b, a)

        def edge(map_id: str, actor: str = actor, other: str = other) -> int:
            own = preferences[actor][map_id] + noise[actor][map_id]
            theirs = preferences[other][map_id] + noise[other][map_id]
            return own - theirs

        if action == "pick":
            chosen = max(remaining, key=lambda m: (edge(m), m))
            played.append((chosen, actor))
        else:
            chosen = min(remaining, key=lambda m: (edge(m), m))
        remaining.remove(chosen)
        steps.append(VetoStep(actor, action, chosen))
    decider = remaining[0]
    played.append((decider, None))
    steps.append(VetoStep("", "decider", decider))
    return played, steps


class SeriesRunner:
    """A best-of series step by step: veto turns, side choices, then maps.

    Teams listed in ``manual`` are steered by the caller (the human manager): the caller
    makes their veto choices with ``choose`` and plays their maps through the
    ``MatchRunner`` returned by ``start_map``. Other teams are played by the AI.
    """

    def __init__(
        self,
        content: GameContent,
        a: TeamProfile,
        b: TeamProfile,
        *,
        best_of: int,
        rng: Rng,
        manual: Mapping[str, TeamController] | None = None,
        coaches: Mapping[str, CoachSetup] | None = None,
        coach_rngs: Mapping[str, Rng] | None = None,
    ) -> None:
        if best_of not in VETO_ORDERS:
            raise ValueError(f"unsupported best_of {best_of}")
        self.content = content
        self.a, self.b = a, b
        self.best_of = best_of
        self.rng = rng
        self.manual = dict(manual or {})
        self.coaches = dict(coaches or {})
        self.coach_rngs = dict(coach_rngs or {})
        if any(team not in self.coach_rngs for team in self.coaches):
            raise ValueError("every head coach needs their own rng")
        self.preferences = {a.id: map_preferences(a, content), b.id: map_preferences(b, content)}
        self.remaining = sorted(content.maps)

        def noise_cap(team_id: str) -> int:
            coach = self.coaches.get(team_id)
            return coach.veto_noise if coach is not None else PREFERENCE_NOISE

        self.noise = {
            team: {m: rng.randbelow(noise_cap(team)) for m in self.remaining}
            for team in (a.id, b.id)
        }
        self.steps: list[VetoStep] = []
        self.order: list[tuple[str, str | None]] = []
        self.maps: list[MatchResult] = []
        self.wins = {a.id: 0, b.id: 0}
        self.rounds = {a.id: 0, b.id: 0}

    # ------------------------------------------------------------ veto

    @property
    def veto_done(self) -> bool:
        return len(self.steps) == len(VETO_ORDERS[self.best_of]) + 1

    def turn(self) -> tuple[str, str] | None:
        """(team id, "ban" or "pick") for the next veto step, or None when it is over."""
        index = len(self.steps)
        sequence = VETO_ORDERS[self.best_of]
        if index >= len(sequence):
            return None
        actor_key, action = sequence[index]
        return (self.a.id if actor_key == "a" else self.b.id), action

    def _edge(self, actor: str, map_id: str) -> int:
        other = self.b.id if actor == self.a.id else self.a.id
        own = self.preferences[actor][map_id] + self.noise[actor][map_id]
        theirs = self.preferences[other][map_id] + self.noise[other][map_id]
        return own - theirs

    def suggestion(self) -> str:
        """What the AI would choose for the current turn."""
        turn = self.turn()
        assert turn is not None, "the veto is over"
        actor, action = turn
        if action == "pick":
            return max(self.remaining, key=lambda m: (self._edge(actor, m), m))
        return min(self.remaining, key=lambda m: (self._edge(actor, m), m))

    def choose(self, map_id: str) -> None:
        turn = self.turn()
        if turn is None:
            raise ValueError("the veto is over")
        if map_id not in self.remaining:
            raise ValueError(f"{map_id} is not available")
        actor, action = turn
        self.remaining.remove(map_id)
        self.steps.append(VetoStep(actor, action, map_id))
        if action == "pick":
            self.order.append((map_id, actor))
        if self.turn() is None:
            decider = self.remaining[0]
            self.order.append((decider, None))
            self.steps.append(VetoStep("", "decider", decider))

    def auto_veto(self) -> None:
        """Let the AI make every remaining choice for teams that are not manual,
        stopping at the first manual turn."""
        while (turn := self.turn()) is not None and turn[0] not in self.manual:
            self.choose(self.suggestion())

    # ------------------------------------------------------------ maps

    @property
    def done(self) -> bool:
        needed = self.best_of // 2 + 1
        return max(self.wins.values()) >= needed

    def next_map(self) -> tuple[str, str] | None:
        """(map id, id of the team that chooses the starting side) for the next map."""
        if self.done or not self.veto_done:
            return None
        map_id, picker = self.order[len(self.maps)]
        chooser = self.a.id if picker is None or picker == self.b.id else self.b.id
        return map_id, chooser

    def suggested_lineup(self, team_id: str, map_id: str) -> Lineup:
        """The agents ``team_id`` fields on ``map_id``: its head coach's picks when it has
        one in this series, otherwise the AI's."""
        team = self.a if team_id == self.a.id else self.b
        game_map = self.content.maps[map_id]
        coach = self.coaches.get(team_id)
        if coach is not None:
            rng = self.coach_rngs[team_id]
            return coach_lineup(team, self.content.agents, game_map, coach, rng)
        return choose_lineup(team, self.content.agents, game_map)

    def start_map(
        self,
        chooser_side: Side | None = None,
        agents: Mapping[str, Mapping[str, str]] | None = None,
    ) -> MatchRunner:
        """Begin the next map. ``chooser_side`` is the side picked by the choosing team
        (the AI's preference when omitted). ``agents`` maps a team id to its player ->
        agent picks; teams without picks get the AI's lineup."""
        upcoming = self.next_map()
        assert upcoming is not None, "no map to play"
        map_id, chooser = upcoming
        game_map = self.content.maps[map_id]
        if chooser_side is None:
            chooser_side = Side.ATTACK if game_map.attacker_bias > 0.5 else Side.DEFENSE
        a_side = chooser_side if chooser == self.a.id else chooser_side.other
        config = self.content.config

        def controller(team: TeamProfile) -> TeamController:
            manual = self.manual.get(team.id)
            if manual is not None:
                return manual
            coach = self.coaches.get(team.id)
            if coach is not None:
                return HeadCoachController(team, config, coach)
            return AiController(team, config)

        def lineup(team: TeamProfile) -> Lineup:
            picks = (agents or {}).get(team.id)
            if picks is None:
                return self.suggested_lineup(team.id, map_id)
            return lineup_from(team, self.content.agents, picks)

        setup = MatchSetup(
            content=self.content,
            map_id=map_id,
            home=lineup(self.a),
            away=lineup(self.b),
            home_controller=controller(self.a),
            away_controller=controller(self.b),
            home_starts_on=a_side,
        )
        return MatchRunner(setup, self.rng)

    def coach_timeouts(self, match: MatchRunner) -> list[str]:
        """Head coaches of teams the caller does not steer call a timeout after a losing
        streak (their Feedback sets how long). Returns the teams that called one."""
        called: list[str] = []
        for team_id in sorted(self.coaches):
            if team_id in self.manual:
                continue
            state = match.team(team_id)
            if (
                state.loss_streak >= self.coaches[team_id].timeout_after()
                and match.timeouts_left(team_id) > 0
                and state.timeout_rounds_left == 0
            ):
                match.call_timeout(team_id)
                called.append(team_id)
        return called

    def finish_map(self, result: MatchResult) -> None:
        self.maps.append(result)
        self.wins[result.winner_team] += 1
        self.rounds[self.a.id] += result.home_score
        self.rounds[self.b.id] += result.away_score

    def result(self) -> SeriesResult:
        assert self.done, "the series is not over"
        winner = self.a.id if self.wins[self.a.id] > self.wins[self.b.id] else self.b.id
        loser = self.b.id if winner == self.a.id else self.a.id
        return SeriesResult(
            a=self.a.id,
            b=self.b.id,
            best_of=self.best_of,
            veto=tuple(self.steps),
            maps=tuple(self.maps),
            winner=winner,
            loser=loser,
            winner_maps=self.wins[winner],
            loser_maps=self.wins[loser],
            round_diff=self.rounds[winner] - self.rounds[loser],
        )


def play_series(
    content: GameContent,
    a: TeamProfile,
    b: TeamProfile,
    *,
    best_of: int,
    rng: Rng,
    coaches: Mapping[str, CoachSetup] | None = None,
    coach_rngs: Mapping[str, Rng] | None = None,
) -> SeriesResult:
    """Veto, then play maps until one team wins a majority (no human). Teams in
    ``coaches`` are run by their head coach; the rest by the plain AI."""
    runner = SeriesRunner(
        content, a, b, best_of=best_of, rng=rng, coaches=coaches, coach_rngs=coach_rngs
    )
    runner.auto_veto()
    while not runner.done:
        match = runner.start_map()
        while not match.done:
            runner.coach_timeouts(match)
            match.play_round()
        runner.finish_map(match.result())
    return runner.result()
