"""One round on the round clock (formulas.md sections 3 and 9).

Time is counted in integer tenths of a second. The round ends by elimination, by
the round clock running out (defenders win), by the Beacon timer running out
(attackers win), or by a completed disarm (defenders win).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from tacsim.core.probability import clamp_probability, logit, sigmoid
from tacsim.core.ratings import normalize
from tacsim.core.rng import Rng
from tacsim.models.catalog import AttackPlan, BuyStrategy, DefenseSetup, Role, Side, Stat
from tacsim.models.runtime import GameMap, Matchups, SimConfig
from tacsim.sim.controller import RoundView
from tacsim.sim.engagement import Breakdown, EngagementKind, Fighter, breakdown, resolve
from tacsim.sim.events import (
    BeaconActivated,
    DisarmAttempt,
    Kill,
    MatchEvent,
    OrbCollected,
    RoundEndReason,
    UltimateUsed,
)
from tacsim.sim.modifiers import ModifierBook, Window
from tacsim.sim.state import PlayerState, TeamState

CONTESTED_DISARM_FAIL_COST = 10  # one second lost when a tap is interrupted early


@dataclass(frozen=True, slots=True)
class RoundSetup:
    number: int
    attack: TeamState
    defense: TeamState
    attack_view: RoundView
    defense_view: RoundView
    attack_strategy: BuyStrategy
    defense_strategy: BuyStrategy
    plan: AttackPlan
    setup: DefenseSetup


@dataclass(slots=True)
class RoundOutcome:
    winner: Side
    reason: RoundEndReason
    events: list[MatchEvent] = field(default_factory=list[MatchEvent])
    activated: bool = False


def _mirror(terms: Breakdown) -> Breakdown:
    return Breakdown(
        skill=-terms.skill,
        agent_effects=-terms.agent_effects,
        loadout=-terms.loadout,
        map=-terms.map,
        matchup=-terms.matchup,
        condition=-terms.condition,
        total=-terms.total,
        probability=1.0 - terms.probability,
    )


class _Round:
    def __init__(
        self,
        setup: RoundSetup,
        *,
        game_map: GameMap,
        matchups: Matchups,
        config: SimConfig,
        rng: Rng,
    ) -> None:
        self.setup = setup
        self.map = game_map
        self.matchups = matchups
        self.config = config
        self.rng = rng
        self.teams: dict[Side, TeamState] = {Side.ATTACK: setup.attack, Side.DEFENSE: setup.defense}
        self.side_of: dict[str, Side] = {
            player.id: side for side, team in self.teams.items() for player in team.players
        }
        self.book = ModifierBook(config)
        self.events: list[MatchEvent] = []
        self.elapsed = 0
        self.clock_left = config.round_clock
        self.activated = False
        self.checkpoint = False
        self.first_kill_done = False
        self.retake_pending = False
        plan = config.attack_plans[setup.plan]
        defense = config.defense_setups[setup.setup]
        self.weights: dict[Side, Mapping[Role, int]] = {
            Side.ATTACK: plan.role_weights,
            Side.DEFENSE: defense.role_weights,
        }

    # ------------------------------------------------------------ helpers

    def _alive(self, side: Side) -> list[PlayerState]:
        return self.teams[side].alive()

    def _spend(self, cost: int) -> bool:
        """Advance the clock. False if the active clock ran out first."""
        if cost > self.clock_left:
            self.elapsed += self.clock_left
            self.clock_left = 0
            return False
        self.elapsed += cost
        self.clock_left -= cost
        return True

    def _end(self, winner: Side, reason: RoundEndReason) -> RoundOutcome:
        return RoundOutcome(winner, reason, self.events, self.activated)

    def _time_out(self) -> RoundOutcome:
        if self.activated:
            return self._end(Side.ATTACK, RoundEndReason.DETONATION)
        return self._end(Side.DEFENSE, RoundEndReason.TIME)

    def _delay(self, side: Side) -> int:
        """time_delay owned by ``side``, in tenths of a second."""
        return round(self.book.team(side, Stat.TIME_DELAY, activated=self.activated) * 10)

    def _pick(self, side: Side, *, opening: bool) -> PlayerState:
        alive = self._alive(side)
        weights: list[int] = []
        for player in alive:
            weight = self.weights[side][player.role]
            if opening:
                for trait in player.profile.traits:
                    percent = self.config.opening_trait_percent.get(trait)
                    if percent is not None:
                        weight = weight * percent // 100
            weights.append(max(1, weight))
        return alive[self.rng.weighted_index(weights)]

    def _random_alive(self, side: Side) -> PlayerState:
        alive = self._alive(side)
        return alive[self.rng.randbelow(len(alive))]

    def _chance(self, logit_value: float) -> bool:
        probability = clamp_probability(
            sigmoid(logit_value), self.config.clamp_min, self.config.clamp_max
        )
        return self.rng.chance(probability)

    # ------------------------------------------------------------ setup

    def _prepare(self) -> None:
        config, setup = self.config, self.setup
        plan = config.attack_plans[setup.plan]
        defense = config.defense_setups[setup.setup]
        book = self.book
        # Tactics, side, and map edges are fixed round modifiers (not capped).
        book.add_base(Side.ATTACK, Window.ALWAYS, Stat.FIRST_CONTACT_EDGE, plan.first_contact_edge)
        book.add_base(Side.ATTACK, Window.ALWAYS, Stat.INFO, plan.info)
        book.add_base(
            Side.ATTACK,
            Window.PRE,
            Stat.EXECUTE_EDGE,
            config.tactic_matrix[(setup.plan, setup.setup)],
        )
        # A plan that counters the setup also wins more of the fights before activation.
        # Only the counter matters here, so the matrix is centred on its mean.
        matrix = config.tactic_matrix
        centre = sum(matrix.values()) / len(matrix)
        book.add_base(
            Side.ATTACK,
            Window.PRE,
            Stat.DUEL_EDGE,
            config.tactic_duel_weight * (matrix[(setup.plan, setup.setup)] - centre),
        )
        book.add_base(Side.DEFENSE, Window.ALWAYS, Stat.HOLD_EDGE, defense.hold_edge)
        # Defenders hold prepared angles before activation; attackers do after it.
        book.add_base(Side.DEFENSE, Window.PRE, Stat.DUEL_EDGE, config.defender_hold_duel_edge)
        # The map's side balance also shows up in fights, not only in the plant.
        side_edge = config.bias_duel_weight * logit(self.map.attacker_bias)
        book.add_base(Side.ATTACK, Window.ALWAYS, Stat.DUEL_EDGE, side_edge)
        book.add_base(Side.ATTACK, Window.POST, Stat.POST_PLANT_EDGE, config.post_plant_base_edge)
        book.add_base(Side.DEFENSE, Window.ALWAYS, Stat.INFO, defense.info)

        for side, team in self.teams.items():
            agents = {player.agent.id for player in team.players}
            for synergy in self.matchups.synergies:
                if all(agent in agents for agent in synergy.agents):
                    book.add_team(side, Window.ALWAYS, synergy.stat, synergy.value)

        for _ in range(config.orbs_per_map):
            if self.rng.chance(config.orb_capture_chance):
                side = Side.ATTACK if self.rng.randbelow(2) == 0 else Side.DEFENSE
                player = self._random_alive(side)
                player.gain_ult(config.ult_per_orb)
                self.events.append(OrbCollected(self.elapsed, player.id))

        plans = (
            (Side.ATTACK, setup.attack_view, setup.attack_strategy),
            (Side.DEFENSE, setup.defense_view, setup.defense_strategy),
        )
        for side, view, strategy in plans:
            team = self.teams[side]
            for player in team.players:
                book.add_ability(player, side, player.agent.signature)
                if player.basic_charges > 0:
                    player.basic_charges -= 1
                    book.add_ability(player, side, player.agent.basic)
                if player.ult_ready and team.controller.use_ultimate(view, strategy):
                    player.ult_points = 0
                    book.add_ability(player, side, player.agent.ultimate)
                    ultimate = player.agent.ultimate
                    self.events.append(
                        UltimateUsed(self.elapsed, player.id, player.agent.id, ultimate.id)
                    )

    # ------------------------------------------------------------ actions

    def _fight(
        self, a: PlayerState, b: PlayerState, kind: EngagementKind
    ) -> tuple[PlayerState, PlayerState]:
        side_a, side_b = self.side_of[a.id], self.side_of[b.id]
        fighter_a = Fighter(a, side_a, last_alive=len(self._alive(side_a)) == 1, trading=True)
        fighter_b = Fighter(b, side_b, last_alive=len(self._alive(side_b)) == 1)
        if kind is not EngagementKind.TRADE:
            fighter_a = Fighter(a, side_a, last_alive=fighter_a.last_alive)
        terms = breakdown(
            fighter_a,
            fighter_b,
            kind,
            book=self.book,
            game_map=self.map,
            matchups=self.matchups,
            config=self.config,
            activated=self.activated,
        )
        a_wins = resolve(self.rng, terms)
        killer, victim = (a, b) if a_wins else (b, a)
        killer_terms = terms if a_wins else _mirror(terms)
        self._record_kill(killer, victim, kind, killer_terms)
        return killer, victim

    def _record_kill(
        self, killer: PlayerState, victim: PlayerState, kind: EngagementKind, terms: Breakdown
    ) -> None:
        config = self.config
        weapon = killer.weapon
        victim.alive = False
        killer.stats.kills += 1
        victim.stats.deaths += 1
        if not self.first_kill_done:
            killer.stats.first_kills += 1
            self.first_kill_done = True
        killer.scrip = min(config.scrip_cap, killer.scrip + config.kill_reward)
        killer.gain_ult(config.ult_per_kill)
        victim.gain_ult(config.ult_per_death)
        self.events.append(
            Kill(
                self.elapsed,
                kind,
                killer.id,
                victim.id,
                weapon.id,
                terms.probability,
                terms,
            )
        )
        if victim.weapon.strength > killer.weapon.strength and self.rng.chance(
            config.pickup_chance
        ):
            killer.weapon = victim.weapon

    def _try_trade(
        self, killer: PlayerState, victim: PlayerState
    ) -> tuple[PlayerState, PlayerState] | bool | None:
        """Returns the new (killer, victim), None if no trade, or False on time out."""
        victim_side = self.side_of[victim.id]
        mates = self._alive(victim_side)
        if not mates or not killer.alive:
            return None
        communication = sum(normalize(mate.rating("communication")) for mate in mates) / len(mates)
        chance = (
            self.config.trade_base_chance
            + self.config.communication_weight * communication
            + self.book.team(victim_side, Stat.TRADE_CHANCE, activated=self.activated)
        )
        if not self._chance(chance):
            return None
        if not self._spend(self.rng.randint(*self.config.trade_time)):
            return False
        trader = mates[self.rng.randbelow(len(mates))]
        return self._fight(trader, killer, EngagementKind.TRADE)

    def _try_activation(self) -> bool:
        config = self.config
        cost = config.plant_time + self._delay(Side.DEFENSE)
        if self.clock_left < cost:
            return False
        attackers, defenders = len(self._alive(Side.ATTACK)), len(self._alive(Side.DEFENSE))
        value = (
            config.activation_base
            + config.man_advantage * (attackers - defenders)
            + self.book.team(Side.ATTACK, Stat.EXECUTE_EDGE, activated=False)
            - self.book.team(Side.DEFENSE, Stat.HOLD_EDGE, activated=False)
            + self.book.team(Side.ATTACK, Stat.INFO, activated=False)
            - self.book.team(Side.DEFENSE, Stat.INFO, activated=False)
            + logit(self.map.attacker_bias)
        )
        if not self._chance(value):
            return False
        self._spend(cost)
        planter = self._random_alive(Side.ATTACK)
        planter.stats.activations += 1
        planter.gain_ult(config.ult_per_activation)
        for player in self.teams[Side.ATTACK].players:
            player.scrip = min(config.scrip_cap, player.scrip + config.activation_reward)
        self.activated = True
        self.retake_pending = True
        self.clock_left = config.beacon_timer
        self.events.append(BeaconActivated(self.elapsed, planter.id))
        return True

    def _disarm_needed(self) -> int:
        config = self.config
        base = config.disarm_time - (config.disarm_checkpoint if self.checkpoint else 0)
        return base + self._delay(Side.ATTACK)

    def _complete_disarm(self, defuser: PlayerState, *, contested: bool) -> RoundOutcome:
        self._spend(self._disarm_needed())
        defuser.stats.disarms += 1
        defuser.gain_ult(self.config.ult_per_disarm)
        self.events.append(DisarmAttempt(self.elapsed, defuser.id, contested, True, True))
        return self._end(Side.DEFENSE, RoundEndReason.DISARM)

    def _try_contested_disarm(self) -> RoundOutcome | bool | None:
        """Outcome if the round ended, False on time out, None to keep fighting."""
        attackers, defenders = len(self._alive(Side.ATTACK)), len(self._alive(Side.DEFENSE))
        if defenders < attackers or self.clock_left < self._disarm_needed():
            return None
        config = self.config
        value = (
            config.disarm_base
            + config.man_advantage * (defenders - attackers)
            + self.book.team(Side.DEFENSE, Stat.DISARM_EDGE, activated=True)
            - self.book.team(Side.ATTACK, Stat.POST_PLANT_EDGE, activated=True)
        )
        defuser = self._random_alive(Side.DEFENSE)
        if self._chance(value):
            return self._complete_disarm(defuser, contested=True)
        reached = not self.checkpoint and self.rng.chance(config.checkpoint_chance)
        cost = config.disarm_checkpoint if reached else CONTESTED_DISARM_FAIL_COST
        if not self._spend(cost):
            return False
        self.checkpoint = self.checkpoint or reached
        self.events.append(DisarmAttempt(self.elapsed, defuser.id, True, False, reached))
        return None

    def _final_disarm(self) -> RoundOutcome:
        defuser = self._random_alive(Side.DEFENSE)
        if self.clock_left >= self._disarm_needed():
            return self._complete_disarm(defuser, contested=False)
        self.events.append(DisarmAttempt(self.elapsed, defuser.id, False, False, self.checkpoint))
        self.elapsed += self.clock_left
        self.clock_left = 0
        return self._end(Side.ATTACK, RoundEndReason.DETONATION)

    # ------------------------------------------------------------ main loop

    def run(self) -> RoundOutcome:
        self._prepare()
        plan = self.config.attack_plans[self.setup.plan]
        if not self._spend(self.rng.randint(*plan.opening_time)):
            return self._time_out()
        attacker = self._pick(Side.ATTACK, opening=True)
        defender = self._pick(Side.DEFENSE, opening=True)
        pending: tuple[PlayerState, PlayerState] | None = self._fight(
            attacker, defender, EngagementKind.OPENING
        )

        while True:
            if not self._alive(Side.DEFENSE):
                return self._end(Side.ATTACK, RoundEndReason.ELIMINATION)
            if not self._alive(Side.ATTACK):
                if not self.activated:
                    return self._end(Side.DEFENSE, RoundEndReason.ELIMINATION)
                return self._final_disarm()

            if pending is not None:
                traded = self._try_trade(*pending)
                pending = None
                if traded is False:
                    return self._time_out()
                if isinstance(traded, tuple):
                    pending = traded
                    continue

            if not self.activated:
                if self._try_activation():
                    continue
            else:
                result = self._try_contested_disarm()
                if result is False:
                    return self._time_out()
                if isinstance(result, RoundOutcome):
                    return result

            window = self.config.post_plant_time if self.activated else plan.engagement_time
            cost = self.rng.randint(*window)
            if self.retake_pending:
                # Defenders first have to reach the site before the first retake fight.
                cost += self.rng.randint(*self.config.retake_delay)
                self.retake_pending = False
            if not self._spend(cost):
                return self._time_out()
            kind = EngagementKind.POST_PLANT if self.activated else EngagementKind.MID
            attacker = self._pick(Side.ATTACK, opening=False)
            defender = self._pick(Side.DEFENSE, opening=False)
            pending = self._fight(attacker, defender, kind)


def play_round(
    setup: RoundSetup, *, game_map: GameMap, matchups: Matchups, config: SimConfig, rng: Rng
) -> RoundOutcome:
    """Simulate one round. Mutates player state (alive, scrip, charges, ult points)."""
    for team in (setup.attack, setup.defense):
        for player in team.players:
            player.alive = True
    return _Round(setup, game_map=game_map, matchups=matchups, config=config, rng=rng).run()
