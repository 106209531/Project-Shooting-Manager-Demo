"""Headless balance simulation: many AI maps, then a report against the targets.

Usage:
  uv run python tools/balance_sim.py                       # 10,000 + 10,000 maps, seed 1
  uv run python tools/balance_sim.py --matches 2000 --seed 7 --workers 4
  uv run python tools/balance_sim.py --strict              # exit 1 if any check fails

Each run plays N maps with AI-chosen agents (pick rates, maps, favorites, length)
and N controlled maps with random agents (agent win rates without team-strength bias).
80% of maps pair teams from the same region (league play), the rest across regions.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

from tacsim.analysis.balance import render_markdown, summarize
from tacsim.analysis.runner import BalanceWorld, run_balance
from tacsim.schema.convert import build_content, build_teams
from tacsim.schema.loader import validate_data_dir

REPO_ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the headless balance simulation.")
    parser.add_argument("--matches", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    parser.add_argument("--out", type=Path, default=None, help="markdown report path")
    parser.add_argument("--strict", action="store_true", help="exit 1 if a check fails")
    args = parser.parse_args(argv)

    loaded = validate_data_dir(args.data_dir)
    if not loaded.ok:
        print("data is invalid:\n" + "\n".join(loaded.errors))
        return 1
    content = build_content(loaded.data)
    teams = build_teams(loaded.data)
    world = BalanceWorld(
        content=content,
        teams=tuple(teams[key] for key in sorted(teams)),
        regions={team.id: team.region.value for team in loaded.data.teams},
        seed=args.seed,
    )

    started = time.perf_counter()
    records, controlled = run_balance(world, args.matches, args.workers)
    elapsed = time.perf_counter() - started

    report = summarize(
        records,
        sorted(content.agents),
        {map_id: game_map.attacker_bias for map_id, game_map in content.maps.items()},
        controlled,
    )
    title = f"Balance report (seed {args.seed}, {args.matches} maps)"
    text = render_markdown(report, title=title)
    out = args.out or REPO_ROOT / "reports" / f"balance_seed{args.seed}_{args.matches}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")

    print(text)
    total = 2 * args.matches
    rate = total / elapsed if elapsed else 0.0
    print(f"simulated {total} maps in {elapsed:.1f}s ({rate:.0f} maps/s, {args.workers} workers)")
    print(f"report written to {out}")
    return 1 if args.strict and not report.passed else 0


if __name__ == "__main__":
    sys.exit(main())
