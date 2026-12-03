"""The analyst's report on the next opponent: starters, agent pools, current form,
tactical habits, map preferences, recent results, plus our own team's condition.

Without an analyst there is no report. The analyst's Power Analysis decides how close
the numbers are to the truth: ratings come as ranges, habits and condition carry noise.
"""

from __future__ import annotations

from dataclasses import dataclass

from tacsim.ai.match_ai import attack_plan_weights, defense_setup_weights
from tacsim.ai.series import map_preferences
from tacsim.career import manager
from tacsim.career.season import Career
from tacsim.career.staffing import analyst_noise, noisy_weights
from tacsim.core.seeds import rng_for
from tacsim.management.views import team_profile
from tacsim.models.catalog import AttackPlan, DefenseSetup

TOP_AGENTS = 3
MAP_HINTS = 2
RECENT_SERIES = 5


@dataclass(frozen=True, slots=True)
class ScoutedPlayer:
    handle: str
    role: str
    average: tuple[int, int]  # range, hundredths
    agents: tuple[str, ...]  # best agents by mastery, best first
    form: float  # estimate, -1 to 1
    morale: int  # estimate
    fatigue: int  # estimate


@dataclass(frozen=True, slots=True)
class Condition:
    form: float
    morale: int
    fatigue: int


@dataclass(frozen=True, slots=True)
class OpponentReport:
    team_id: str
    name: str
    tag: str
    region: str
    reputation: int
    circuit_points: int
    analyst: str
    power: int
    players: tuple[ScoutedPlayer, ...]
    attack_plans: tuple[tuple[str, int], ...]  # (plan, percent), most likely first
    defense_setups: tuple[tuple[str, int], ...]
    strong_maps: tuple[str, ...]  # where they have the edge over us (likely picks)
    weak_maps: tuple[str, ...]  # where we have the edge (likely bans)
    placements: tuple[tuple[str, int, int], ...]  # (event id, place, teams) this season
    recent: tuple[str, ...]  # "W 2-1 TAG", newest first
    ours: Condition  # our starters, exact
    theirs: Condition  # their starters, as estimated


def _percentages(weights: dict[str, int]) -> tuple[tuple[str, int], ...]:
    total = sum(weights.values())
    shares = [(name, round(100 * value / total)) for name, value in weights.items()]
    return tuple(sorted(shares, key=lambda item: (-item[1], item[0])))


def recent_results(career: Career, team_id: str) -> tuple[str, ...]:
    """The team's last series this season, newest first ("W 2-1 TAG")."""
    world = career.world
    lines: list[str] = []
    for runner in career.runners:
        for round_ in runner.history:
            for outcome in round_:
                if team_id not in (outcome.winner, outcome.loser):
                    continue
                won = outcome.winner == team_id
                other = outcome.loser if won else outcome.winner
                score = f"{outcome.winner_maps}-{outcome.loser_maps}"
                lines.append(f"{'W' if won else 'L'} {score} {world.teams[other].tag}")
    return tuple(reversed(lines[-RECENT_SERIES:]))


def next_opponent(career: Career) -> str | None:
    """The manager's next opponent in an event in progress, if the pairing is known."""
    me = career.manager_team_id
    for runner in career.runners:
        if runner.done or runner.pending is None:
            continue
        for pairing in runner.pending:
            if me == pairing.a:
                return pairing.b
            if me == pairing.b:
                return pairing.a
    return None


def _condition(career: Career, team_id: str) -> Condition:
    players = [career.world.players[pid] for pid in career.world.teams[team_id].roster]
    count = max(1, len(players))
    return Condition(
        form=sum(p.form for p in players) / count,
        morale=sum(p.morale for p in players) // count,
        fatigue=sum(p.fatigue for p in players) // count,
    )


def opponent_report(
    career: Career, opponent_id: str, labels: tuple[str | int, ...] = ()
) -> OpponentReport | None:
    """The analyst's report, or None when the club has no analyst. ``labels`` ties the
    noise to a series, so the report matches what the head coach was told."""
    world, content, rules = career.world, career.content, career.rules.staff
    me = manager.my_team(career)
    analyst = career.staff.analyst(me.id)
    if analyst is None:
        return None
    power = analyst.skills["power_analysis"]
    labels = labels or ("preview", world.season, world.week, opponent_id)
    team = world.teams[opponent_id]
    profile = team_profile(world, opponent_id)
    knowledge = power * rules.analyst_knowledge_percent // 100
    condition_noise = analyst_noise(power, rules.analyst_condition_noise_at_0)
    condition_rng = rng_for(career.seed, "analyst", "condition", me.id, *labels)

    def blur(value: int) -> int:
        if condition_noise <= 0:
            return value
        return value + condition_rng.randbelow(2 * condition_noise + 1) - condition_noise

    players: list[ScoutedPlayer] = []
    for pid in team.roster:
        player = world.players[pid]
        best = sorted(player.mastery.items(), key=lambda item: (-item[1], item[0]))
        players.append(
            ScoutedPlayer(
                handle=player.handle,
                role=player.primary_role.value,
                average=manager.scouted(career, player, at_least=knowledge)["average"],
                agents=tuple(agent_id for agent_id, _ in best[:TOP_AGENTS]),
                form=max(-1.0, min(1.0, blur(round(player.form * 100)) / 100)),
                morale=max(0, min(100, blur(player.morale))),
                fatigue=max(0, min(100, blur(player.fatigue))),
            )
        )
    count = max(1, len(players))
    theirs = Condition(
        form=sum(p.form for p in players) / count,
        morale=sum(p.morale for p in players) // count,
        fatigue=sum(p.fatigue for p in players) // count,
    )
    habit_rng = rng_for(career.seed, "analyst", me.id, *labels)
    noise = analyst_noise(power, rules.analyst_habit_noise_at_0)
    attack = noisy_weights(attack_plan_weights(profile), noise, habit_rng)
    defense = noisy_weights(defense_setup_weights(profile), noise, habit_rng)
    their_maps = map_preferences(profile, content)
    our_maps = map_preferences(team_profile(world, me.id), content)
    edge = sorted(their_maps, key=lambda m: (-(their_maps[m] - our_maps[m]), m))
    placements: list[tuple[str, int, int]] = []
    for event_id, groups in career.circuit.placements.items():
        for order in groups.values():
            if opponent_id in order:
                placements.append((event_id, order.index(opponent_id) + 1, len(order)))
    return OpponentReport(
        team_id=team.id,
        name=team.name,
        tag=team.tag,
        region=team.region.value,
        reputation=team.reputation,
        circuit_points=career.circuit.points.get(team.id, 0),
        analyst=analyst.name,
        power=power,
        players=tuple(players),
        attack_plans=_percentages({p.value: attack[p] for p in AttackPlan}),
        defense_setups=_percentages({s.value: defense[s] for s in DefenseSetup}),
        strong_maps=tuple(edge[:MAP_HINTS]),
        weak_maps=tuple(reversed(edge[-MAP_HINTS:])),
        placements=tuple(placements),
        recent=recent_results(career, opponent_id),
        ours=_condition(career, me.id),
        theirs=theirs,
    )
