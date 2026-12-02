"""Play one map between two AI-managed teams (used by tools and tests)."""

from __future__ import annotations

from tacsim.ai.match_ai import AiController, choose_lineup, random_lineup
from tacsim.core.rng import Rng
from tacsim.models.catalog import Side
from tacsim.models.runtime import GameContent, TeamProfile
from tacsim.sim.match import MatchResult, MatchSetup, simulate_match


def play_ai_match(
    content: GameContent,
    home: TeamProfile,
    away: TeamProfile,
    *,
    map_id: str,
    rng: Rng,
    home_starts_on: Side | None = None,
    random_agents: bool = False,
) -> MatchResult:
    """Simulate one map. The starting side is drawn from ``rng`` unless given.

    ``random_agents`` assigns agents at random instead of by mastery (balance runs).
    """
    game_map = content.maps[map_id]
    if random_agents:
        home_lineup = random_lineup(home, content.agents, rng)
        away_lineup = random_lineup(away, content.agents, rng)
    else:
        home_lineup = choose_lineup(home, content.agents, game_map)
        away_lineup = choose_lineup(away, content.agents, game_map)
    if home_starts_on is None:
        home_starts_on = Side.ATTACK if rng.randbelow(2) == 0 else Side.DEFENSE
    setup = MatchSetup(
        content=content,
        map_id=map_id,
        home=home_lineup,
        away=away_lineup,
        home_controller=AiController(home, content.config),
        away_controller=AiController(away, content.config),
        home_starts_on=home_starts_on,
    )
    return simulate_match(setup, rng)
