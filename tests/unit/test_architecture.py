"""Enforce the dependency rules in CLAUDE.md section 5 by scanning imports."""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parents[2] / "src" / "tacsim"

ALLOWED: dict[str, set[str]] = {
    "core": set(),
    "models": {"core"},
    "schema": {"models", "core"},
    "sim": {"models", "core"},
    "management": {"models", "core"},
    "competition": {"sim", "models", "core"},
    "events": {"management", "models", "core"},
    "ai": {"management", "sim", "models", "core"},
    "save": {"schema", "models", "core"},
    "ui": {
        "career",
        "ai",
        "management",
        "competition",
        "events",
        "sim",
        "models",
        "core",
        "save",
        "schema",
    },
    "worldgen": {"schema", "models", "core"},
    "analysis": {"ai", "sim", "models", "core"},
    "career": {
        "ai",
        "events",
        "management",
        "competition",
        "sim",
        "worldgen",
        "schema",
        "save",
        "models",
        "core",
    },
}

# Layers that must stay free of Pydantic (runtime state uses plain dataclasses).
NO_PYDANTIC = {"core", "models", "sim", "management", "competition", "ai", "events", "analysis"}
BANNED_MODULES = {"random", "secrets", "numpy.random"}


def imported_modules(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    modules: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.append(node.module)
    return modules


def layer_files() -> list[tuple[str, Path]]:
    return [
        (layer, path)
        for layer in sorted(ALLOWED)
        for path in sorted((PACKAGE_ROOT / layer).rglob("*.py"))
    ]


def test_every_layer_exists() -> None:
    for layer in ALLOWED:
        assert (PACKAGE_ROOT / layer / "__init__.py").is_file(), layer


@pytest.mark.parametrize(("layer", "path"), layer_files(), ids=str)
def test_layer_imports(layer: str, path: Path) -> None:
    for module in imported_modules(path):
        top = module.split(".")
        if top[0] == "tacsim" and len(top) > 1 and top[1] in ALLOWED:
            target = top[1]
            assert target == layer or target in ALLOWED[layer], (
                f"{path.relative_to(PACKAGE_ROOT)} imports tacsim.{target}, "
                f"but '{layer}' may only import {sorted(ALLOWED[layer])}"
            )
        assert module not in BANNED_MODULES, f"{path.name} imports banned module {module}"
        if layer in NO_PYDANTIC:
            assert top[0] != "pydantic", f"{path.name}: pydantic is boundary-only"
        assert top[0] != "tools", f"{path.name}: src must never import tools"
