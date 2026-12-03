"""M6 follow-ups: agent picks, tactical timeouts, opponent report, event progress."""

from __future__ import annotations

from pathlib import Path

import pytest

from tacsim.ai.match_ai import AiController, choose_lineup, lineup_from
from tacsim.ai.series import SeriesRunner
from tacsim.career.opponent import opponent_report
from tacsim.career.persistence import career_to_data, load_career, save_career
from tacsim.career.season import Career
from tacsim.competition.events import run_event
from tacsim.competition.formats import Outcome, Pairing, drain
from tacsim.competition.progress import last_series, still_in
from tacsim.core.seeds import rng_for
from tacsim.models.catalog import Side
from tacsim.schema.loader import DataSet, validate_data_dir
from tacsim.sim.events import TimeoutCalled
from tacsim.sim.match import MatchRunner, MatchSetup
from tests.conftest import World

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


@pytest.fixture(scope="module")
def data() -> DataSet:
    return validate_data_dir(DATA_DIR).data


def _runner(world: World, seed: int = 1) -> MatchRunner:
    content = world.content
    home, away = world.teams["t_0001"], world.teams["t_0013"]
    game_map = content.maps["m_glassmere"]
    setup = MatchSetup(
        content=content,
        map_id="m_glassmere",
        home=choose_lineup(home, content.agents, game_map),
        away=choose_lineup(away, content.agents, game_map),
        home_controller=AiController(home, content.config),
        away_controller=AiController(away, content.config),
        home_starts_on=Side.ATTACK,
    )
    return MatchRunner(setup, rng_for(seed, "match", "timeouts"))


# ------------------------------------------------------------------ agent picks


def test_lineup_from_validates_picks(world: World) -> None:
    content = world.content
    team = world.teams["t_0001"]
    agents = sorted(content.agents)
    picks = {player.id: agents[i] for i, player in enumerate(team.players)}
    lineup = lineup_from(team, content.agents, picks)
    assert dict(lineup.agents) == picks
    duplicate = {**picks, team.players[1].id: picks[team.players[0].id]}
    with pytest.raises(ValueError, match="once"):
        lineup_from(team, content.agents, duplicate)
    with pytest.raises(ValueError, match="every starter"):
        lineup_from(team, content.agents, dict(list(picks.items())[:4]))
    with pytest.raises(ValueError, match="unknown agent"):
        lineup_from(team, content.agents, {**picks, team.players[0].id: "a_nobody"})


def test_series_uses_the_managers_agents(world: World) -> None:
    content = world.content
    a, b = world.teams["t_0001"], world.teams["t_0013"]
    series = SeriesRunner(content, a, b, best_of=1, rng=rng_for(1, "series", "picks"))
    series.auto_veto()
    upcoming = series.next_map()
    assert upcoming is not None
    suggested = series.suggested_lineup(a.id, upcoming[0])
    picks = dict(suggested.agents)
    first, second = a.players[0].id, a.players[1].id
    picks[first], picks[second] = picks[second], picks[first]
    match = series.start_map(None, {a.id: picks})
    assert {p.id: p.agent.id for p in match.home.players} == picks
    # the opponent keeps the AI lineup
    expected = series.suggested_lineup(b.id, upcoming[0]).agents
    assert {p.id: p.agent.id for p in match.away.players} == dict(expected)


# ------------------------------------------------------------------ timeouts


def test_timeout_boosts_form_then_expires(world: World) -> None:
    config = world.content.config
    match = _runner(world)
    team_id = match.home.id
    while match.home.loss_streak < 2 and not match.done:
        match.play_round()
    assert not match.done
    match.prepare()
    streak = min(match.home.loss_streak, config.timeout_max_losses)
    before = [p.match_form for p in match.home.players]
    event = match.call_timeout(team_id)
    assert event.form_bonus == pytest.approx(config.timeout_form_per_loss * streak)
    assert event.remaining == config.tactical_timeouts - 1
    boosted = [p.match_form for p in match.home.players]
    assert boosted == pytest.approx([f + event.form_bonus for f in before])
    with pytest.raises(ValueError, match="already"):
        match.call_timeout(team_id)
    events = match.play_round()
    assert any(isinstance(e, TimeoutCalled) for e in events)
    for _ in range(config.timeout_rounds - 1):
        if not match.done:
            match.play_round()
    assert [p.match_form for p in match.home.players] == pytest.approx(before)


def test_timeouts_run_out(world: World) -> None:
    config = world.content.config
    match = _runner(world)
    used = 0
    while not match.done and used < config.tactical_timeouts:
        if match.home.timeout_rounds_left == 0:
            match.call_timeout(match.home.id)
            used += 1
        match.play_round()
    if match.done or match.number >= match.regulation:
        pytest.skip("map ended before the timeouts were used up")
    assert match.timeouts_left(match.home.id) == 0
    while match.home.timeout_rounds_left:
        match.play_round()
    with pytest.raises(ValueError, match="no tactical timeouts"):
        match.call_timeout(match.home.id)


def test_no_timeout_keeps_the_match_identical(world: World) -> None:
    """Timeouts use no randomness, and an unused timeout changes nothing."""
    first, second = _runner(world, 7), _runner(world, 7)
    while not first.done:
        first.play_round()
    while not second.done:
        second.play_round()
    assert first.result() == second.result()


# ------------------------------------------------------------------ event progress


def test_still_in_and_last_series(data: DataSet) -> None:
    career = Career(data, 2)
    event = career.circuit_rules.events[0]
    regions = {t.id: t.region for t in career.world.teams.values()}
    region = regions["t_0001"]
    seeded = sorted(t for t, r in regions.items() if r is region)
    history: list[list[Outcome]] = []
    rounds: list[list[Pairing]] = []
    stage = run_event(event, seeded, regions)

    def play(pairings: list[Pairing]) -> list[Outcome]:
        outcomes = [Outcome(p.a, p.b, 2, 1, 5) for p in pairings]  # higher seed always wins
        rounds.append(pairings)
        history.append(outcomes)
        return outcomes

    result = drain(stage, play)
    champion, last = result.order[0], result.order[-1]
    champion_record = last_series(rounds, history, champion)
    assert champion_record is not None and champion_record.won
    exit_record = last_series(rounds, history, last)
    assert exit_record is not None and not exit_record.won
    # after the first round the losers of the upper bracket are still in (lower bracket)
    first_losers = [o.loser for o in history[0]]
    assert all(still_in(event, seeded, regions, history[:1], t) for t in first_losers)
    assert not still_in(event, seeded, regions, history, champion)


def test_career_records_exits_and_saves_them(data: DataSet, tmp_path: Path) -> None:
    career = Career(data, 4, manager_team_id="t_0012")
    first = career.circuit_rules.events[0]
    while first.id not in career.circuit.placements:
        career.advance_week()
    exits = career.circuit.exits[first.id]
    for group in career.circuit.placements[first.id].values():
        assert all(team in exits for team in group)
        assert exits[group[0]].won  # the champion won its last series
    path = tmp_path / "career.json"
    save_career(career, path)
    loaded = load_career(data, path)
    assert loaded.circuit.exits == career.circuit.exits
    assert career_to_data(loaded) == career_to_data(career)


def test_opponent_report(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id="t_0001")
    rival = next(
        t.id
        for t in career.world.teams.values()
        if t.region is career.world.teams["t_0001"].region and t.id != "t_0001"
    )
    report = opponent_report(career, rival)
    assert report is not None  # every club starts with an analyst
    assert len(report.players) == 5
    assert all(len(p.agents) >= 1 for p in report.players)
    assert sum(share for _, share in report.attack_plans) in range(98, 103)
    assert set(report.strong_maps).isdisjoint(report.weak_maps)
    # scouted ranges, never more precise than the manager's knowledge
    assert all(p.average[0] <= p.average[1] for p in report.players)


def test_no_analyst_no_report(data: DataSet) -> None:
    career = Career(data, 1, manager_team_id="t_0001")
    analyst = career.staff.analyst("t_0001")
    assert analyst is not None
    analyst.role = None  # moved out of the analyst role
    rival = next(t for t in career.world.teams if t != "t_0001")
    assert opponent_report(career, rival) is None
