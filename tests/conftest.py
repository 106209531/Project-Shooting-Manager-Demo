from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import pytest
from hypothesis import settings

from tacsim.models.runtime import GameContent, TeamProfile
from tacsim.schema.convert import build_content, build_teams
from tacsim.schema.loader import validate_data_dir

# CI runs with derandomize=True so property tests never flake between runs.
settings.register_profile("ci", derandomize=True, max_examples=200, deadline=None)
settings.register_profile("dev", max_examples=100, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@dataclass(frozen=True, slots=True)
class World:
    content: GameContent
    teams: dict[str, TeamProfile]


@pytest.fixture(scope="session")
def world() -> World:
    report = validate_data_dir(DATA_DIR)
    assert report.ok, report.errors
    return World(content=build_content(report.data), teams=build_teams(report.data))
