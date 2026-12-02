"""Balance runner and tool smoke tests (the full 10,000-map run is a manual step)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

from tacsim.analysis.runner import BalanceWorld, run_balance
from tests.conftest import World

TOOL = Path(__file__).resolve().parents[2] / "tools" / "balance_sim.py"


def balance_world(world: World) -> BalanceWorld:
    teams = tuple(world.teams[key] for key in sorted(world.teams))
    regions = {team.id: f"R{(int(team.id[2:]) - 1) // 12}" for team in teams}
    return BalanceWorld(content=world.content, teams=teams, regions=regions, seed=5)


def test_results_do_not_depend_on_worker_count(world: World) -> None:
    single = run_balance(balance_world(world), 12, workers=1)
    parallel = run_balance(balance_world(world), 12, workers=2)
    assert single == parallel
    assert len(single[0]) == len(single[1]) == 12


def load_tool() -> ModuleType:
    spec = importlib.util.spec_from_file_location("balance_sim_tool", TOOL)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["balance_sim_tool"] = module
    spec.loader.exec_module(module)
    return module


def test_tool_writes_a_report(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    assert load_tool().main(["--matches", "20", "--workers", "1", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert "## Checks" in text
    assert "Matches: 20" in text
