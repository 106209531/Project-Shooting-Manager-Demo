"""Generate data/teams.json and data/players.json from the name pools and agents.

Usage: uv run python tools/generate_world.py [--seed N] [--data-dir DIR] [--check]

The output is fully determined by the seed. With --check the files are not written;
instead the command fails if the committed files differ from a fresh generation.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from tacsim.schema.loader import PLAYERS_FILE, TEAMS_FILE, validate_data_dir
from tacsim.worldgen.generator import DEFAULT_SEED, generate_world, prospect_profile

REPO_ROOT = Path(__file__).resolve().parent.parent


def render(items: list[dict[str, Any]]) -> str:
    return json.dumps(items, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate teams and players.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--check", action="store_true", help="verify committed files only")
    args = parser.parse_args(argv)

    report = validate_data_dir(args.data_dir, require_world=False)
    data = report.data
    if data.names is None or not data.agents or data.tournaments is None or data.rules is None:
        for error in report.errors:
            print(f"error: {error}")
        print("cannot generate: name pools, agents, or tournaments failed to load")
        return 1

    world = generate_world(
        data.names,
        data.agents,
        seed=args.seed,
        teams_per_region=data.tournaments.teams_per_region,
        prospects=prospect_profile(data.rules),
    )
    outputs = {TEAMS_FILE: render(world.teams), PLAYERS_FILE: render(world.players)}

    if args.check:
        stale = [
            name
            for name, text in outputs.items()
            if not (args.data_dir / name).is_file()
            or (args.data_dir / name).read_text(encoding="utf-8") != text
        ]
        if stale:
            print(f"out of date (run tools/generate_world.py): {', '.join(stale)}")
            return 1
        print(f"up to date (seed {args.seed})")
        return 0

    for name, text in outputs.items():
        (args.data_dir / name).write_text(text, encoding="utf-8", newline="\n")
    contracted = sum(1 for player in world.players if player["contract"] is not None)
    prospects = sum(1 for player in world.players if player["age"] < 18)
    free_agents = len(world.players) - contracted - prospects
    print(
        f"seed {args.seed}: {len(world.teams)} teams, {len(world.players)} players "
        f"({contracted} contracted, {free_agents} free agents, {prospects} prospects)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
