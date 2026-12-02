"""Save and load a whole career (world plus circuit, events in progress, summaries).

An event in progress is stored as its seeding and the outcomes played so far; loading
rebuilds the bracket generator and replays those outcomes, so play continues exactly
as if the game had never stopped.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from tacsim.career.season import Career, EventRunner, SeasonSummary
from tacsim.competition.events import SeasonCircuit
from tacsim.competition.formats import Outcome
from tacsim.management.contracts import PreContract
from tacsim.save.world_io import read_json, unwrap, world_from_data, world_to_data, wrap, write_json
from tacsim.schema.loader import DataSet


def _circuit_to_data(circuit: SeasonCircuit) -> dict[str, Any]:
    return asdict(circuit)


def _circuit_from_data(data: dict[str, Any]) -> SeasonCircuit:
    return SeasonCircuit(
        season=data["season"],
        placements={event: dict(groups) for event, groups in data["placements"].items()},
        points=dict(data["points"]),
        previous_points=dict(data["previous_points"]),
    )


def career_to_data(career: Career) -> dict[str, Any]:
    return wrap(
        {
            "seed": career.seed,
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
        }
    )


def career_from_data(data: DataSet, saved: dict[str, Any], *, workers: int = 1) -> Career:
    """Rebuild a career. ``data`` must be the same game data the save was made with."""
    saved = unwrap(saved)
    career = Career(data, saved["seed"], workers=workers)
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
    return career


def save_career(career: Career, path: Path) -> None:
    write_json(path, career_to_data(career))


def load_career(data: DataSet, path: Path, *, workers: int = 1) -> Career:
    return career_from_data(data, read_json(path), workers=workers)
