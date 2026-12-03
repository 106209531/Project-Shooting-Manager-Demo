"""Player training plans and the shared ticket takings."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from tacsim.career import manager
from tacsim.career.persistence import career_from_data, career_to_data
from tacsim.career.season import Career
from tacsim.core.seeds import rng_for
from tacsim.management import finance as money
from tacsim.management.contracts import RuleViolationError
from tacsim.management.development import (
    default_plan,
    plan_effects,
    prune_plans,
    weekly_condition,
    weekly_development,
)
from tacsim.models.finance import Category
from tacsim.models.world import TrainingPlan
from tacsim.save.world_io import SAVE_VERSION, unwrap
from tacsim.schema.loader import DataSet, validate_data_dir

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MANAGER = "t_0012"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def _young(career: Career) -> str:
    """A young starter of the manager's team, with room to grow."""
    team = manager.my_team(career)
    world = career.world
    return min(team.senior, key=lambda pid: (world.players[pid].age, pid))


def test_plan_rules_are_checked(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id=MANAGER)
    player_id = _young(career)
    with pytest.raises(RuleViolationError, match="add up to 100"):
        manager.set_training_plan(career, [player_id], TrainingPlan((), 50, 30, 30))
    too_many = TrainingPlan(("aim", "reflexes", "clutch", "utility"), 75, 25, 0)
    with pytest.raises(RuleViolationError, match="at most"):
        manager.set_training_plan(career, [player_id], too_many)
    outsider = next(p.id for p in career.world.active_players() if p.contract is None)
    with pytest.raises(RuleViolationError, match="not your player"):
        manager.set_training_plan(career, [outsider], default_plan(career.rules.training))
    plan = manager.apply_training_preset(career, [player_id], "mechanics")
    assert manager.training_plan(career, player_id) == plan
    assert plan.attributes == ("aim", "reflexes", "clutch")


def test_default_plan_matches_no_plan(data: DataSet) -> None:
    """AI teams have no plans: giving everyone the default changes nothing."""
    plain = Career(data, 2, manager_team_id=MANAGER)
    planned = Career(data, 2, manager_team_id=MANAGER)
    team = manager.my_team(planned)
    default = default_plan(planned.rules.training)
    manager.set_training_plan(planned, [*team.senior, *team.academy], default)
    for career in (plain, planned):
        rng = rng_for(career.seed, "test", "development")
        weekly_development(career.world, rng, career.rules)
        weekly_condition(career.world, career.rules)
    for player_id in team.senior:
        assert plain.world.players[player_id].ratings == planned.world.players[player_id].ratings
        assert plain.world.players[player_id].fatigue == planned.world.players[player_id].fatigue


def _grow(career: Career, player_id: str, plan: TrainingPlan, weeks: int) -> dict[str, int]:
    manager.set_training_plan(career, [player_id], plan)
    player = career.world.players[player_id]
    player.potential = player.average + 600  # plenty of room to grow
    start = dict(player.ratings)
    for week in range(weeks):
        weekly_development(career.world, rng_for(career.seed, "test", week), career.rules)
    return {name: player.ratings[name] - start[name] for name in start}


def test_practice_and_focus_change_growth(data: DataSet) -> None:
    weeks = 20
    low = Career(data, 3, manager_team_id=MANAGER)
    high = Career(data, 3, manager_team_id=MANAGER)
    focus = Career(data, 3, manager_team_id=MANAGER)
    player_id = _young(low)
    slow = _grow(low, player_id, TrainingPlan((), 20, 80, 0), weeks)
    fast = _grow(high, player_id, TrainingPlan((), 100, 0, 0), weeks)
    aimed = _grow(focus, player_id, TrainingPlan(("aim",), 75, 25, 0), weeks)
    assert sum(fast.values()) > sum(slow.values())
    assert aimed["aim"] > fast["aim"] * 75 // 100  # +50% at 75 practice beats 100 practice
    assert aimed["aim"] > aimed["reflexes"]


def test_rest_recovers_and_practice_strains(data: DataSet) -> None:
    career = Career(data, 4, manager_team_id=MANAGER)
    rules = career.rules
    team = manager.my_team(career)
    rester, grinder = team.roster[0], team.roster[1]
    manager.set_training_plan(career, [rester], TrainingPlan((), 30, 70, 0))
    manager.set_training_plan(career, [grinder], TrainingPlan((), 100, 0, 0))
    for player_id in (rester, grinder):
        career.world.players[player_id].fatigue = 50
    weekly_condition(career.world, rules)
    rest_effects = plan_effects(TrainingPlan((), 30, 70, 0), 0, rules)
    assert career.world.players[rester].fatigue == 50 - rest_effects.recovery
    assert career.world.players[grinder].fatigue > 50  # no rest, extra practice


def test_streams_pay_and_add_fans(data: DataSet) -> None:
    career = Career(data, 5, manager_team_id=MANAGER)
    team = manager.my_team(career)
    finance = career.finance.teams[team.id]
    fans, funds = finance.fans, team.funds
    manager.set_training_plan(career, team.roster, TrainingPlan((), 55, 20, 25))
    results = money.weekly_streams(career.finance, career.world, career.rules.training)
    income, gained = results[team.id]
    expected = plan_effects(TrainingPlan((), 55, 20, 25), fans, career.rules)
    assert income == expected.stream_income * len(team.roster)
    assert gained == expected.stream_fans * len(team.roster)
    assert team.funds == funds + income
    assert finance.fans == fans + gained
    assert finance.month[Category.STREAMS.value] == income
    assert set(results) == {team.id}  # AI teams do not stream


def test_plans_leave_with_the_player_and_survive_saves(data: DataSet) -> None:
    career = Career(data, 6, manager_team_id=MANAGER)
    team = manager.my_team(career)
    plan = TrainingPlan(("utility", "clutch"), 60, 30, 10)
    manager.set_training_plan(career, team.senior, plan)
    loaded = career_from_data(data, career_to_data(career))
    assert manager.training_plan(loaded, team.senior[0]) == plan
    leaver = team.bench[0]
    team.bench.remove(leaver)
    prune_plans(career.world)
    assert leaver not in team.training


def test_old_saves_turn_team_focus_into_player_plans(data: DataSet) -> None:
    career = Career(data, 7, manager_team_id=MANAGER)
    saved = career_to_data(career)
    old = copy.deepcopy(saved)
    old["version"] = 2
    for team in old["world"]["teams"]:
        del team["training"]
        team["training_focus"] = "rest" if team["id"] == MANAGER else "balanced"
    upgraded = unwrap(old)
    assert upgraded["version"] == SAVE_VERSION
    loaded = career_from_data(data, upgraded)
    team = manager.my_team(loaded)
    assert manager.training_plan(loaded, team.roster[0]) == TrainingPlan((), 30, 70, 0)
    other = next(t for t in loaded.world.teams.values() if t.id != MANAGER)
    assert other.training == {}


def test_ticket_takings_are_split_between_both_teams(data: DataSet) -> None:
    career = Career(data, 8, manager_team_id=MANAGER)
    rules = career.rules.finance
    world = career.world
    home, away = sorted(world.teams)[:2]
    before = {t: world.teams[t].funds for t in (home, away)}
    sale = money.match_tickets(
        career.finance, world, home, away, rng=rng_for(1, "test", "tickets"), rules=rules
    )
    assert 0 < sale.attendance <= rules.arena_capacity
    assert sale.price == money.ticket_price(world, home, away, rules)
    assert sale.gross == sale.attendance * sale.price // 100
    for team_id in (home, away):
        assert world.teams[team_id].funds - before[team_id] == sale.share == sale.gross // 2
    again = money.match_tickets(
        career.finance, world, home, away, rng=rng_for(1, "test", "tickets"), rules=rules
    )
    assert again.attendance == sale.attendance  # same seed, same crowd


def test_both_teams_earn_tickets_in_a_season(data: DataSet) -> None:
    career = Career(data, 9, manager_team_id=MANAGER)
    own = career.finance.teams[MANAGER]
    while not own.season.get("tickets"):
        career.advance_week()
    earners = [t for t, f in career.finance.teams.items() if f.season.get("tickets")]
    assert len(earners) >= 2
    assert any("to each team" in line for line in career.world.news)
