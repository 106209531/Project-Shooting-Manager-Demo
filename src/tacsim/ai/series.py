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

from tacsim.ai.match_ai import choose_lineup
from tacsim.ai.quick_match import play_ai_match
from tacsim.core.rng import Rng
from tacsim.models.catalog import Side
from tacsim.models.runtime import GameContent, TeamProfile
from tacsim.sim.match import MatchResult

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


def play_series(
    content: GameContent,
    a: TeamProfile,
    b: TeamProfile,
    *,
    best_of: int,
    rng: Rng,
) -> SeriesResult:
    """Veto, then play maps until one team wins a majority."""
    preferences = {a.id: map_preferences(a, content), b.id: map_preferences(b, content)}
    order, steps = veto(
        a.id, b.id, preferences, pool=sorted(content.maps), best_of=best_of, rng=rng
    )
    needed = best_of // 2 + 1
    wins = {a.id: 0, b.id: 0}
    rounds = {a.id: 0, b.id: 0}
    results: list[MatchResult] = []
    for map_id, picker in order:
        if max(wins.values()) >= needed:
            break
        chooser = a.id if picker is None or picker == b.id else b.id
        favored = Side.ATTACK if content.maps[map_id].attacker_bias > 0.5 else Side.DEFENSE
        a_side = favored if chooser == a.id else favored.other
        result = play_ai_match(content, a, b, map_id=map_id, rng=rng, home_starts_on=a_side)
        results.append(result)
        wins[result.winner_team] += 1
        rounds[a.id] += result.home_score
        rounds[b.id] += result.away_score
    winner = a.id if wins[a.id] > wins[b.id] else b.id
    loser = b.id if winner == a.id else a.id
    return SeriesResult(
        a=a.id,
        b=b.id,
        best_of=best_of,
        veto=tuple(steps),
        maps=tuple(results),
        winner=winner,
        loser=loser,
        winner_maps=wins[winner],
        loser_maps=wins[loser],
        round_diff=rounds[winner] - rounds[loser],
    )
