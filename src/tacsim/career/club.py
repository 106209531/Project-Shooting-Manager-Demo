"""A club's profile for the Club page: standing, trophies, best players, staff, sponsors,
playstyle, and recent form. Works for every club; ratings of other clubs' players are
only what the manager's scouts know."""

from __future__ import annotations

from dataclasses import dataclass

from tacsim.ai.roster_ai import valuation
from tacsim.career import manager
from tacsim.career.opponent import recent_results
from tacsim.career.season import Career, goal_text
from tacsim.management import finance as money
from tacsim.models.board import GoalKind

BEST_PLAYERS = 3
TOP_SPONSORS = 3


@dataclass(frozen=True, slots=True)
class ClubProfile:
    team_id: str
    place: int  # in the region by Circuit Points
    teams: int
    points: int
    fans: int
    value: int
    league_reputation: int
    trophies: tuple[tuple[int, str], ...]  # (season, event id), newest first
    placements: tuple[tuple[str, int, int], ...]  # (event id, place, teams) this season
    best: tuple[str, ...]  # player ids, best first (by what the manager knows)
    head_coach: str
    analyst: str
    sponsors: tuple[str, ...]  # sponsor names, biggest first
    recent: tuple[str, ...]


def _known_average(career: Career, player_id: str) -> int:
    low, high = manager.scouted(career, career.world.players[player_id])["average"]
    return (low + high) // 2


def club_profile(career: Career, team_id: str) -> ClubProfile:
    world = career.world
    team = world.teams[team_id]
    rivals = sorted(
        (t for t in world.teams.values() if t.region is team.region),
        key=lambda t: (-career.circuit.points.get(t.id, 0), -t.reputation, t.id),
    )
    trophies: list[tuple[int, str]] = []
    for summary in career.summaries:
        for key, champion in sorted(summary.champions.items()):
            if champion == team_id:
                trophies.append((summary.season, key.split(":")[0]))
    placements: list[tuple[str, int, int]] = []
    for event_id, groups in career.circuit.placements.items():
        for order in groups.values():
            if team_id in order:
                placements.append((event_id, order.index(team_id) + 1, len(order)))
    finance = career.finance.teams[team_id]
    by_id = {s.id: s for s in career.sponsors}
    sponsors = sorted(finance.sponsors, key=lambda c: (-c.monthly, c.sponsor_id))
    coach = career.staff.head_coach(team_id)
    analyst = career.staff.analyst(team_id)
    best = sorted(team.senior, key=lambda pid: (-_known_average(career, pid), pid))
    return ClubProfile(
        team_id=team_id,
        place=[t.id for t in rivals].index(team_id) + 1,
        teams=len(rivals),
        points=career.circuit.points.get(team_id, 0),
        fans=finance.fans,
        value=money.club_value(
            world,
            team,
            finance,
            career.rules.finance,
            lambda pid: valuation(world.players[pid]) if world.players[pid].contract else 0,
        ),
        league_reputation=career.finance.league_reputation.get(team.region.value, 50),
        trophies=tuple(reversed(trophies)),
        placements=tuple(placements),
        best=tuple(best[:BEST_PLAYERS]),
        head_coach=coach.name if coach else "-",
        analyst=analyst.name if analyst else "-",
        sponsors=tuple(by_id[c.sponsor_id].name for c in sponsors[:TOP_SPONSORS]),
        recent=recent_results(career, team_id),
    )


@dataclass(frozen=True, slots=True)
class GoalStatus:
    text: str
    on_track: bool  # met so far (the review at season close decides)


def board_status(career: Career) -> list[GoalStatus]:
    """The manager's season goals and whether each is on track right now."""
    team_id = manager.my_team(career).id
    world = career.world
    statuses: list[GoalStatus] = []
    for goal in career.board.goals:
        if goal.kind is GoalKind.PLACE:
            place = career.standings(team_id)
            text = f"{goal_text(goal)}: now {place}"
            on_track = place <= goal.target
        elif goal.kind is GoalKind.QUALIFY:
            text = goal_text(goal)
            on_track = career.board.qualified
        else:
            funds = world.teams[team_id].funds
            text = f"{goal_text(goal)}: funds {funds:,}"
            on_track = funds >= 0
        statuses.append(GoalStatus(text, on_track))
    return statuses
