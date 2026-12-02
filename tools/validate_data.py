"""Validate every file in data/ against its schema and check cross-file references.

Usage: uv run python tools/validate_data.py [--data-dir DIR]
Exit code 0 when valid, 1 otherwise.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from tacsim.schema.loader import validate_data_dir

REPO_ROOT = Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--data-dir", type=Path, default=REPO_ROOT / "data")
    args = parser.parse_args(argv)

    report = validate_data_dir(args.data_dir)
    for note in report.notes:
        print(f"note:  {note}")
    for error in report.errors:
        print(f"error: {error}")

    data = report.data
    print(
        f"checked: tuning={'yes' if data.tuning else 'no'} agents={len(data.agents)} "
        f"maps={len(data.maps)} players={len(data.players)} teams={len(data.teams)}"
    )
    print("OK" if report.ok else f"FAILED ({len(report.errors)} errors)")
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
