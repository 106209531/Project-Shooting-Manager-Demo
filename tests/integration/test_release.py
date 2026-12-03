"""M8: version, data and save locations, the self-test, the guide, the name check, the
license list, and the automated playtest."""

from __future__ import annotations

import asyncio
import sys
import tomllib
from pathlib import Path

import pytest
from textual.widgets import Button, Static

import tacsim
from tacsim.career.guide import LETTERS, PAGE_HINTS
from tacsim.career.persistence import career_from_data, career_to_data
from tacsim.career.season import Career
from tacsim.models.inbox import Folder
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.ui import paths
from tacsim.ui.app import TacsimApp, check
from tacsim.ui.hub_screen import HubScreen

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
sys.path.insert(0, str(ROOT / "tools"))

import ip_check  # noqa: E402 - tools are not a package
import licenses  # noqa: E402
import playtest  # noqa: E402


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def test_version_matches_the_project_file() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == tacsim.__version__


def test_data_and_save_locations(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    assert paths.data_dir() == DATA_DIR
    monkeypatch.setenv("ZPC_DATA_DIR", str(tmp_path / "data"))
    assert paths.data_dir() == tmp_path / "data"
    monkeypatch.setenv("ZPC_SAVE_DIR", str(tmp_path / "saves"))
    assert paths.save_path() == tmp_path / "saves" / paths.SAVE_NAME
    monkeypatch.setattr(paths, "legacy_save_path", lambda: tmp_path / "old" / paths.SAVE_NAME)
    assert paths.save_to_load() is None
    (tmp_path / "old").mkdir()
    (tmp_path / "old" / paths.SAVE_NAME).write_text("{}", encoding="utf-8")
    assert paths.save_to_load() == tmp_path / "old" / paths.SAVE_NAME
    (tmp_path / "saves").mkdir()
    (tmp_path / "saves" / paths.SAVE_NAME).write_text("{}", encoding="utf-8")
    assert paths.save_to_load() == tmp_path / "saves" / paths.SAVE_NAME
    assert "ZPC Manager" in str(paths.user_data_dir()) or "zpc-manager" in str(
        paths.user_data_dir()
    )


def test_self_check_passes(capsys: pytest.CaptureFixture[str]) -> None:
    assert check(days=3) == 0
    assert "OK" in capsys.readouterr().out


def test_new_careers_get_the_guide_letters(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id="t_0012")
    letters = [m for m in career.inbox if m.folder is Folder.GUIDE]
    assert len(letters) == len(LETTERS)
    assert not any(m.stops for m in letters)
    loaded = career_from_data(data, career_to_data(career))
    assert len(loaded.inbox) == len(career.inbox)  # no second set of letters
    assert Career(data, 1).inbox == []  # no manager, no letters


def test_guide_page_and_hints(data: DataSet) -> None:
    asyncio.run(_guide(data))


async def _guide(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        career = hub.career
        hub.show_page("squad")
        await pilot.pause()
        assert PAGE_HINTS["squad"] in str(hub.query_one("#message", Static).render())
        assert "squad" in career.seen_hints
        hub._message("")  # pyright: ignore[reportPrivateUsage]
        hub.show_page("home")
        hub.show_page("squad")
        await pilot.pause()
        assert PAGE_HINTS["squad"] not in str(hub.query_one("#message", Static).render())
        hub.show_page("guide")
        await pilot.pause()
        assert "Welcome" in str(hub.query_one("#guide_text", Static).render())
        hub.query_one("#guide_hints", Button).press()
        await pilot.pause()
        assert not career.hints
        hub.show_page("staff")
        await pilot.pause()
        assert "staff" not in career.seen_hints


def test_no_data_name_matches_another_game() -> None:
    assert ip_check.scan() == []


def test_the_name_check_finds_a_listed_name(monkeypatch: pytest.MonkeyPatch) -> None:
    # Pretend one of our own map names were on the list: the scan must find it.
    monkeypatch.setattr(ip_check, "BLOCKED", frozenset({ip_check.digest("glassmere")}))
    assert any("Glassmere" in line for line in ip_check.scan())


def test_shipped_libraries_have_permissive_licenses() -> None:
    names = {dist.metadata["Name"].lower() for dist in licenses.runtime_tree()}
    assert {"textual", "pydantic", "rich"} <= names
    assert licenses.problems() == []


def test_playtest_bot_runs_without_problems(data: DataSet) -> None:
    bot = playtest.Playtest(data, 2, "t_0012")
    for _ in range(8 * 7):
        if bot.career.day == 0:
            bot.manage()
        bot.career.advance_day()
        if bot.career.day == 0:
            bot.check()
    bot.save_and_reload()
    assert bot.problems == []
    assert bot.actions
