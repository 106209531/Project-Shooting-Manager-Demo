"""Read-only views of the world for the match engine."""

from __future__ import annotations

from tacsim.models.runtime import PlayerProfile, TeamProfile
from tacsim.models.world import PlayerRecord, WorldState


def player_profile(player: PlayerRecord) -> PlayerProfile:
    return PlayerProfile(
        id=player.id,
        handle=player.handle,
        primary_role=player.primary_role,
        ratings=dict(player.ratings),
        mastery=dict(player.mastery),
        traits=player.traits,
        morale=player.morale,
        fatigue=player.fatigue,
        form=player.form,
    )


def team_profile(world: WorldState, team_id: str) -> TeamProfile:
    """The team's five starters as the engine sees them right now."""
    team = world.teams[team_id]
    if len(team.roster) != 5:
        raise ValueError(f"{team.tag} needs exactly 5 starters, has {len(team.roster)}")
    return TeamProfile(
        id=team.id,
        name=team.name,
        tag=team.tag,
        players=tuple(player_profile(world.players[pid]) for pid in team.roster),
        aggression=team.aggression,
        tempo=team.tempo,
        utility_reliance=team.utility_reliance,
    )
