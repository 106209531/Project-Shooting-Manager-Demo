"""Export JSON Schemas for every data file type to docs/schemas/.

Usage: uv run python tools/export_schemas.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from pydantic import TypeAdapter

from tacsim.schema.content import AgentSchema, MapSchema, PlayerSchema, TeamSchema
from tacsim.schema.tuning import TuningSchema

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "docs" / "schemas"

LIST_FILES: dict[str, TypeAdapter[list[Any]]] = {
    "agents": TypeAdapter(list[AgentSchema]),
    "maps": TypeAdapter(list[MapSchema]),
    "players": TypeAdapter(list[PlayerSchema]),
    "teams": TypeAdapter(list[TeamSchema]),
}


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    schemas: dict[str, dict[str, Any]] = {
        name: adapter.json_schema() for name, adapter in LIST_FILES.items()
    }
    schemas["tuning"] = TuningSchema.model_json_schema()
    for name, schema in sorted(schemas.items()):
        path = OUTPUT_DIR / f"{name}.schema.json"
        path.write_text(json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
