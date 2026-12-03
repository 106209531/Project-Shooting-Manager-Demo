"""Build a ready-to-run ZPC Manager folder with PyInstaller and zip it.

    uv sync --group release
    uv run --group release python tools/build_release.py            # build, test, zip
    uv run --group release python tools/build_release.py --no-zip   # folder only

The zip lands in ``dist/`` as ``zpc-manager-<version>-<platform>.zip`` and holds the
program folder plus README, LICENSE, and THIRD_PARTY_NOTICES. The build runs the
program's ``--check`` self-test before zipping and fails if it does not pass.
"""

from __future__ import annotations

import argparse
import importlib
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tacsim import __version__  # noqa: E402 - after the path fix

NAME = "zpc-manager"
WORK = ROOT / "build" / "release"
DIST = ROOT / "dist"
EXTRA_FILES = ("README.md", "LICENSE", "THIRD_PARTY_NOTICES.md")


def platform_tag() -> str:
    system = {"win32": "windows", "darwin": "macos"}.get(sys.platform, "linux")
    machine = platform.machine().lower().replace("amd64", "x86_64").replace("aarch64", "arm64")
    return f"{system}-{machine}"


def build() -> Path:
    # Only installed with the "release" dependency group, so it is imported by name.
    pyinstaller = importlib.import_module("PyInstaller.__main__")
    shutil.rmtree(WORK, ignore_errors=True)
    pyinstaller.run(
        [
            str(ROOT / "packaging" / "launcher.py"),
            "--name",
            NAME,
            "--onedir",
            "--console",
            "--noconfirm",
            "--clean",
            "--paths",
            str(ROOT / "src"),
            "--add-data",
            f"{ROOT / 'data'}{os.pathsep}data",
            "--collect-data",
            "textual",
            "--collect-submodules",
            "textual",  # widgets are imported lazily by name
            "--collect-submodules",
            "rich",
            "--collect-submodules",
            "tacsim",
            "--distpath",
            str(WORK / "dist"),
            "--workpath",
            str(WORK / "work"),
            "--specpath",
            str(WORK),
        ]
    )
    return WORK / "dist" / NAME


def self_test(folder: Path) -> None:
    program = folder / (NAME + (".exe" if sys.platform == "win32" else ""))
    env = {**os.environ, "ZPC_SAVE_DIR": str(WORK / "test-saves")}
    result = subprocess.run(
        [str(program), "--check"], capture_output=True, text=True, env=env, check=False
    )
    print(result.stdout.strip())
    if result.returncode != 0:
        print(result.stderr)
        raise SystemExit(f"self-test failed with exit code {result.returncode}")


def package(folder: Path) -> Path:
    for name in EXTRA_FILES:
        source = ROOT / name
        if source.is_file():
            shutil.copy2(source, folder / name)
    DIST.mkdir(exist_ok=True)
    archive = DIST / f"{NAME}-{__version__}-{platform_tag()}.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zipped:
        for path in sorted(folder.rglob("*")):
            if path.is_file():
                zipped.write(path, Path(NAME) / path.relative_to(folder))
    return archive


def main() -> None:
    parser = argparse.ArgumentParser(description="Build a ready-to-run ZPC Manager zip.")
    parser.add_argument("--no-zip", action="store_true", help="build and test only")
    args = parser.parse_args()
    folder = build()
    self_test(folder)
    if not args.no_zip:
        print(f"wrote {package(folder)}")


if __name__ == "__main__":
    main()
