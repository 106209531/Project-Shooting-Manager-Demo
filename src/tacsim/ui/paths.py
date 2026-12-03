"""Where the game finds its data and keeps its saves, wherever it runs from.

Data (first match wins):
1. ``ZPC_DATA_DIR`` if set;
2. the folder bundled into a packaged build (PyInstaller);
3. ``tacsim/_data`` inside an installed wheel;
4. ``data/`` in a source checkout.

Saves live in the user's own data folder (``ZPC_SAVE_DIR`` overrides it), so a packaged
game never writes next to its program files. A save from a source checkout's ``saves/``
folder is still found when there is no newer one.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import tacsim

APP_FOLDER = "ZPC Manager"
APP_SLUG = "zpc-manager"
SAVE_NAME = "career.json"
PACKAGE_DIR = Path(tacsim.__file__).resolve().parent
REPO_ROOT = PACKAGE_DIR.parents[1]


def data_dir() -> Path:
    override = os.environ.get("ZPC_DATA_DIR")
    if override:
        return Path(override)
    bundle = getattr(sys, "_MEIPASS", None)
    if bundle is not None:
        return Path(bundle) / "data"
    installed = PACKAGE_DIR / "_data"
    if installed.is_dir():
        return installed
    return REPO_ROOT / "data"


def user_data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
        return base / APP_FOLDER
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_FOLDER
    base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / APP_SLUG


def save_path() -> Path:
    override = os.environ.get("ZPC_SAVE_DIR")
    folder = Path(override) if override else user_data_dir() / "saves"
    return folder / SAVE_NAME


def legacy_save_path() -> Path:
    """Where source checkouts kept the save before 0.1.0."""
    return REPO_ROOT / "saves" / SAVE_NAME


def save_to_load() -> Path | None:
    """The save the Load button opens: the user's save, else an old checkout save."""
    for path in (save_path(), legacy_save_path()):
        if path.is_file():
            return path
    return None
