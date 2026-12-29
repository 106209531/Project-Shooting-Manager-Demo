"""M7: random events, the board (goals, reviews, dismissal, job offers), AI spending of
surplus cash, and AI timeouts."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from pathlib import Path

import pytest
from textual.widgets import Button

from tacsim.ai.head_coach import CoachSetup
from tacsim.ai.roster_ai import fee_bids, market_wage
from tacsim.ai.series import SeriesRunner
from tacsim.career.persistence import career_from_data, career_to_data
from tacsim.career.season import Career
from tacsim.core.seeds import rng_for
from tacsim.events.engine import heal, weekly_events
from tacsim.management import board
from tacsim.management import finance as money
from tacsim.management.contracts import available_to_play, sign_pro
from tacsim.management.views import team_profile
from tacsim.models.board import GoalKind
from tacsim.models.inbox import Folder
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.ui.app import TacsimApp
from tacsim.ui.hub_screen import HubScreen
from tacsim.ui.job_offers import JobOffersScreen

DATA_DIR = Path(__file__).resolve().parents[2] / "data"
MANAGER = "t_0012"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def always_events(career: Career) -> None:
    career.rules = replace(
        career.rules, events=replace(career.rules.events, team_chance_percent=100)
    )


# ------------------------------------------------------------------ random events


def test_events_follow_their_conditions(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id=MANAGER)
    always_events(career)
    world = career.world
    for player in world.active_players():
        player.fatigue = 0
    tired = world.players[world.teams[MANAGER].roster[0]]
    tired.fatigue = 90
    seen: set[str] = set()
    for week in range(30):
        rng = rng_for(1, "test-events", week)
        for outcome in weekly_events(world, career.finance, career.events, rng, career.rules):
            seen.add(outcome.event.id)
            if outcome.event.id in ("ev_wrist_strain", "ev_burnout"):
                assert outcome.player_id is not None
                assert (
                    world.players[outcome.player_id].fatigue >= 70
                    or outcome.event.id == "ev_wrist_strain"
                )
        tired.fatigue = 90
    assert "ev_viral_clip" in seen and len(seen) >= 4


def test_injured_players_sit_out_and_heal(data: DataSet) -> None:
    career = Career(data, 2, manager_team_id=MANAGER)
    team = career.world.teams[MANAGER]
    star = team.roster[0]
    career.world.players[star].unavailable_weeks = 2
    assert not available_to_play(career.world.players[star], career.rules)
    career._cover_absences()  # pyright: ignore[reportPrivateUsage]
    assert star not in team.roster and star in team.bench
    assert any("starts for the unavailable" in m.body for m in career.inbox)
    heal(career.world)
    heal(career.world)
    assert career.world.players[star].unavailable_weeks == 0


def test_manager_gets_letters_for_events(data: DataSet) -> None:
    career = Career(data, 3, manager_team_id=MANAGER)
    always_events(career)
    for _ in range(6):
        career.advance_week()
    assert career.summary.random_events > 0
    letters = [m for m in career.inbox if m.folder is Folder.CLUB and m.sender != "Club Board"]
    assert letters


# ------------------------------------------------------------------ board


def test_goals_follow_the_club_standing(data: DataSet) -> None:
    career = Career(data, 4, manager_team_id=MANAGER)
    world, rules = career.world, career.rules.board
    top = min(world.teams.values(), key=lambda t: -t.reputation)
    goals = board.season_goals(world, top.id, rules)
    kinds = [g.kind for g in goals]
    assert kinds[0] is GoalKind.PLACE and goals[0].target <= 4
    assert GoalKind.QUALIFY in kinds and GoalKind.SOLVENT in kinds
    weakest = min(world.teams.values(), key=lambda t: t.reputation)
    assert board.season_goals(world, weakest.id, rules)[0].target == 11  # not last


def test_board_reacts_reviews_and_dismisses(data: DataSet) -> None:
    career = Career(data, 5, manager_team_id=MANAGER)
    state, rules = career.board, career.rules.board
    start = state.confidence
    assert board.event_result(state, place=1, expected=8, champion=True, rules=rules) > 0
    assert state.titles == 1 and state.confidence > start
    state.confidence = 30
    state.goals[0].target = 3  # a big club's goal, then a last place
    review = board.season_review(
        state, season=2027, team_id=MANAGER, place=12, funds=-5, rules=rules
    )
    assert review.fired and all(goal.met is False for goal in review.goals)
    career._dismiss("test")  # pyright: ignore[reportPrivateUsage]
    assert state.fired and 1 <= len(state.offers) <= rules.offers
    assert MANAGER not in state.offers
    new_club = state.offers[0]
    loaded = career_from_data(data, career_to_data(career))
    assert loaded.board.offers == state.offers
    career.accept_job(new_club)
    assert career.manager_team_id == new_club and not state.fired
    assert state.clubs == [MANAGER, new_club]
    assert state.confidence == rules.new_club_confidence


def test_a_season_ends_with_a_review_and_new_goals(data: DataSet) -> None:
    career = Career(data, 6, manager_team_id=MANAGER)
    season = career.world.season
    while career.world.season == season:
        career.advance_week()
    assert career.board.reviews and career.board.reviews[0].season == season
    assert any(m.subject == f"Season review {season}" for m in career.inbox)
    assert any(m.subject == f"Board goals for {season + 1}" for m in career.inbox)


# ------------------------------------------------------------------ AI spending


def test_rich_clubs_get_bigger_budgets_and_shop_abroad(data: DataSet) -> None:
    career = Career(data, 7, manager_team_id=MANAGER)
    world, rules = career.world, career.rules
    rich = next(t for t in sorted(world.teams) if t != MANAGER)
    team = world.teams[rich]
    finance = career.finance.teams[rich]
    money.set_budgets(career.finance, world, rules.finance)
    normal = finance.transfer_budget
    team.funds = 20_000_000
    money.set_budgets(career.finance, world, rules.finance)
    assert money.is_rich(world, team, rules.finance)
    assert finance.transfer_budget > normal


def test_rich_club_at_senior_max_replaces_bench_for_upgrade(data: DataSet) -> None:
    career = Career(data, 77, manager_team_id=MANAGER)
    world, rules = career.world, career.rules
    rich_id = next(t for t in sorted(world.teams) if t != MANAGER)
    team = world.teams[rich_id]
    team.funds = 20_000_000
    # Fill bench up to senior_max with a weak reserve, then boost a foreign target above starter+80.
    while len(team.senior) < rules.roster.senior_max:
        free = next(
            p for p in world.active_players() if p.contract is None and p.age >= rules.ages.pro_min
        )
        sign_pro(
            world,
            free.id,
            rich_id,
            wage=market_wage(free),
            seasons=1,
            calendar=career.calendar,
            rules=rules,
        )
    weak_bench = team.bench[-1]
    for attr in world.players[weak_bench].ratings:
        world.players[weak_bench].ratings[attr] = 600
    seller = next(
        t
        for t in world.teams.values()
        if t.id not in (rich_id, MANAGER)
        and t.region is not team.region
        and len(t.senior) > rules.roster.starters
    )
    target = world.players[seller.bench[0]]
    for attr in target.ratings:
        target.ratings[attr] = 1950
    target.age = 21
    for other_id, other in world.teams.items():
        if other_id != rich_id:
            other.funds = 0
    money.set_budgets(career.finance, world, rules.finance)
    moved = fee_bids(
        world,
        career.calendar,
        rng_for(77, "bids"),
        rules,
        skip=frozenset({MANAGER}),
        budgets=career.budgets,
    )
    assert moved >= 1
    assert target.team_id == rich_id
    assert len(team.senior) == rules.roster.senior_max
    assert world.players[weak_bench].contract is None


# ------------------------------------------------------------------ AI timeouts


def test_ai_head_coaches_call_timeouts(data: DataSet) -> None:
    career = Career(data, 8)
    ids = sorted(career.world.teams)
    a, b = team_profile(career.world, ids[0]), team_profile(career.world, ids[1])
    coaches = {a.id: CoachSetup(feedback=100), b.id: CoachSetup(feedback=100)}
    rngs = {a.id: rng_for(1, "ca"), b.id: rng_for(1, "cb")}
    series = SeriesRunner(
        career.content, a, b, best_of=1, rng=rng_for(1, "s"), coaches=coaches, coach_rngs=rngs
    )
    series.auto_veto()
    match = series.start_map()
    called: list[str] = []
    while not match.done:
        called += series.coach_timeouts(match)
        match.play_round()
    assert called  # someone lost a round in a row at some point


# ------------------------------------------------------------------ UI


def test_job_offers_screen(data: DataSet) -> None:
    asyncio.run(_jobs(data))


async def _jobs(data: DataSet) -> None:
    app = TacsimApp(data)
    async with app.run_test(size=(160, 50)) as pilot:
        await pilot.click("#start")
        await pilot.pause()
        hub = app.screen
        assert isinstance(hub, HubScreen)
        career = hub.career
        old = career.manager_team_id
        career._dismiss("test")  # pyright: ignore[reportPrivateUsage]
        hub._offer_jobs()  # pyright: ignore[reportPrivateUsage]
        await pilot.pause()
        assert isinstance(app.screen, JobOffersScreen)
        app.screen.query_one("#job_accept", Button).press()
        await pilot.pause()
        assert app.screen is hub
        assert career.manager_team_id != old and not career.board.fired
