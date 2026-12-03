"""Render match events as text. All player-facing match strings live here."""

from __future__ import annotations

from collections.abc import Mapping

from tacsim.sim.engagement import EngagementKind
from tacsim.sim.events import (
    BeaconActivated,
    DisarmAttempt,
    HalfStarted,
    Kill,
    MatchEnded,
    MatchEvent,
    OrbCollected,
    RoundEnded,
    RoundEndReason,
    RoundStarted,
    TimeoutCalled,
    UltimateUsed,
)
from tacsim.sim.match import MatchResult

REASONS = {
    RoundEndReason.ELIMINATION: "elimination",
    RoundEndReason.TIME: "time ran out",
    RoundEndReason.DETONATION: "Beacon completed",
    RoundEndReason.DISARM: "Beacon disarmed",
}

KIND_PREFIX = {
    EngagementKind.OPENING: "opens up: ",
    EngagementKind.TRADE: "trades: ",
    EngagementKind.MID: "",
    EngagementKind.POST_PLANT: "",
}


def clock(tenths: int) -> str:
    seconds = tenths // 10
    return f"{seconds // 60}:{seconds % 60:02d}"


def render_events(
    events: tuple[MatchEvent, ...] | list[MatchEvent],
    names: Mapping[str, str],
    *,
    show_breakdown: bool = False,
) -> list[str]:
    """``names`` maps player, team, agent, and weapon IDs to display names."""

    def name(identifier: str) -> str:
        return names.get(identifier, identifier)

    lines: list[str] = []
    for event in events:
        match event:
            case HalfStarted(number=number, overtime=overtime):
                lines.append("=== Overtime ===" if overtime else f"=== Half {number} ===")
            case TimeoutCalled():
                lines.append(
                    f"  ** {name(event.team)} call a tactical timeout: "
                    f"+{event.form_bonus:.2f} form for {event.rounds} rounds "
                    f"({event.remaining} left)"
                )
            case RoundStarted():
                lines.append(
                    f"Round {event.number} | {name(event.attack_team)} attack "
                    f"({event.attack_strategy}, {event.attack_plan}) vs "
                    f"{name(event.defense_team)} ({event.defense_strategy}, "
                    f"{event.defense_setup})"
                )
            case OrbCollected(player=player):
                lines.append(f"  {name(player)} collects an ultimate orb.")
            case UltimateUsed(player=player, agent=agent):
                lines.append(f"  {name(player)} ({name(agent)}) uses their ultimate!")
            case Kill():
                text = (
                    f"  {clock(event.elapsed)}  {KIND_PREFIX[event.kind]}{name(event.killer)} "
                    f"kills {name(event.victim)} with the {name(event.weapon)} "
                    f"({event.win_probability:.0%} duel)"
                )
                lines.append(text)
                if show_breakdown:
                    terms = event.breakdown
                    lines.append(
                        f"        skill {terms.skill:+.2f} | agents {terms.agent_effects:+.2f} | "
                        f"loadout {terms.loadout:+.2f} | map {terms.map:+.2f} | "
                        f"matchup {terms.matchup:+.2f} | condition {terms.condition:+.2f} "
                        f"= {terms.total:+.2f}"
                    )
            case BeaconActivated(elapsed=elapsed, player=player):
                lines.append(f"  {clock(elapsed)}  {name(player)} activates the Beacon.")
            case DisarmAttempt():
                if event.success:
                    verb = "disarms the Beacon"
                elif event.reached_checkpoint:
                    verb = "is stopped at half disarm"
                else:
                    verb = "fails to disarm in time" if not event.contested else "is forced off"
                lines.append(f"  {clock(event.elapsed)}  {name(event.player)} {verb}.")
            case RoundEnded():
                lines.append(
                    f"  -> {name(event.winner_team)} win ({REASONS[event.reason]}). "
                    f"Score {event.home_score}-{event.away_score}"
                )
            case MatchEnded():
                overtime = (
                    f" after {event.overtime_rounds} OT rounds" if event.overtime_rounds else ""
                )
                lines.append(
                    f"Final: {event.home_score}-{event.away_score}{overtime}. "
                    f"{name(event.winner_team)} win. MVP: {name(event.mvp)}"
                )
    return lines


def render_scoreboard(result: MatchResult, names: Mapping[str, str]) -> list[str]:
    lines = [f"{'Player':<14}{'Agent':<12}{'K':>4}{'D':>4}{'FK':>4}{'OBJ':>5}{'Rating':>8}"]
    for team_id in (result.home_team, result.away_team):
        lines.append(f"-- {names.get(team_id, team_id)}")
        players = [line for line in result.players if line.team_id == team_id]
        for line in sorted(players, key=lambda item: -item.rating):
            objectives = line.activations + line.disarms
            lines.append(
                f"{line.handle:<14}{names.get(line.agent_id, line.agent_id):<12}"
                f"{line.kills:>4}{line.deaths:>4}{line.first_kills:>4}{objectives:>5}"
                f"{line.rating:>8.2f}"
            )
    return lines
