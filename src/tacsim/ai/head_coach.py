"""Match decisions made by a team's head coach (docs/management.md section 8.2).

The head coach's three skills (0 to 100) set how sensible each decision is:
- **Veto/Pick:** map veto and agent picks. Low skill adds noise to the map preferences
  and to the agent choice, so a weak coach bans good maps and fields odd agents.
- **Tactics:** each round's attack plan or defense setup. The coach scores every option
  against what they believe the opponent will do (the tactic matrix in tuning.json) and
  leans toward the best one; at 0 they just follow the team's habits, as the plain AI does.
- **Feedback:** how much the coach trusts what the opponent did earlier in this map over
  the analyst's pre-match report, and how quickly they call a timeout when losing.

What the coach believes before the map comes from the analyst (``CoachSetup``): without
an analyst the coach assumes every opponent option is equally likely.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from tacsim.ai.match_ai import AiController, attack_plan_weights, defense_setup_weights, lineup_from
from tacsim.core.rng import Rng
from tacsim.models.catalog import AttackPlan, BuyStrategy, DefenseSetup
from tacsim.models.runtime import Agent, GameMap, Lineup, SimConfig, TeamProfile
from tacsim.sim.controller import RoundView

UNFAMILIAR_SCORE = 500


@dataclass(frozen=True, slots=True)
class CoachSetup:
    """A head coach's skills, beliefs, and tuning for one series (picklable)."""

    veto_pick: int = 0
    tactics: int = 0
    feedback: int = 0
    #: the opponent's expected habits, as relative weights (from the analyst)
    enemy_attack: tuple[tuple[AttackPlan, int], ...] = ()
    enemy_defense: tuple[tuple[DefenseSetup, int], ...] = ()
    veto_noise_per_point: int = 30
    lineup_noise_per_point: int = 6
    sharpness_per_point: int = 1000
    memory_rounds: int = 6
    timeout_after_losses_at_0: int = 5
    timeout_feedback_step: int = 25

    @property
    def veto_noise(self) -> int:
        """Largest random amount added to a map preference."""
        return 60 + (100 - self.veto_pick) * self.veto_noise_per_point

    def timeout_after(self) -> int:
        """Rounds lost in a row before the coach calls a timeout."""
        return max(1, self.timeout_after_losses_at_0 - self.feedback // self.timeout_feedback_step)


#: A team with no head coach: every decision is close to random among sensible options.
NO_COACH = CoachSetup()


def coach_lineup(
    team: TeamProfile,
    agents: Mapping[str, Agent],
    game_map: GameMap,
    setup: CoachSetup,
    rng: Rng,
) -> Lineup:
    """Agent picks: like the AI's (mastery plus map fit) with noise for weaker coaches."""
    noise = (100 - setup.veto_pick) * setup.lineup_noise_per_point

    def score(player_id: str, agent_id: str) -> int:
        player = next(item for item in team.players if item.id == player_id)
        mastery = player.mastery.get(agent_id, UNFAMILIAR_SCORE)
        fit = round(game_map.agent_affinity.get(agent_id, 0.0) * 1000)
        return mastery + fit

    scored: list[tuple[int, str, str]] = []
    for player in team.players:
        for agent_id in sorted(agents):
            if agent_id in player.mastery:
                jitter = rng.randbelow(noise + 1) if noise else 0
                scored.append((score(player.id, agent_id) + jitter, player.id, agent_id))
    scored.sort(key=lambda item: (-item[0], item[1], item[2]))
    assigned: dict[str, str] = {}
    taken: set[str] = set()
    for _, player_id, agent_id in scored:
        if player_id not in assigned and agent_id not in taken:
            assigned[player_id] = agent_id
            taken.add(agent_id)
    for player in team.players:
        if player.id in assigned:
            continue
        free = [agent_id for agent_id in sorted(agents) if agent_id not in taken]
        preferred = [a for a in free if agents[a].role is player.primary_role]
        choice = (preferred or free)[0]
        assigned[player.id] = choice
        taken.add(choice)
    return lineup_from(team, agents, assigned)


def _belief[T](
    prior: Sequence[tuple[T, int]], options: Sequence[T], seen: Sequence[T], setup: CoachSetup
) -> dict[T, int]:
    """Expected opponent choice, in permille: the analyst's prior mixed with what the
    opponent did recently, trusted by ``feedback``."""
    prior_map = dict(prior)
    total = sum(prior_map.get(o, 0) for o in options)
    if total <= 0:
        base = {o: 1000 // len(options) for o in options}
    else:
        base = {o: 1000 * prior_map.get(o, 0) // total for o in options}
    recent = list(seen)[-setup.memory_rounds :]
    if not recent:
        return base
    observed = {o: 1000 * recent.count(o) // len(recent) for o in options}
    trust = setup.feedback
    return {o: (base[o] * (100 - trust) + observed[o] * trust) // 100 for o in options}


def _sharpen(base: int, score_milli: int, setup: CoachSetup) -> int:
    factor = 1000 + setup.tactics * setup.sharpness_per_point * score_milli // 1000
    return max(1, base * max(1, factor) // 1000)


@dataclass(slots=True)
class HeadCoachController:
    """Implements ``TeamController``. Buys and ultimates follow the standard rules."""

    team: TeamProfile
    config: SimConfig
    setup: CoachSetup
    rules: AiController = field(init=False)

    def __post_init__(self) -> None:
        self.rules = AiController(self.team, self.config)

    def buy_strategy(self, view: RoundView) -> BuyStrategy:
        return self.rules.buy_strategy(view)

    def use_ultimate(self, view: RoundView, strategy: BuyStrategy) -> bool:
        return self.rules.use_ultimate(view, strategy)

    def attack_weights(self, view: RoundView) -> dict[AttackPlan, int]:
        habits = attack_plan_weights(self.team)
        setups = list(DefenseSetup)
        belief = _belief(self.setup.enemy_defense, setups, view.enemy_setups, self.setup)
        matrix = self.config.tactic_matrix
        weights: dict[AttackPlan, int] = {}
        for plan in AttackPlan:
            score = round(sum(belief[s] * matrix[(plan, s)] for s in setups))
            weights[plan] = _sharpen(habits[plan], score, self.setup)
        return weights

    def defense_weights(self, view: RoundView) -> dict[DefenseSetup, int]:
        habits = defense_setup_weights(self.team)
        plans = list(AttackPlan)
        belief = _belief(self.setup.enemy_attack, plans, view.enemy_plans, self.setup)
        matrix = self.config.tactic_matrix
        weights: dict[DefenseSetup, int] = {}
        for setup in DefenseSetup:
            score = -round(sum(belief[p] * matrix[(p, setup)] for p in plans))
            weights[setup] = _sharpen(habits[setup], score, self.setup)
        return weights

    def attack_plan(self, view: RoundView, rng: Rng) -> AttackPlan:
        weights = self.attack_weights(view)
        plans = list(AttackPlan)
        return plans[rng.weighted_index([weights[plan] for plan in plans])]

    def defense_setup(self, view: RoundView, rng: Rng) -> DefenseSetup:
        weights = self.defense_weights(view)
        setups = list(DefenseSetup)
        return setups[rng.weighted_index([weights[setup] for setup in setups])]


def habits_of(team: TeamProfile) -> tuple[dict[AttackPlan, int], dict[DefenseSetup, int]]:
    """The opponent's true habits (what a perfect analyst would report)."""
    return attack_plan_weights(team), defense_setup_weights(team)
