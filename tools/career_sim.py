"""Headless multi-season career: checks that the world stays stable over time.

Usage:
  uv run python tools/career_sim.py --seasons 20            # the M4 validation run
  uv run python tools/career_sim.py --seasons 3 --workers 1

Pass conditions (docs/management.md section 5.2):
  - the global average starter rating (mean of the four regions) stays within 0.50 of
    its starting value every season (no long-run inflation or deflation)
  - each region's 3-season rolling average stays within 0.75 of its starting value
    (regions may have stronger and weaker eras, but not extreme swings)
  - the active player pool stays within 90-110% of its starting size
  - every region keeps at least 72 players
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from pathlib import Path

from tacsim.career.season import Career, pool_by_region, starter_means
from tacsim.schema.loader import validate_data_dir

REPO_ROOT = Path(__file__).resolve().parent.parent
GLOBAL_TOLERANCE = 0.50
REGION_TOLERANCE = 0.75
ROLLING_SEASONS = 3


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a headless multi-season career.")
    parser.add_argument("--seasons", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 1)
    parser.add_argument("--maps-per-week", type=int, default=2)
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    args = parser.parse_args(argv)

    report = validate_data_dir(args.data_dir)
    if not report.ok:
        print("data is invalid:\n" + "\n".join(report.errors))
        return 1

    career = Career(report.data, args.seed, maps_per_week=args.maps_per_week, workers=args.workers)
    world = career.world
    start_means = starter_means(world)
    start_global = statistics.fmean(start_means.values())
    history: dict[str, list[float]] = {region: [] for region in start_means}
    start_pool = len(world.active_players())
    min_region = career.rules.youth_intake.region_min_players
    failures: list[str] = []
    started = time.perf_counter()

    header = (
        f"{'season':>6} {'pool':>5} {'retire':>6} {'intake':>6} {'sign':>5} {'age':>5} "
        f"{'pot+-':>6} " + " ".join(f"{region:>6}" for region in start_means)
    )
    print(f"start: pool {start_pool}, starter means {start_means}")
    print(header)
    try:
        for _ in range(args.seasons):
            summary = career.run_seasons(1)[-1]
            pool = len(world.active_players())
            means = starter_means(world)
            ages = [player.age for player in world.active_players()]
            spread = (
                statistics.pstdev(summary.potential_changes) / 100
                if summary.potential_changes
                else 0
            )
            print(
                f"{summary.season:>6} {pool:>5} {summary.retirements:>6} {summary.intake:>6} "
                f"{summary.signings:>5} {statistics.fmean(ages):>5.1f} {spread:>6.2f} "
                + " ".join(f"{means[region]:>6.2f}" for region in start_means)
            )
            global_mean = statistics.fmean(means.values())
            if abs(global_mean - start_global) > GLOBAL_TOLERANCE:
                failures.append(f"{summary.season}: global starter mean {global_mean:.2f} drifted")
            for region, value in means.items():
                history[region].append(value)
                rolling = statistics.fmean(history[region][-ROLLING_SEASONS:])
                if abs(rolling - start_means[region]) > REGION_TOLERANCE:
                    failures.append(
                        f"{summary.season}: {region} rolling starter mean {rolling:.2f} drifted"
                    )
            if not 0.9 * start_pool <= pool <= 1.1 * start_pool:
                failures.append(f"{summary.season}: pool {pool} outside 90-110% of {start_pool}")
            for region, count in pool_by_region(world).items():
                if count < min_region:
                    failures.append(f"{summary.season}: {region} has only {count} players")
    finally:
        career.close()

    elapsed = time.perf_counter() - started
    print(
        f"\n{args.seasons} seasons in {elapsed:.0f}s; final pool by region {pool_by_region(world)}"
    )
    if failures:
        print(f"FAIL ({len(failures)}):")
        for failure in failures[:20]:
            print(f"  {failure}")
        return 1
    print("PASS: ratings, pool size, and regional minimums stayed within limits")
    return 0


if __name__ == "__main__":
    sys.exit(main())
