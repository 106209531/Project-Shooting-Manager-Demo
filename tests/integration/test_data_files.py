from __future__ import annotations

from pathlib import Path

from tacsim.schema.loader import validate_data_dir

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def test_repository_data_is_valid() -> None:
    report = validate_data_dir(DATA_DIR)
    assert report.errors == []
    assert report.data.tuning is not None
    assert report.data.agents
    assert report.data.maps


def test_tuning_matches_documented_ruleset() -> None:
    # docs/formulas.md sections 2-4 (Valorant ruleset values).
    tuning = validate_data_dir(DATA_DIR).data.tuning
    assert tuning is not None
    assert tuning.economy.round_win == 3000
    assert tuning.economy.loss_streak == [1900, 2400, 2900]
    assert tuning.economy.cap == 9000
    assert tuning.round.round_clock_s == 100
    assert tuning.round.beacon_timer_s == 45
    assert tuning.match.rounds_to_win == 13
