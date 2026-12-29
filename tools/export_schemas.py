"""Export JSON Schemas for every data file type to docs/schemas/.

Usage: uv run python tools/export_schemas.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel, TypeAdapter

from tacsim.schema.circuit import TournamentsSchema
from tacsim.schema.content import AgentSchema, MapSchema, PlayerSchema, TeamSchema
from tacsim.schema.equipment import AgentMatchupsSchema, ShieldSchema, WeaponSchema
from tacsim.schema.rules import RulesSchema
from tacsim.schema.tuning import TuningSchema
from tacsim.schema.world import NamePoolsSchema, RandomEventSchema, SponsorSchema

REPO_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = REPO_ROOT / "docs" / "schemas"

LIST_FILES: dict[str, TypeAdapter[list[Any]]] = {
    "agents": TypeAdapter(list[AgentSchema]),
    "maps": TypeAdapter(list[MapSchema]),
    "players": TypeAdapter(list[PlayerSchema]),
    "teams": TypeAdapter(list[TeamSchema]),
    "weapons": TypeAdapter(list[WeaponSchema]),
    "shields": TypeAdapter(list[ShieldSchema]),
    "sponsors": TypeAdapter(list[SponsorSchema]),
    "events": TypeAdapter(list[RandomEventSchema]),
}

OBJECT_FILES: dict[str, type[BaseModel]] = {
    "tuning": TuningSchema,
    "agent_matchups": AgentMatchupsSchema,
    "tournaments": TournamentsSchema,
    "name_pools": NamePoolsSchema,
    "rules": RulesSchema,
}


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    schemas: dict[str, dict[str, Any]] = {
        name: adapter.json_schema() for name, adapter in LIST_FILES.items()
    }
    for name, model in OBJECT_FILES.items():
        schemas[name] = model.model_json_schema()
    for name, schema in sorted(schemas.items()):
        path = OUTPUT_DIR / f"{name}.schema.json"
        path.write_text(
            json.dumps(schema, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
        print(f"wrote {path.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
