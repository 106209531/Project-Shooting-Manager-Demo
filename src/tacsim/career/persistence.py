"""Save and load a whole career (world plus circuit, events in progress, summaries).

An event in progress is stored as its seeding and the outcomes played so far; loading
rebuilds the bracket generator and replays those outcomes, so play continues exactly
as if the game had never stopped.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from tacsim.career.season import Career, EventRunner, MatchLog, SeasonSummary
from tacsim.competition.events import ExitRecord, SeasonCircuit
from tacsim.competition.formats import Outcome
from tacsim.core.seeds import rng_for
from tacsim.management import finance as money
from tacsim.management import staff as crew
from tacsim.management.contracts import PreContract
from tacsim.models.board import BoardGoal, BoardReview, BoardState, GoalKind
from tacsim.models.finance import (
    Collection,
    FinanceState,
    MonthRecord,
    ShootOffer,
    SponsorContract,
    SponsorOffer,
    TeamFinance,
)
from tacsim.models.inbox import Folder, InboxMessage
from tacsim.models.staff import (
    DevelopmentLine,
    Knowledge,
    ScoutMission,
    StaffMember,
    StaffRole,
    StaffState,
)
from tacsim.save.world_io import read_json, unwrap, world_from_data, world_to_data, wrap, write_json
from tacsim.schema.loader import DataSet
from tacsim.worldgen.staff import init_staff


def _circuit_to_data(circuit: SeasonCircuit) -> dict[str, Any]:
    return asdict(circuit)


def _circuit_from_data(data: dict[str, Any]) -> SeasonCircuit:
    return SeasonCircuit(
        season=data["season"],
        placements={event: dict(groups) for event, groups in data["placements"].items()},
        points=dict(data["points"]),
        previous_points=dict(data["previous_points"]),
        exits={
            event: {team: ExitRecord(**record) for team, record in teams.items()}
            for event, teams in data.get("exits", {}).items()
        },
    )


def _finance_from_data(data: dict[str, Any]) -> FinanceState:
    teams: dict[str, TeamFinance] = {}
    for team_id, item in data["teams"].items():
        teams[team_id] = TeamFinance(
            fans=item["fans"],
            sponsors=[SponsorContract(**c) for c in item["sponsors"]],
            collections=[Collection(**c) for c in item["collections"]],
            month=dict(item["month"]),
            season=dict(item["season"]),
            last_season=dict(item["last_season"]),
            history=[MonthRecord(**m) for m in item["history"]],
            month_start_funds=item["month_start_funds"],
            wage_budget=item["wage_budget"],
            transfer_budget=item["transfer_budget"],
            academy_budget=item["academy_budget"],
            transfer_spent=item["transfer_spent"],
            subsidy=item.get("subsidy", 0),
        )
    return FinanceState(
        teams=teams,
        sponsor_offers=[SponsorOffer(**o) for o in data["sponsor_offers"]],
        shoot_offers=[ShootOffer(**o) for o in data["shoot_offers"]],
        league_reputation=dict(data.get("league_reputation", {})),
        request_cooldowns=dict(data.get("request_cooldowns", {})),
        requests_this_month=data.get("requests_this_month", 0),
    )


def _staff_from_data(data: dict[str, Any]) -> StaffState:
    return StaffState(
        members={
            member_id: StaffMember(
                id=item["id"],
                name=item["name"],
                age=item["age"],
                skills=dict(item["skills"]),
                wage=item["wage"],
                team_id=item["team_id"],
                role=StaffRole(item["role"]) if item["role"] else None,
            )
            for member_id, item in data["members"].items()
        },
        next_number=data["next_number"],
        knowledge={pid: Knowledge(**k) for pid, k in data["knowledge"].items()},
        missions=[ScoutMission(**m) for m in data["missions"]],
        talks_blocked=dict(data["talks_blocked"]),
        snapshot={pid: dict(values) for pid, values in data["snapshot"].items()},
        report=[DevelopmentLine(**line) for line in data["report"]],
        report_label=data["report_label"],
    )


def _goal(item: dict[str, Any]) -> BoardGoal:
    return BoardGoal(GoalKind(item["kind"]), item["target"], item["met"])


def _board_from_data(data: dict[str, Any]) -> BoardState:
    return BoardState(
        confidence=data["confidence"],
        manager_reputation=data["manager_reputation"],
        goals=[_goal(g) for g in data["goals"]],
        reviews=[
            BoardReview(
                season=r["season"],
                team_id=r["team_id"],
                goals=[_goal(g) for g in r["goals"]],
                confidence_before=r["confidence_before"],
                confidence_after=r["confidence_after"],
                fired=r["fired"],
            )
            for r in data["reviews"]
        ],
        qualified=data["qualified"],
        titles=data["titles"],
        fired=data["fired"],
        offers=list(data["offers"]),
        clubs=list(data["clubs"]),
    )


def career_to_data(career: Career) -> dict[str, Any]:
    return wrap(
        {
            "seed": career.seed,
            "manager_team_id": career.manager_team_id,
            "world": world_to_data(career.world),
            "pre_contracts": {pid: asdict(pc) for pid, pc in sorted(career.pre_contracts.items())},
            "circuit": _circuit_to_data(career.circuit),
            "circuit_history": [_circuit_to_data(c) for c in career.circuit_history],
            "runners": [
                {
                    "event": runner.event.id,
                    "group": runner.group,
                    "seeded": list(runner.seeded),
                    "history": [[asdict(o) for o in round_] for round_ in runner.history],
                }
                for runner in career.runners
            ],
            "participants": {
                event: sorted(ids) for event, ids in sorted(career.participants.items())
            },
            "summaries": [asdict(summary) for summary in career.summaries],
            "rating_baseline": career.rating_baseline,
            "retired_this_season": [player.id for player in career.retired_this_season],
            "finance": asdict(career.finance),
            "staff": asdict(career.staff),
            "match_log": [asdict(entry) for entry in career.match_log],
            "day": career.day,
            "inbox": [asdict(message) for message in career.inbox],
            "next_message_id": career.next_message_id,
            "board": asdict(career.board),
            "hints": career.hints,
            "seen_hints": sorted(career.seen_hints),
        }
    )


def career_from_data(data: DataSet, saved: dict[str, Any], *, workers: int = 1) -> Career:
    """Rebuild a career. ``data`` must be the same game data the save was made with."""
    saved = unwrap(saved)
    career = Career(
        data, saved["seed"], workers=workers, manager_team_id=saved.get("manager_team_id")
    )
    career.world = world_from_data(saved["world"])
    career.pre_contracts = {
        pid: PreContract(item["team_id"], item["wage"], item["seasons"])
        for pid, item in saved["pre_contracts"].items()
    }
    career.circuit = _circuit_from_data(saved["circuit"])
    career.circuit_history = [_circuit_from_data(item) for item in saved["circuit_history"]]
    regions = {team.id: team.region for team in career.world.teams.values()}
    career.runners = []
    for item in saved["runners"]:
        runner = EventRunner(
            career.circuit_rules.event(item["event"]),
            item["group"],
            list(item["seeded"]),
            regions,
            history=[[Outcome(**o) for o in round_] for round_ in item["history"]],
        )
        runner.start()
        career.runners.append(runner)
    career.participants = {event: set(ids) for event, ids in saved["participants"].items()}
    career.summaries = [SeasonSummary(**summary) for summary in saved["summaries"]]
    career.rating_baseline = saved["rating_baseline"]
    career.retired_this_season = [career.world.players[pid] for pid in saved["retired_this_season"]]
    if saved.get("finance") is None:  # a save from before club finances
        career.finance = money.init_finance(
            career.world,
            career.sponsors,
            career.rules.finance,
            rng_for(career.seed, "finance", "init"),
        )
    else:
        career.finance = _finance_from_data(saved["finance"])
    if saved.get("staff") is None:  # a save from before staff
        assert data.names is not None
        career.staff = init_staff(
            career.world, data.names, career.rules.staff, rng_for(career.seed, "staff", "init")
        )
        if career.manager_team_id is not None:
            crew.take_snapshot(career.staff, career.world, career.manager_team_id)
    else:
        career.staff = _staff_from_data(saved["staff"])
    career.match_log = [MatchLog(**entry) for entry in saved.get("match_log", [])]
    career.day = saved.get("day", 0)
    career.inbox = [
        InboxMessage(
            id=item["id"],
            season=item["season"],
            week=item["week"],
            day=item["day"],
            folder=Folder(item["folder"]),
            sender=item["sender"],
            subject=item["subject"],
            body=item["body"],
            read=item["read"],
            stops=item["stops"],
        )
        for item in saved.get("inbox", [])
    ]
    career.next_message_id = saved.get("next_message_id", len(career.inbox) + 1)
    career.hints = saved.get("hints", True)
    career.seen_hints = set(saved.get("seen_hints", []))
    if saved.get("board") is not None:
        career.board = _board_from_data(saved["board"])
    return career


def save_career(career: Career, path: Path) -> None:
    write_json(path, career_to_data(career))


def load_career(data: DataSet, path: Path, *, workers: int = 1) -> Career:
    return career_from_data(data, read_json(path), workers=workers)
