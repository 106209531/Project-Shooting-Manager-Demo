"""Staff: hiring and roles, coaches' training help, scouting and hidden ratings,
negotiation, the head coach's decisions, the development report, and saves."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from tacsim.ai.head_coach import CoachSetup, HeadCoachController, coach_lineup
from tacsim.ai.match_ai import defense_setup_weights
from tacsim.career import manager
from tacsim.career.persistence import career_from_data, career_to_data
from tacsim.career.season import Career
from tacsim.core.seeds import rng_for
from tacsim.management import staff as crew
from tacsim.management.contracts import RuleViolationError
from tacsim.management.development import weekly_development
from tacsim.management.views import team_profile
from tacsim.models.catalog import AttackPlan, DefenseSetup, Side
from tacsim.models.finance import Category
from tacsim.models.staff import STAFF_SKILLS, Knowledge, StaffRole
from tacsim.save.world_io import SAVE_VERSION, unwrap
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.sim.controller import RoundView

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MANAGER = "t_0012"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def test_every_club_starts_with_staff(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id=MANAGER)
    rules = career.rules.staff
    for team_id in career.world.teams:
        for role in StaffRole:
            assert len(career.staff.in_role(team_id, role)) == rules.start_roles[role.value]
    assert len(career.staff.free_agents()) == rules.free_pool
    for member in career.staff.members.values():
        assert sorted(member.skills) == sorted(STAFF_SKILLS)
        assert all(1 <= value <= 100 for value in member.skills.values())
        assert member.id.startswith("st_")


def test_hire_release_and_roles(data: DataSet) -> None:
    career = Career(data, 2, manager_team_id=MANAGER)
    team = manager.my_team(career)
    rules = career.rules.staff
    free = career.staff.free_agents()
    for member in free[: rules.slots["coach"] - rules.start_roles["coach"]]:
        manager.hire_staff(career, member.id, StaffRole.COACH)
    extra = career.staff.free_agents()[0]
    with pytest.raises(RuleViolationError, match="no free coach slot"):
        manager.hire_staff(career, extra.id, StaffRole.COACH)
    coach = career.staff.in_role(team.id, StaffRole.COACH)[0]
    with pytest.raises(RuleViolationError, match="no free head coach slot"):
        manager.set_staff_role(career, coach.id, StaffRole.HEAD_COACH)
    manager.set_staff_role(career, coach.id, StaffRole.SCOUT)
    assert coach.role is StaffRole.SCOUT
    funds = team.funds
    paid = manager.release_staff(career, coach.id)
    assert paid == coach.wage * rules.severance_months
    assert team.funds == funds - paid
    assert career.finance.teams[team.id].month[Category.STAFF.value] == -paid
    assert coach.team_id is None


def test_staff_wages_are_paid_monthly(data: DataSet) -> None:
    career = Career(data, 3, manager_team_id=MANAGER)
    for _ in range(4):
        career.advance_week()
    for team_id, finance in career.finance.teams.items():
        # wages, plus severance where a rich club replaced someone at week 1
        assert finance.season["staff"] <= -crew.staff_bill(career.staff, team_id)


def test_coaches_speed_up_growth_by_group(data: DataSet) -> None:
    career = Career(data, 4, manager_team_id=MANAGER)
    team = manager.my_team(career)
    player = career.world.players[min(team.senior, key=lambda p: career.world.players[p].age)]
    player.potential = player.average + 600
    start = dict(player.ratings)

    def grow(coaching: dict[str, dict[str, int]]) -> dict[str, int]:
        player.ratings = dict(start)
        for week in range(20):
            weekly_development(career.world, rng_for(1, "grow", week), career.rules, coaching)
        return {name: player.ratings[name] - start[name] for name in start}

    plain = grow({})
    control = grow({team.id: {"control": 40, "judgment": 0, "mental": 0}})
    assert control["aim"] > plain["aim"]
    assert control["game_sense"] == plain["game_sense"]
    bonus = crew.coaching_bonus(career.staff, team.id, career.rules.staff)
    assert all(0 <= value <= career.rules.staff.coach_bonus_cap for value in bonus.values())


def test_hidden_ratings_and_scouting(data: DataSet) -> None:
    career = Career(data, 5, manager_team_id=MANAGER)
    rules = career.rules.staff
    target = next(p for p in career.world.active_players() if p.contract and p.team_id != MANAGER)
    low, high = manager.scouted(career, target)["average"]
    assert low <= target.average <= high
    assert high - low == rules.unknown_width or low == 0 or high == 2000  # ±5.00
    scout = manager.idle_scout(career)
    assert scout is not None
    scout.skills["ability_analysis"] = 100
    scout.skills["potential_analysis"] = 60
    manager.send_scout(career, scout.id, target.id)
    with pytest.raises(RuleViolationError, match="already"):
        manager.send_scout(career, scout.id, target.id)
    for _ in range(rules.scout_weeks):
        career.advance_week()
    known = manager.knowledge(career, target)
    assert known.ability == 100
    assert 60 - rules.scout_noise <= known.potential <= 60 + rules.scout_noise
    low, high = manager.scouted(career, target)["average"]
    assert low == high == target.average
    pot_low, pot_high = manager.scouted(career, target)["potential"]
    assert pot_low <= target.potential <= pot_high < pot_low + rules.unknown_width
    assert any("reported on" in line for line in career.world.news)


def test_negotiation_depends_on_skill(data: DataSet) -> None:
    rules = Career(data, 6).rules.staff
    good = [crew.negotiate(100, 10_000, rng_for(1, "n", i), rules) for i in range(100)]
    bad = [crew.negotiate(0, 10_000, rng_for(1, "n", i), rules) for i in range(100)]
    assert all(deal.agreed for deal in good)
    assert max(deal.price for deal in good) < 10_000
    assert any(not deal.agreed for deal in bad)
    assert min(deal.price for deal in bad if deal.agreed) > 10_000


def test_signing_through_a_scout(data: DataSet) -> None:
    career = Career(data, 7, manager_team_id=MANAGER)
    scout = manager.best_negotiator(career)
    assert scout is not None
    scout.skills["negotiation"] = 100
    free = next(
        p
        for p in career.world.active_players()
        if p.contract is None and p.age >= career.rules.ages.pro_min
    )
    asking = manager.asking_wage(free)
    with pytest.raises(RuleViolationError, match="too low"):
        manager.sign_free_agent(career, free.id, wage=asking - 50, seasons=1)
    deal = manager.sign_via_scout(career, free.id, max_wage=asking, seasons=1)
    assert deal.signed and deal.price < asking
    assert free.contract is not None and free.contract.wage == deal.price


def test_head_coach_reads_the_analyst(data: DataSet) -> None:
    career = Career(data, 8)
    ids = sorted(career.world.teams)
    mine, theirs = team_profile(career.world, ids[0]), team_profile(career.world, ids[1])
    habits = tuple(defense_setup_weights(theirs).items())
    view = RoundView(3, 2, Side.ATTACK, 1, 1, 3000, False, False, 13)
    config = career.content.config

    def best_share(skill: int) -> float:
        coach = HeadCoachController(mine, config, CoachSetup(skill, skill, skill, (), habits))
        weights = coach.attack_weights(view)
        matrix = config.tactic_matrix
        total = sum(w for _, w in habits)
        value = {
            plan: sum(w * matrix[(plan, setup)] for setup, w in habits) / total
            for plan in AttackPlan
        }
        best = max(value, key=lambda plan: value[plan])
        return weights[best] / sum(weights.values())

    assert best_share(100) > best_share(50) > best_share(0)
    # feedback: a coach who saw the opponent stack every round adapts
    stacked = RoundView(
        8, 7, Side.ATTACK, 3, 4, 3000, False, False, 13, enemy_setups=(DefenseSetup.STACK,) * 6
    )
    reader = HeadCoachController(mine, config, CoachSetup(0, 100, 100, (), habits))
    blind = HeadCoachController(mine, config, CoachSetup(0, 100, 0, (), habits))
    assert (
        reader.attack_weights(stacked)[AttackPlan.RUSH]
        < blind.attack_weights(stacked)[AttackPlan.RUSH]
    )  # rush is the worst plan against a stack


def test_weak_coaches_pick_worse_agents(data: DataSet) -> None:
    career = Career(data, 9)
    team = team_profile(career.world, sorted(career.world.teams)[0])
    game_map = career.content.maps[sorted(career.content.maps)[0]]
    agents = career.content.agents

    def mastery(skill: int) -> int:
        total = 0
        for i in range(30):
            lineup = coach_lineup(
                team, agents, game_map, CoachSetup(veto_pick=skill), rng_for(2, i)
            )
            total += sum(p.mastery.get(lineup.agents[p.id], 0) for p in team.players)
        return total

    assert mastery(100) > mastery(0)
    assert CoachSetup(veto_pick=0).veto_noise > CoachSetup(veto_pick=100).veto_noise


def test_development_report(data: DataSet) -> None:
    career = Career(data, 10, manager_team_id=MANAGER)
    for _ in range(4):
        career.advance_week()
    team = manager.my_team(career)
    report = career.staff.report
    assert {line.player_id for line in report} <= {*team.senior, *team.academy}
    assert report and career.staff.report_label.endswith("W04")
    line = report[0]
    assert set(line.groups) == {"control", "judgment", "mental"}
    assert any("Coaches' report" in news for news in career.world.news)


def test_staff_survive_saves_and_old_saves_get_staff(data: DataSet) -> None:
    career = Career(data, 11, manager_team_id=MANAGER)
    career.staff.knowledge["p_0001"] = Knowledge(40, 20)
    loaded = career_from_data(data, career_to_data(career))
    assert career_to_data(loaded)["staff"] == career_to_data(career)["staff"]
    old = copy.deepcopy(career_to_data(career))
    old["version"] = 3
    del old["staff"]
    upgraded = unwrap(old)
    assert upgraded["version"] == SAVE_VERSION
    fresh = career_from_data(data, upgraded)
    assert fresh.staff.head_coach(MANAGER) is not None


def test_ai_clubs_refill_staff(data: DataSet) -> None:
    career = Career(data, 12, manager_team_id=MANAGER)
    rival = next(t for t in sorted(career.world.teams) if t != MANAGER)
    coach = career.staff.head_coach(rival)
    assert coach is not None
    crew.release(career.staff, career.finance, career.world, coach.id, career.rules.staff)
    assert career.staff.head_coach(rival) is None
    hired = crew.ai_fill_staff(career.staff, career.world, career.rules.staff, skip={MANAGER})
    assert hired >= 1
    assert career.staff.head_coach(rival) is not None
