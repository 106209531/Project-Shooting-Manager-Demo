"""One map: halves, side swaps, economy, overtime (formulas.md sections 2 and 4)."""

from __future__ import annotations

from dataclasses import dataclass

from tacsim.core.ratings import RATING_MAX
from tacsim.core.rng import Rng
from tacsim.models.catalog import Side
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


def _match_over(home: int, away: int, rounds_to_win: int, lead: int) -> bool:
    high, low = max(home, away), min(home, away)
    if high < rounds_to_win:
        return False
    return low < rounds_to_win - 1 or high - low >= lead


def _rating(player: PlayerState, rounds: int) -> float:
    stats = player.stats
    impact = stats.kills + 0.5 * stats.first_kills + 0.5 * (stats.activations + stats.disarms)
    return round((impact + 0.2 * rounds) / (stats.deaths + 0.2 * rounds), 2)


def simulate_match(setup: MatchSetup, rng: Rng) -> MatchResult:
    """Play one map to completion. ``rng`` should come from ``rng_for(seed, "match", id)``."""
    content = setup.content
    config = content.config
    game_map = content.maps[setup.map_id]
    home = _team_state(setup.home, setup.home_controller, setup.home_starts_on, content, rng)
    away = _team_state(setup.away, setup.away_controller, setup.home_starts_on.other, content, rng)
    events: list[MatchEvent] = []
    summaries: list[RoundSummary] = []
    regulation = 2 * config.half_length

    number = 0
    while True:
        number += 1
        overtime = number > regulation
        if number - regulation > config.overtime_guard:
            raise RuntimeError(f"overtime exceeded the guard of {config.overtime_guard} rounds")

        if number == 1 or number == config.half_length + 1:
            if number > 1:
                home.side, away.side = away.side, home.side
            _reset_half(home, content)
            _reset_half(away, content)
            events.append(HalfStarted(1 if number == 1 else 2, overtime=False))
        elif overtime:
            home.side, away.side = away.side, home.side
            if number == regulation + 1:
                events.append(HalfStarted(3, overtime=True))
            for team in (home, away):
                for player in team.players:
                    player.scrip = config.overtime_scrip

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
            )
        attack_strategy = attack.controller.buy_strategy(views[Side.ATTACK])
        defense_strategy = defense.controller.buy_strategy(views[Side.DEFENSE])
        for team, strategy in ((attack, attack_strategy), (defense, defense_strategy)):
            for player in team.players:
                buy(player, strategy, content.armory, config)
        plan = attack.controller.attack_plan(views[Side.ATTACK], rng)
        defense_setup = defense.controller.defense_setup(views[Side.DEFENSE], rng)
        events.append(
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
            game_map=game_map,
            matchups=content.matchups,
            config=config,
            rng=rng,
        )
        events.extend(outcome.events)

        winner = attack if outcome.winner is Side.ATTACK else defense
        loser = defense if winner is attack else attack
        winner.score += 1
        pay_round(winner, loser, config)
        _carry_over(attack, content, rng)
        _carry_over(defense, content, rng)
        summaries.append(
            RoundSummary(
                number, winner.id, outcome.winner, outcome.reason, attack.id, outcome.activated
            )
        )
        events.append(
            RoundEnded(number, winner.id, outcome.winner, outcome.reason, home.score, away.score)
        )

        if _match_over(home.score, away.score, config.rounds_to_win, config.overtime_lead):
            break

    lines: list[PlayerLine] = []
    for team in (home, away):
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
                    _rating(player, number),
                )
            )
    winner_team = home if home.score > away.score else away
    winners = [line for line in lines if line.team_id == winner_team.id]
    mvp = max(winners, key=lambda line: (line.rating, line.kills, line.player_id)).player_id
    overtime_rounds = max(0, number - regulation)
    events.append(MatchEnded(winner_team.id, home.score, away.score, overtime_rounds, mvp))
    return MatchResult(
        map_id=setup.map_id,
        home_team=home.id,
        away_team=away.id,
        home_score=home.score,
        away_score=away.score,
        winner_team=winner_team.id,
        overtime_rounds=overtime_rounds,
        mvp=mvp,
        rounds=tuple(summaries),
        players=tuple(lines),
        events=tuple(events),
    )
