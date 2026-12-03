"""Board rules: season goals, confidence changes, the season review, dismissal, budget
changes, and job offers (docs/management.md section 11). Randomness comes from the
caller's ``Rng``."""

from __future__ import annotations

from collections.abc import Mapping

from tacsim.core.rng import Rng
from tacsim.models.board import BoardGoal, BoardReview, BoardState, GoalKind
from tacsim.models.finance import TeamFinance
from tacsim.models.rules import BoardRules, band_value
from tacsim.models.world import WorldState

CONFIDENCE_MIN, CONFIDENCE_MAX = 0, 100


def _clamp(value: int) -> int:
    return max(CONFIDENCE_MIN, min(CONFIDENCE_MAX, value))


def reputation_rank(world: WorldState, team_id: str) -> int:
    """1 for the most reputable club in its region."""
    team = world.teams[team_id]
    rivals = sorted(
        (t for t in world.teams.values() if t.region is team.region),
        key=lambda t: (-t.reputation, t.id),
    )
    return [t.id for t in rivals].index(team_id) + 1


def season_goals(world: WorldState, team_id: str, rules: BoardRules) -> list[BoardGoal]:
    """Goals in line with the club's standing: a place in the region, an international
    event for big clubs, and no debt."""
    rank = reputation_rank(world, team_id)
    place = min(12, band_value(rules.place_goal_by_rank, rank) + rules.place_goal_slack)
    goals = [BoardGoal(GoalKind.PLACE, place)]
    if world.teams[team_id].reputation >= rules.qualify_goal_min_reputation:
        goals.append(BoardGoal(GoalKind.QUALIFY))
    goals.append(BoardGoal(GoalKind.SOLVENT))
    return goals


def init_board(world: WorldState, team_id: str, rules: BoardRules) -> BoardState:
    return BoardState(
        confidence=rules.start_confidence,
        manager_reputation=rules.start_manager_reputation,
        goals=season_goals(world, team_id, rules),
        clubs=[team_id],
    )


def mood(confidence: int) -> str:
    """A word for the board's confidence."""
    if confidence >= 80:
        return "delighted"
    if confidence >= 60:
        return "satisfied"
    if confidence >= 40:
        return "watching closely"
    if confidence >= 20:
        return "concerned"
    return "losing patience"


def event_result(
    state: BoardState,
    *,
    place: int,
    expected: int,
    champion: bool,
    rules: BoardRules,
) -> int:
    """Confidence after an event: points per place above or below what the club's
    reputation suggests, plus a bonus for a title. Returns the change."""
    change = (expected - place) * rules.event_points_per_place
    change = max(-rules.event_change_cap, min(rules.event_change_cap, change))
    if champion:
        change += rules.title_bonus
        state.titles += 1
        state.manager_reputation = _clamp(state.manager_reputation + rules.reputation_per_title)
    state.confidence = _clamp(state.confidence + change)
    return change


def qualified(state: BoardState, rules: BoardRules) -> None:
    if not state.qualified:
        state.qualified = True
        state.confidence = _clamp(state.confidence + rules.qualified_bonus)


def month_check(state: BoardState, funds: int, rules: BoardRules) -> bool:
    """Month close: debt costs confidence; funds below ``bankrupt_limit`` or confidence
    below ``emergency_threshold`` mean dismissal. Returns True when dismissed."""
    if funds < 0:
        state.confidence = _clamp(state.confidence - rules.debt_monthly_penalty)
    return funds < rules.bankrupt_limit or state.confidence < rules.emergency_threshold


def season_review(
    state: BoardState,
    *,
    season: int,
    team_id: str,
    place: int,
    funds: int,
    rules: BoardRules,
) -> BoardReview:
    """Season close: judge every goal, move confidence, and decide on dismissal."""
    before = state.confidence
    for goal in state.goals:
        if goal.kind is GoalKind.PLACE:
            goal.met = place <= goal.target
        elif goal.kind is GoalKind.QUALIFY:
            goal.met = state.qualified
        else:
            goal.met = funds >= 0
        state.confidence = _clamp(
            state.confidence + (rules.goal_weight if goal.met else -rules.goal_weight)
        )
        if goal.met:
            state.manager_reputation = _clamp(state.manager_reputation + rules.reputation_per_goal)
    fired = state.confidence < rules.fire_threshold
    review = BoardReview(
        season=season,
        team_id=team_id,
        goals=[BoardGoal(g.kind, g.target, g.met) for g in state.goals],
        confidence_before=before,
        confidence_after=state.confidence,
        fired=fired,
    )
    state.reviews.append(review)
    return review


def new_season(state: BoardState, world: WorldState, team_id: str, rules: BoardRules) -> None:
    """Season start: confidence drifts back toward the start value and new goals are set."""
    gap = rules.start_confidence - state.confidence
    state.confidence = _clamp(state.confidence + gap * rules.confidence_reversion_percent // 100)
    state.goals = season_goals(world, team_id, rules)
    state.qualified = False


def adjust_budget(finance: TeamFinance, confidence: int, rules: BoardRules) -> int:
    """A confident board adds to the transfer budget; a doubtful one cuts it. Returns the
    change."""
    if confidence >= rules.budget_bonus_confidence:
        change = finance.transfer_budget * rules.budget_bonus_percent // 100
    elif confidence <= rules.budget_cut_confidence:
        change = -(finance.transfer_budget * rules.budget_cut_percent // 100)
    else:
        change = 0
    finance.transfer_budget = max(0, finance.transfer_budget + change)
    return change


def dismiss(
    state: BoardState,
    world: WorldState,
    old_team: str,
    standings: Mapping[str, int],
    *,
    rng: Rng,
    rules: BoardRules,
) -> list[str]:
    """The manager is dismissed: reputation drops and a few clubs make offers.

    Offers come from clubs whose reputation is at most the manager's plus a margin,
    preferring clubs low in their regional standings (``standings``: team id -> place).
    """
    state.fired = True
    state.manager_reputation = _clamp(state.manager_reputation + rules.reputation_fired)
    ceiling = state.manager_reputation + rules.offer_reputation_margin
    eligible = [
        team_id
        for team_id in sorted(world.teams)
        if team_id != old_team and world.teams[team_id].reputation <= ceiling
    ]
    if not eligible:
        eligible = sorted(
            (t for t in world.teams if t != old_team), key=lambda t: world.teams[t].reputation
        )[: rules.offers * 2]
    ranked = sorted(eligible, key=lambda t: (-standings.get(t, 12), world.teams[t].reputation, t))
    pool = ranked[: rules.offers * 2]
    rng.shuffle(pool)
    state.offers = sorted(pool[: rules.offers])
    return state.offers


def take_job(state: BoardState, world: WorldState, team_id: str, rules: BoardRules) -> None:
    if team_id not in state.offers:
        raise ValueError("that club has not offered you a job")
    state.fired = False
    state.offers = []
    state.confidence = rules.new_club_confidence
    state.goals = season_goals(world, team_id, rules)
    state.qualified = False
    state.clubs.append(team_id)
