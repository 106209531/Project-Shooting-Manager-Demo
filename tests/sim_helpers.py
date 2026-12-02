"""Shared builders for simulation tests."""

from __future__ import annotations

from tacsim.ai.match_ai import AiController, choose_lineup
from tacsim.core.seeds import rng_for
from tacsim.models.catalog import Role, Side
from tacsim.models.runtime import GameContent, PlayerProfile, TeamProfile
from tacsim.sim.match import MatchResult, MatchSetup, simulate_match
from tacsim.sim.state import PlayerState


def run_match(
    content: GameContent,
    home: TeamProfile,
    away: TeamProfile,
    *,
    map_id: str = "m_glassmere",
    seed: int = 1,
    match_id: str = "test",
) -> MatchResult:
    game_map = content.maps[map_id]
    setup = MatchSetup(
        content=content,
        map_id=map_id,
        home=choose_lineup(home, content.agents, game_map),
        away=choose_lineup(away, content.agents, game_map),
        home_controller=AiController(home, content.config),
        away_controller=AiController(away, content.config),
        home_starts_on=Side.ATTACK,
    )
    return simulate_match(setup, rng_for(seed, "match", match_id))


def flat_profile(player_id: str, rating: int = 1000) -> PlayerProfile:
    names = (
        "aim",
        "reflexes",
        "game_sense",
        "positioning",
        "utility",
        "clutch",
        "communication",
        "mentality",
        "consistency",
    )
    return PlayerProfile(
        id=player_id,
        handle=player_id,
        primary_role=Role.VANGUARD,
        ratings=dict.fromkeys(names, rating),
        mastery={},
    )


def player_state(
    content: GameContent,
    *,
    player_id: str = "p_x",
    agent_id: str = "a_ember",
    rating: int = 1000,
    scrip: int = 0,
    sniper: bool = False,
) -> PlayerState:
    return PlayerState(
        profile=flat_profile(player_id, rating),
        agent=content.agents[agent_id],
        mastery=1000,
        match_form=0.0,
        is_sniper=sniper,
        weapon=content.armory.default_weapon,
        shield=content.armory.no_shield,
        scrip=scrip,
    )
