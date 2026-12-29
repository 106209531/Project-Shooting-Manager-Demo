"""Club finances: ledger, budgets, sponsors, shoots, saves."""

from __future__ import annotations

from pathlib import Path

import pytest

from tacsim.career import manager
from tacsim.career.persistence import career_from_data, career_to_data
from tacsim.career.season import Career
from tacsim.management import finance as money
from tacsim.management.contracts import RuleViolationError
from tacsim.models.finance import Budget, ShootKind, ShootOffer, SponsorOffer
from tacsim.schema.loader import DataSet, validate_data_dir

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MANAGER = "t_0012"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def test_starting_finances(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id=MANAGER)
    rules = career.rules.finance
    for team_id, finance in career.finance.teams.items():
        team = career.world.teams[team_id]
        assert finance.fans == team.reputation * rules.fans_per_reputation
        assert 1 <= len(finance.sponsors) <= rules.sponsor_slots
        assert finance.wage_budget >= money.wage_bill(career.world, team_id, youth=False)
        assert finance.transfer_budget >= 0


def test_every_change_in_funds_is_on_the_ledger(data: DataSet) -> None:
    career = Career(data, 2, manager_team_id=MANAGER)
    start = {t.id: t.funds for t in career.world.teams.values()}
    for _ in range(8):  # two full months
        career.advance_week()
    for team_id, finance in career.finance.teams.items():
        assert finance.month == {}
        assert len(finance.history) == 2
        change = career.world.teams[team_id].funds - start[team_id]
        assert sum(finance.season.values()) == change
        assert finance.season["wages"] < 0
        assert finance.season["subsidy"] > 0


def test_wage_budget_blocks_and_moving_money_unblocks(data: DataSet) -> None:
    career = Career(data, 3, manager_team_id=MANAGER)
    team = manager.my_team(career)
    finance = career.finance.teams[team.id]
    free = next(
        p
        for p in career.world.active_players()
        if p.contract is None and p.age >= career.rules.ages.pro_min
    )
    finance.wage_budget = money.wage_bill(career.world, team.id, youth=False)
    with pytest.raises(RuleViolationError, match="wage budget"):
        manager.sign_free_agent(career, free.id, wage=5000, seasons=1)
    finance.transfer_budget = 5000 * money.MONTHS_PER_SEASON
    manager.move_budget(career, Budget.TRANSFERS, Budget.WAGES, 5000)
    assert finance.transfer_budget - finance.transfer_spent == 0
    manager.sign_free_agent(career, free.id, wage=5000, seasons=1)
    assert free.team_id == team.id
    with pytest.raises(RuleViolationError):
        manager.move_budget(career, Budget.TRANSFERS, Budget.WAGES, 1)


def test_sponsor_offer_and_shoots(data: DataSet) -> None:
    career = Career(data, 4, manager_team_id=MANAGER)
    team = manager.my_team(career)
    finance = career.finance.teams[team.id]
    rules = career.rules.finance
    finance.sponsors = finance.sponsors[:1]
    brand = next(s for s in career.sponsors if s.id != finance.sponsors[0].sponsor_id)
    career.finance.sponsor_offers.append(SponsorOffer(brand.id, 1000, 6, 10_000))
    manager.accept_sponsor(career, 0)
    assert [c.sponsor_id for c in finance.sponsors][-1] == brand.id
    assert career.finance.sponsor_offers == []

    player = career.world.players[team.roster[0]]
    contract = finance.sponsors[0]
    for kind in (ShootKind.DAY, ShootKind.CAMPAIGN):
        career.finance.shoot_offers.append(
            ShootOffer(contract.sponsor_id, player.id, contract.monthly, 10_000)
        )
        funds, fatigue, fans = team.funds, player.fatigue, finance.fans
        value = manager.answer_shoot(career, 0, kind)
        assert team.funds == funds + value
        if kind is ShootKind.DAY:
            assert value == contract.monthly * rules.shoot_day_percent // 100
            assert player.fatigue == min(100, fatigue + rules.shoot_day_fatigue)
            assert finance.fans == fans
        else:
            assert player.fatigue == min(100, fatigue + rules.shoot_campaign_fatigue)
            assert finance.fans == fans + rules.shoot_campaign_fans
    career.finance.shoot_offers.append(ShootOffer(contract.sponsor_id, player.id, 1, 10_000))
    assert manager.answer_shoot(career, 0, None) == 0
    assert career.finance.shoot_offers == []


def test_runway_estimate(data: DataSet) -> None:
    career = Career(data, 5, manager_team_id=MANAGER)
    team = manager.my_team(career)
    finance = career.finance.teams[team.id]
    rules = career.rules.finance
    finance.sponsors = []
    finance.fans = 0
    costs = money.monthly_costs(career.world, team, rules)
    income = money.monthly_income(team, finance, rules)
    assert costs > income
    team.funds = (costs - income) * 7
    assert money.runway_months(career.world, team, finance, rules) == 7


def test_finances_survive_save_and_old_saves_load(data: DataSet) -> None:
    career = Career(data, 6, manager_team_id=MANAGER)
    for _ in range(9):
        career.advance_week()
    saved = career_to_data(career)
    loaded = career_from_data(data, saved)
    assert career_to_data(loaded) == saved
    old = {**saved, "version": 1}
    del old["finance"]
    migrated = career_from_data(data, old)
    assert set(migrated.finance.teams) == set(career.world.teams)


def test_budget_split_keeps_the_pool(data: DataSet) -> None:
    career = Career(data, 7, manager_team_id=MANAGER)
    team_id = MANAGER
    finance = career.finance.teams[team_id]
    pool = money.budget_pool(finance)
    manager.set_budget_split(
        career, wages=finance.wage_budget + 1000, academy=finance.academy_budget
    )
    assert money.budget_pool(finance) == pool
    minimum = money.budget_minimums(career.finance, career.world, team_id)
    with pytest.raises(RuleViolationError, match="wages budget cannot go below"):
        manager.set_budget_split(
            career, wages=minimum[Budget.WAGES] - 1, academy=finance.academy_budget
        )
    with pytest.raises(RuleViolationError, match="transfer budget"):
        manager.set_budget_split(career, wages=pool, academy=finance.academy_budget)


def test_asking_brands_for_sponsorship(data: DataSet) -> None:
    career = Career(data, 8, manager_team_id=MANAGER)
    finance = career.finance.teams[MANAGER]
    rules = career.rules.finance
    finance.sponsors = []
    team = career.world.teams[MANAGER]
    easy = min(career.sponsors, key=lambda s: s.min_reputation)
    hard = max(career.sponsors, key=lambda s: s.min_reputation)
    assert money.request_chance(easy, team, rules) > money.request_chance(hard, team, rules)
    answers = []
    for sponsor in sorted(career.sponsors, key=lambda s: s.id)[: rules.requests_per_month]:
        answers.append(manager.request_sponsor(career, sponsor.id))
    assert len(finance.sponsors) == sum(answers)
    with pytest.raises(RuleViolationError, match="requests a month"):
        manager.request_sponsor(career, sorted(career.sponsors, key=lambda s: s.id)[-1].id)
    asked = sorted(career.sponsors, key=lambda s: s.id)[: len(answers)]
    refused = [s for s, yes in zip(asked, answers, strict=True) if not yes]
    career.finance.requests_this_month = 0
    for sponsor in refused:
        with pytest.raises(RuleViolationError, match="said no recently"):
            manager.request_sponsor(career, sponsor.id)


def test_league_reputation_moves_with_international_results(data: DataSet) -> None:
    career = Career(data, 9, manager_team_id=MANAGER)
    rules = career.rules.finance
    state = career.finance
    regions = {t.id: t.region.value for t in career.world.teams.values()}
    by_region = {
        r: sorted(t for t, g in regions.items() if g == r) for r in ("NR", "EA", "SS", "WF")
    }
    order = by_region["WF"][:4] + by_region["NR"][:4] + by_region["EA"][:4] + by_region["SS"][:4]
    before = dict(state.league_reputation)
    changes = money.update_league_reputation(state, regions, order, rules)
    assert changes["WF"] > 0 > changes["SS"]
    assert state.league_reputation["WF"] == before["WF"] + changes["WF"]
    assert money.league_subsidy(state, "WF", rules) > money.league_subsidy(state, "SS", rules)
    money.revert_league_reputation(state, rules)
    assert abs(state.league_reputation["WF"] - 50) <= abs(before["WF"] + changes["WF"] - 50)


def test_subsidy_tickets_and_qualification_bonus(data: DataSet) -> None:
    career = Career(data, 10, manager_team_id=MANAGER)
    career.advance_week()  # week 1: subsidy
    for team_id, finance in career.finance.teams.items():
        region = career.world.teams[team_id].region.value
        expected = money.league_subsidy(career.finance, region, career.rules.finance)
        assert finance.season["subsidy"] == expected
    while not any(f.season.get("tickets") for f in career.finance.teams.values()):
        career.advance_week()
    first_intl = next(e for e in career.circuit_rules.events if not e.regional)
    while career.world.week <= first_intl.first_week:
        career.advance_week()
    qualified = [t for t, f in career.finance.teams.items() if f.season.get("qualification")]
    bonus = career.rules.finance.qualification_bonus[first_intl.id]
    assert qualified and all(
        career.finance.teams[t].season["qualification"] == bonus for t in qualified
    )


def test_surplus_upkeep_targets_rich_reserves_and_balances_ledger(data: DataSet) -> None:
    career = Career(data, 11, manager_team_id=MANAGER)
    world, rules = career.world, career.rules.finance
    team = world.teams[MANAGER]
    finance = career.finance.teams[MANAGER]
    team.funds = money.monthly_costs(world, team, rules) * rules.rich_reserve_months
    assert money.surplus_upkeep(world, team, rules) == 0
    team.funds = 10_000_000
    finance.month_start_funds = 10_000_000
    expected_upkeep = money.surplus_upkeep(world, team, rules)
    assert expected_upkeep > 0
    start_funds = team.funds
    for _ in range(4):
        career.advance_week()
    change = team.funds - start_funds
    assert sum(finance.season.values()) == change
    assert finance.season["operations"] <= -(money.operations(team, rules) + expected_upkeep) // 2
