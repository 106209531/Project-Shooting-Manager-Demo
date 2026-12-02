"""Run many AI maps, optionally in parallel, for balance analysis.

Lives in the package (not in tools/) so worker processes can import it on platforms
that spawn new interpreters (Windows, macOS). Each map's pairing and simulation come
from seeds derived from its index, so results do not depend on the worker count.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from multiprocessing import Pool

from tacsim.ai.quick_match import play_ai_match
from tacsim.analysis.balance import MatchRecord, make_record
from tacsim.core.seeds import rng_for
from tacsim.models.runtime import GameContent, TeamProfile

SAME_REGION_PERCENT = 80


@dataclass(frozen=True, slots=True)
class BalanceWorld:
    content: GameContent
    teams: tuple[TeamProfile, ...]  # sorted by id
    regions: Mapping[str, str]  # team id -> region code
    seed: int


_world: BalanceWorld | None = None


def _init(world: BalanceWorld) -> None:
    global _world  # noqa: PLW0603 - per-process cache for pool workers
    _world = world


def play_task(world: BalanceWorld, index: int, *, controlled: bool) -> MatchRecord:
    """Play map ``index``. ``controlled`` maps use random agents (agent win rates)."""
    teams, regions = world.teams, world.regions
    picker = rng_for(world.seed, "balance", "controlled" if controlled else "pair", index)
    home = teams[picker.randbelow(len(teams))]
    if picker.randbelow(100) < SAME_REGION_PERCENT:
        pool = [t for t in teams if t is not home and regions[t.id] == regions[home.id]]
    else:
        pool = [t for t in teams if regions[t.id] != regions[home.id]]
    away = pool[picker.randbelow(len(pool))]
    map_ids = sorted(world.content.maps)
    map_id = map_ids[picker.randbelow(len(map_ids))]
    stream = "controlled_match" if controlled else "match"
    rng = rng_for(world.seed, "balance", stream, index)
    result = play_ai_match(
        world.content, home, away, map_id=map_id, rng=rng, random_agents=controlled
    )
    return make_record(result, home, away)


def _pool_task(task: tuple[int, bool]) -> MatchRecord:
    assert _world is not None, "worker not initialized"
    return play_task(_world, task[0], controlled=task[1])


def run_balance(
    world: BalanceWorld, matches: int, workers: int
) -> tuple[list[MatchRecord], list[MatchRecord]]:
    """Return (AI-agent maps, random-agent maps), ``matches`` of each."""
    tasks: Sequence[tuple[int, bool]] = [
        *((index, False) for index in range(matches)),
        *((index, True) for index in range(matches)),
    ]
    if workers <= 1:
        played = [play_task(world, index, controlled=controlled) for index, controlled in tasks]
    else:
        chunk = max(1, len(tasks) // (workers * 8))
        with Pool(workers, _init, (world,)) as pool:
            played = pool.map(_pool_task, tasks, chunksize=chunk)
    return played[:matches], played[matches:]
