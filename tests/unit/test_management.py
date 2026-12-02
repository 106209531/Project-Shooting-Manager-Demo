from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from tacsim.core.rng import Rng
from tacsim.management.contracts import (
    PreContract,
    RuleViolationError,
    agree_pre_contract,
    eligible_to_play,
    expire_contracts,
    sign_pro,
    sign_youth,
    solidarity_shares,
    terminate,
    training_compensation,
    transfer,
)
from tacsim.management.development import apply_potential, potential_change, weekly_development
from tacsim.management.lifecycle import intake_plan, retirement_chance
from tacsim.management.scouting import scouted_range
from tacsim.management.windows import WindowCalendar
from tacsim.models.catalog import Region
from tacsim.models.rules import Rules
from tacsim.models.world import Contract, ContractType, PlayerRecord, Stint, WorldState
from tacsim.schema.convert import build_rules
from tacsim.schema.loader import validate_data_dir
from tacsim.schema.world_state import build_world

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
CALENDAR = WindowCalendar.from_ranges([(1, 2), (11, 11), (25, 26), (44, 52)])


@dataclass
class Setup:
    world: WorldState
    rules: Rules


@pytest.fixture
def setup() -> Setup:
    data = validate_data_dir(DATA_DIR).data
    assert data.rules is not None
    world = build_world(data, seed=1)
    world.week = 44  # off-season window open
    return Setup(world, build_rules(data.rules))


def free_agent(world: WorldState) -> PlayerRecord:
    return next(p for p in world.active_players() if p.contract is None and p.age >= 18)


def prospect(world: WorldState) -> PlayerRecord:
    return next(p for p in world.active_players() if p.contract is None and p.age < 18)


def team_with_room(world: WorldState, rules: Rules, *, skip: str = "") -> str:
    return next(
        t.id
        for t in sorted(world.teams.values(), key=lambda t: t.id)
        if len(t.senior) < rules.roster.senior_max and t.id != skip
    )


# ------------------------------------------------------------------ windows


def test_window_ids_span_the_new_year() -> None:
    assert CALENDAR.window_id(2027, 44) == "2027-W44"
    assert CALENDAR.window_id(2028, 2) == "2027-W44"  # same off-season window
    assert CALENDAR.window_id(2028, 11) == "2028-W11"
    assert CALENDAR.window_id(2028, 30) is None
    assert CALENDAR.next_window_id(2028, 30) == "2028-W44"


# ------------------------------------------------------------------ contracts


def test_pro_contracts_need_age_18(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    young = prospect(world)
    team = team_with_room(world, rules)
    with pytest.raises(RuleViolationError, match="age 18"):
        sign_pro(world, young.id, team, wage=2000, seasons=1, calendar=CALENDAR, rules=rules)


def test_one_move_per_window(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    player = free_agent(world)
    first = team_with_room(world, rules)
    sign_pro(world, player.id, first, wage=2000, seasons=1, calendar=CALENDAR, rules=rules)
    terminate(world, player.id, payout_percent=100, rules=rules)
    second = team_with_room(world, rules, skip=first)
    with pytest.raises(RuleViolationError, match="already moved in this window"):
        sign_pro(world, player.id, second, wage=2000, seasons=1, calendar=CALENDAR, rules=rules)


def test_at_most_two_teams_per_season(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    player = free_agent(world)
    teams = sorted(world.teams)
    world.season, world.week = 2028, 1  # off-season window that started in 2027
    sign_pro(world, player.id, teams[0], wage=2000, seasons=1, calendar=CALENDAR, rules=rules)
    world.week = 11
    terminate(world, player.id, payout_percent=100, rules=rules)
    world.teams[teams[1]].bench.clear()
    sign_pro(world, player.id, teams[1], wage=2000, seasons=1, calendar=CALENDAR, rules=rules)
    world.week = 25
    terminate(world, player.id, payout_percent=100, rules=rules)
    world.teams[teams[2]].bench.clear()
    with pytest.raises(RuleViolationError, match="2 teams"):
        sign_pro(world, player.id, teams[2], wage=2000, seasons=1, calendar=CALENDAR, rules=rules)


def test_youth_contracts_and_eligibility(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    young = prospect(world)
    team = world.teams[sorted(world.teams)[0]]
    sign_youth(world, young.id, team.id, seasons=1, calendar=CALENDAR, rules=rules)
    assert young.contract is not None and young.contract.type is ContractType.YOUTH
    assert young.contract.wage in rules.contracts.youth_stipend
    assert young.id in team.academy
    assert not eligible_to_play(young, rules)


def test_academy_cap(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    team = world.teams[sorted(world.teams)[0]]
    team.academy.extend(f"p_fake{i}" for i in range(rules.roster.academy_max))
    with pytest.raises(RuleViolationError, match="academy is full"):
        sign_youth(world, prospect(world).id, team.id, seasons=1, calendar=CALENDAR, rules=rules)


def test_closed_window_blocks_signings_but_not_emergencies(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    world.season, world.week = 2028, 30
    player = free_agent(world)
    team = world.teams[sorted(world.teams)[0]]
    with pytest.raises(RuleViolationError, match="window is closed"):
        sign_pro(world, player.id, team.id, wage=2000, seasons=1, calendar=CALENDAR, rules=rules)
    team.roster = team.roster[:3]
    team.bench = []
    sign_pro(
        world,
        player.id,
        team.id,
        wage=2000,
        seasons=1,
        calendar=CALENDAR,
        rules=rules,
        emergency=True,
    )
    assert player.last_move_window == "2028-W44"  # counts as the next window's move


def test_training_compensation_and_solidarity(setup: Setup) -> None:
    rules = setup.rules
    player = free_agent(setup.world)
    player.age = 20
    player.history = [Stint(2025, "t_a", 17), Stint(2026, "t_a", 18), Stint(2027, "t_b", 19)]
    assert training_compensation(player, "t_a", rules) == 40_000
    player.age = 23
    assert training_compensation(player, "t_a", rules) == 0
    shares = solidarity_shares(player, 1_000_000, rules)
    assert sum(shares.values()) == 50_000
    assert shares["t_a"] > shares["t_b"]


def test_transfer_pays_fee_minus_solidarity(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    seller = world.teams["t_0001"]
    player = world.players[seller.roster[0]]
    player.history = [Stint(2026, "t_0002", 18), Stint(2027, "t_0001", 19)]
    buyer = world.teams["t_0003"]
    buyer.bench.clear()
    before = (seller.funds, buyer.funds, world.teams["t_0002"].funds)
    transfer(
        world,
        player.id,
        buyer.id,
        fee=200_000,
        wage=5000,
        seasons=2,
        calendar=CALENDAR,
        rules=rules,
    )
    assert buyer.funds == before[1] - 200_000
    # 5% solidarity = 10,000, split by seasons aged 16-21: one at t_0002, one at t_0001.
    assert world.teams["t_0002"].funds - before[2] == 5_000
    assert seller.funds - before[0] == 195_000
    assert player.contract is not None and player.contract.team_id == buyer.id


def test_termination_minimum(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    player = world.players[world.teams["t_0001"].roster[0]]
    with pytest.raises(RuleViolationError, match="at least 50%"):
        terminate(world, player.id, payout_percent=10, rules=rules)


def test_pre_contract_takes_effect_at_expiry(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    world.season, world.week = 2027, 20
    player = world.players[world.teams["t_0001"].roster[0]]
    assert player.contract is not None
    player.contract.end_season = 2027
    buyer = world.teams["t_0005"]
    buyer.bench.clear()
    pre: dict[str, PreContract] = {}
    agree_pre_contract(world, pre, player.id, buyer.id, wage=4000, seasons=2, rules=rules)
    world.week = 41
    expire_contracts(world, pre, CALENDAR, rules)
    assert player.contract is not None
    assert player.contract.team_id == buyer.id
    assert player.contract.start_season == 2028


# ------------------------------------------------------------------ lifecycle


def test_retirement_chances(setup: Setup) -> None:
    rules = setup.rules
    player = free_agent(setup.world)
    player.hidden["ambition"] = 1000
    player.ratings = dict.fromkeys(player.ratings, 1200)
    player.age = 24
    assert retirement_chance(player, 2027, rules) == 15  # free agent bonus only
    player.age = 31
    player.contract = Contract(ContractType.PRO, "t_0001", 1000, 2027, 2028)
    assert retirement_chance(player, 2027, rules) == 0  # under contract next season
    player.contract = None
    assert retirement_chance(player, 2027, rules) == 30 + 15


def test_intake_plan_follows_retirements(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    retired = [p for p in world.active_players() if p.region is Region.EASTERN_ARCHIPELAGO][:10]
    for seed in range(30):
        plan = intake_plan(world, retired, Rng(seed), rules)
        assert 8 <= sum(plan.values()) <= 12
        assert plan[Region.EASTERN_ARCHIPELAGO] == sum(plan.values())


def test_intake_guard_and_region_minimum(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    world.starting_pool = 10_000  # pool far below 90%: d must be >= 0
    for seed in range(30):
        assert sum(intake_plan(world, [], Rng(seed), rules).values()) >= 0
    for player in [p for p in world.active_players() if p.region is Region.WESTERN_FEDERATION][:30]:
        player.retired = True
    plan = intake_plan(world, [], Rng(1), rules)
    active = sum(1 for p in world.active_players() if p.region is Region.WESTERN_FEDERATION)
    assert active + plan[Region.WESTERN_FEDERATION] >= rules.youth_intake.region_min_players


# ------------------------------------------------------------------ development


def test_potential_limits(setup: Setup) -> None:
    rules = setup.rules
    player = free_agent(setup.world)
    player.age = 19
    player.contract = Contract(ContractType.PRO, "t_0001", 1000, 2027, 2028)
    player.period_maps = 10
    player.period_rating_total = 25.0  # far above expectation
    change = potential_change(player, player.average, rules)
    assert change == rules.potential.per_period_cap
    start = player.potential
    for _ in range(5):
        apply_potential(player, rules.potential.per_period_cap, rules)
    assert player.potential - start <= rules.potential.per_season_cap
    apply_potential(player, -10_000, rules)
    assert player.potential >= player.average


def test_potential_freezes_at_27(setup: Setup) -> None:
    player = free_agent(setup.world)
    player.age = 28
    assert apply_potential(player, 60, setup.rules) == 0
    assert player.potential == player.average


def test_young_players_grow_toward_potential_and_stop(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    player = free_agent(world)
    player.contract = Contract(ContractType.PRO, "t_0001", 1000, 2027, 2030)
    player.age = 18
    start = player.average
    player.potential = start + 100
    rng = Rng(3)
    for _ in range(300):
        weekly_development(world, rng, rules)
    # Growth slows as the gap closes (asymptotic), and never passes potential by much.
    assert player.average >= start + 70
    assert player.average <= player.potential + 5


def test_old_players_decline(setup: Setup) -> None:
    world, rules = setup.world, setup.rules
    player = free_agent(world)
    player.age = 31
    before = player.average
    rng = Rng(4)
    for _ in range(52):
        weekly_development(world, rng, rules)
    assert player.average < before


def test_scouted_range_contains_truth_and_narrows() -> None:
    wide = scouted_range(1234, 0, seed=1, team_id="t", player_id="p", field="aim")
    narrow = scouted_range(1234, 80, seed=1, team_id="t", player_id="p", field="aim")
    exact = scouted_range(1234, 100, seed=1, team_id="t", player_id="p", field="aim")
    assert wide[0] <= 1234 <= wide[1]
    assert narrow[0] <= 1234 <= narrow[1]
    assert narrow[1] - narrow[0] < wide[1] - wide[0]
    assert exact == (1234, 1234)
