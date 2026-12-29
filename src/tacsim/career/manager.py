"""Actions the human manager can take on their own team. Every action enforces the same
rules as the AI (docs/management.md) and raises ``RuleViolationError`` with a reason."""

from __future__ import annotations

from dataclasses import dataclass

from tacsim.ai.roster_ai import market_wage, valuation, youth_wage
from tacsim.career.season import Career
from tacsim.core.seeds import rng_for
from tacsim.management import finance as money
from tacsim.management import staff as crew
from tacsim.management.contracts import (
    Payment,
    RuleViolationError,
    eligible_to_play,
    promote_to_pro,
    renew,
    sign_pro,
    sign_youth,
    terminate,
    transfer,
)
from tacsim.management.development import check_plan, plan_for
from tacsim.management.scouting import scouted_range
from tacsim.models.finance import Budget, ShootKind
from tacsim.models.staff import Knowledge, StaffMember, StaffRole
from tacsim.models.world import CORE_ATTRIBUTES, PlayerRecord, TeamRecord, TrainingPlan

OWN_KNOWLEDGE = 100


def my_team(career: Career) -> TeamRecord:
    if career.manager_team_id is None:
        raise RuleViolationError("this career has no manager team")
    return career.world.teams[career.manager_team_id]


def set_starters(career: Career, starter_ids: list[str]) -> None:
    team = my_team(career)
    world, rules = career.world, career.rules
    if len(starter_ids) != rules.roster.starters or len(set(starter_ids)) != len(starter_ids):
        raise RuleViolationError(f"pick exactly {rules.roster.starters} different starters")
    for player_id in starter_ids:
        if player_id not in team.senior:
            raise RuleViolationError(
                f"{world.players[player_id].handle} is not in the senior squad"
            )
        if not eligible_to_play(world.players[player_id], rules):
            raise RuleViolationError(f"{world.players[player_id].handle} cannot play")
    team.bench = [pid for pid in team.senior if pid not in starter_ids]
    team.roster = list(starter_ids)


def training_plan(career: Career, player_id: str) -> TrainingPlan:
    return plan_for(my_team(career), player_id, career.rules.training)


def set_training_plan(career: Career, player_ids: list[str], plan: TrainingPlan) -> None:
    """Give each of these players (senior or academy) the same weekly plan."""
    team = my_team(career)
    try:
        check_plan(plan, career.rules.training)
    except ValueError as error:
        raise RuleViolationError(str(error)) from error
    members = {*team.senior, *team.academy}
    for player_id in player_ids:
        if player_id not in members:
            raise RuleViolationError(f"{career.world.players[player_id].handle} is not your player")
    for player_id in player_ids:
        team.training[player_id] = plan


def apply_training_preset(career: Career, player_ids: list[str], name: str) -> TrainingPlan:
    for preset in career.rules.training.presets:
        if preset.name == name:
            plan = TrainingPlan(
                attributes=preset.attributes,
                practice=preset.practice,
                rest=preset.rest,
                stream=preset.stream,
            )
            set_training_plan(career, player_ids, plan)
            return plan
    raise RuleViolationError(f"unknown training preset {name}")


def asking_wage(player: PlayerRecord) -> int:
    """The wage a free agent really wants (hidden from the manager)."""
    return market_wage(player)


def suggested_wage(career: Career, player: PlayerRecord) -> int:
    """The manager's estimate of the asking wage, from what they know of the player."""
    if player.team_id == my_team(career).id:
        return market_wage(player)
    low, high = scouted(career, player)["average"]
    return max(1500, ((low + high) // 2 - 600) * 6) // 50 * 50


def _check_wage(career: Career, wage: int, *, youth: bool = False) -> None:
    team = my_team(career)
    if not money.can_afford(career.finance, career.world, team.id, wage=wage, youth=youth):
        finance = career.finance.teams[team.id]
        limit = finance.academy_budget if youth else finance.wage_budget
        current = money.wage_bill(career.world, team.id, youth=youth)
        raise RuleViolationError(
            f"over the {'academy' if youth else 'wage'} budget: {current:,} + {wage:,} "
            f"> {limit:,} per month (move money in Finances)"
        )


def sign_free_agent(career: Career, player_id: str, *, wage: int, seasons: int) -> list[Payment]:
    """The player accepts any wage at or above what they ask (which the manager cannot see)."""
    team = my_team(career)
    if wage < asking_wage(career.world.players[player_id]):
        raise RuleViolationError(
            f"{career.world.players[player_id].handle} turned the offer down: too low"
        )
    _check_wage(career, wage)
    payments = sign_pro(
        career.world,
        player_id,
        team.id,
        wage=wage,
        seasons=seasons,
        calendar=career.calendar,
        rules=career.rules,
    )
    career.news(f"Signed {career.world.players[player_id].handle} ({seasons} seasons)")
    return payments


def sign_prospect(career: Career, player_id: str, *, seasons: int) -> None:
    team = my_team(career)
    _check_wage(career, youth_wage(career.world.players[player_id], career.rules), youth=True)
    sign_youth(
        career.world,
        player_id,
        team.id,
        seasons=seasons,
        calendar=career.calendar,
        rules=career.rules,
    )
    career.news(f"Signed prospect {career.world.players[player_id].handle} to the academy")


def promote(career: Career, player_id: str, *, wage: int, seasons: int) -> None:
    _check_wage(career, wage)
    promote_to_pro(career.world, player_id, wage=wage, seasons=seasons, rules=career.rules)
    career.news(f"Promoted {career.world.players[player_id].handle} to a pro contract")


def renew_player(career: Career, player_id: str, *, wage: int, seasons: int) -> None:
    player = career.world.players[player_id]
    if player.team_id != my_team(career).id:
        raise RuleViolationError(f"{player.handle} is not your player")
    current = player.contract.wage if player.contract else 0
    if wage > current:
        _check_wage(career, wage - current)
    renew(career.world, player_id, wage=wage, seasons=seasons, rules=career.rules)
    career.news(f"Renewed {player.handle} for {seasons} more seasons")


def release_player(career: Career, player_id: str, *, payout_percent: int = 50) -> Payment:
    player = career.world.players[player_id]
    if player.team_id != my_team(career).id:
        raise RuleViolationError(f"{player.handle} is not your player")
    payment = terminate(career.world, player_id, payout_percent=payout_percent, rules=career.rules)
    career.news(f"Released {player.handle} (paid {payment.amount:,})")
    return payment


@dataclass(frozen=True, slots=True)
class BidResult:
    accepted: bool
    reason: str
    payments: tuple[Payment, ...] = ()


def bid_for_player(
    career: Career, player_id: str, *, fee: int, wage: int, seasons: int
) -> BidResult:
    """AI sellers accept a fee at or above the player's valuation (or release clause)."""
    my_team(career)
    player = career.world.players[player_id]
    if player.contract is None:
        raise RuleViolationError(f"{player.handle} is a free agent; sign them instead")
    if player.team_id == my_team(career).id:
        raise RuleViolationError(f"{player.handle} is already on your team")
    if fee < valuation(player):
        return BidResult(False, f"rejected: they want at least {valuation(player):,}")
    return _complete_bid(career, player_id, fee=fee, wage=wage, seasons=seasons)


def _complete_bid(
    career: Career, player_id: str, *, fee: int, wage: int, seasons: int
) -> BidResult:
    world = career.world
    team = my_team(career)
    player = world.players[player_id]
    if team.funds < fee:
        return BidResult(False, "rejected: not enough funds")
    finance = career.finance.teams[team.id]
    left = finance.transfer_budget - finance.transfer_spent
    if fee > left:
        return BidResult(False, f"blocked: only {left:,} left in the transfer budget")
    if not money.can_afford(career.finance, world, team.id, wage=wage):
        return BidResult(False, "blocked: the wage would break the wage budget")
    payments = transfer(
        world,
        player_id,
        team.id,
        fee=fee,
        wage=wage,
        seasons=seasons,
        calendar=career.calendar,
        rules=career.rules,
    )
    money.spend_transfer(career.finance, team.id, fee)
    career.news(f"Bought {player.handle} for {fee:,}")
    return BidResult(True, "accepted", tuple(payments))


def knowledge(career: Career, player: PlayerRecord) -> Knowledge:
    """How well the club knows a player: exact for its own, else what scouts found."""
    if player.team_id == my_team(career).id:
        return Knowledge(OWN_KNOWLEDGE, OWN_KNOWLEDGE)
    return crew.knowledge_of(career.staff, player.id, career.rules.staff)


def scouted(
    career: Career, player: PlayerRecord, *, at_least: int = 0
) -> dict[str, tuple[int, int]]:
    """Ratings as the manager sees them: exact for their own players, ranges otherwise
    (±5.00 for a player nobody has scouted). ``at_least`` raises the knowledge used, for
    the analyst's view of an opponent."""
    known = knowledge(career, player)
    team_id = my_team(career).id
    values = {name: player.ratings[name] for name in CORE_ATTRIBUTES}
    values["average"] = player.average
    values["potential"] = player.potential
    width = career.rules.staff.unknown_width
    return {
        name: scouted_range(
            value,
            max(at_least, known.potential if name == "potential" else known.ability),
            seed=career.seed,
            team_id=team_id,
            player_id=player.id,
            field=name,
            full_width=width,
        )
        for name, value in values.items()
    }


# ------------------------------------------------------------------ staff


def hire_staff(career: Career, member_id: str, role: StaffRole) -> StaffMember:
    try:
        member = crew.hire(
            career.staff,
            career.world,
            member_id,
            my_team(career).id,
            role=role,
            rules=career.rules.staff,
        )
    except ValueError as error:
        raise RuleViolationError(str(error)) from error
    career.news(f"Hired {member.name} as {role.value.replace('_', ' ')} ({member.wage:,}/month)")
    return member


def _own_staff(career: Career, member_id: str) -> StaffMember:
    member = career.staff.members.get(member_id)
    if member is None or member.team_id != my_team(career).id:
        raise RuleViolationError("not one of your staff")
    return member


def release_staff(career: Career, member_id: str) -> int:
    member = _own_staff(career, member_id)
    payment = crew.release(
        career.staff, career.finance, career.world, member_id, career.rules.staff
    )
    career.news(f"Released {member.name} (paid {payment:,})")
    return payment


def set_staff_role(career: Career, member_id: str, role: StaffRole) -> None:
    _own_staff(career, member_id)
    try:
        crew.set_role(career.staff, member_id, role, career.rules.staff)
    except ValueError as error:
        raise RuleViolationError(str(error)) from error


def send_scout(career: Career, member_id: str, player_id: str) -> None:
    """Send a scout to watch a player; the report comes after ``scout_weeks``."""
    player = career.world.players[player_id]
    if player.team_id == my_team(career).id:
        raise RuleViolationError(f"{player.handle} is already your player")
    try:
        crew.start_mission(
            career.staff, member_id, player_id, my_team(career).id, career.rules.staff
        )
    except ValueError as error:
        raise RuleViolationError(str(error)) from error


def idle_scout(career: Career) -> StaffMember | None:
    busy = {m.staff_id for m in career.staff.missions}
    scouts = career.staff.in_role(my_team(career).id, StaffRole.SCOUT)
    free = [s for s in scouts if s.id not in busy]
    return max(free, key=lambda s: (s.skills["ability_analysis"], s.id), default=None)


def best_negotiator(career: Career) -> StaffMember | None:
    scouts = career.staff.in_role(my_team(career).id, StaffRole.SCOUT)
    return max(scouts, key=lambda s: (s.skills["negotiation"], s.id), default=None)


@dataclass(frozen=True, slots=True)
class ScoutDeal:
    signed: bool
    reason: str
    price: int = 0


def _talks(career: Career, player: PlayerRecord, asking: int) -> tuple[StaffMember, int]:
    """Run the negotiation. Returns the scout and the agreed price (raises on collapse)."""
    scout = best_negotiator(career)
    if scout is None:
        raise RuleViolationError("you have no scout to negotiate for you")
    world = career.world
    blocked = career.staff.talks_blocked.get(player.id, 0)
    now = money.absolute_week(world.season, world.week)
    if blocked > now:
        raise RuleViolationError(f"{player.handle} will not talk again until later")
    rng = rng_for(career.seed, "negotiation", world.season, world.week, player.id)
    result = crew.negotiate(scout.skills["negotiation"], asking, rng, career.rules.staff)
    if not result.agreed:
        career.staff.talks_blocked[player.id] = now + career.rules.staff.talks_blocked_weeks
        career.news(f"Talks with {player.handle} collapsed ({scout.name} negotiating)")
        raise RuleViolationError(
            f"talks collapsed: {player.handle} will not talk for "
            f"{career.rules.staff.talks_blocked_weeks} weeks"
        )
    return scout, result.price


def sign_via_scout(career: Career, player_id: str, *, max_wage: int, seasons: int) -> ScoutDeal:
    """Your best negotiator talks to a free agent; signs only at or below ``max_wage``."""
    player = career.world.players[player_id]
    scout, wage = _talks(career, player, asking_wage(player))
    if wage > max_wage:
        return ScoutDeal(False, f"{scout.name}: they want {wage:,} a month, over your limit")
    _sign_at(career, player_id, wage, seasons)
    return ScoutDeal(True, f"{scout.name} signed {player.handle} for {wage:,} a month", wage)


def _sign_at(career: Career, player_id: str, wage: int, seasons: int) -> None:
    """Sign at the negotiated wage (a good negotiator can get below the asking wage)."""
    team = my_team(career)
    _check_wage(career, wage)
    sign_pro(
        career.world,
        player_id,
        team.id,
        wage=wage,
        seasons=seasons,
        calendar=career.calendar,
        rules=career.rules,
    )
    career.news(f"Signed {career.world.players[player_id].handle} ({seasons} seasons)")


def bid_via_scout(
    career: Career, player_id: str, *, max_fee: int, wage: int, seasons: int
) -> BidResult:
    """Your best negotiator talks to the selling club; pays at most ``max_fee``."""
    player = career.world.players[player_id]
    if player.contract is None:
        raise RuleViolationError(f"{player.handle} is a free agent; sign them instead")
    if player.team_id == my_team(career).id:
        raise RuleViolationError(f"{player.handle} is already on your team")
    scout, fee = _talks(career, player, valuation(player))
    if fee > max_fee:
        return BidResult(False, f"{scout.name}: they want {fee:,}, over your limit")
    return _complete_bid(career, player_id, fee=fee, wage=wage, seasons=seasons)


# ------------------------------------------------------------------ finances


def accept_sponsor(career: Career, index: int) -> str:
    offers = career.finance.sponsor_offers
    if not 0 <= index < len(offers):
        raise RuleViolationError("that offer is no longer available")
    offer = offers[index]
    try:
        money.accept_sponsor(career.finance, offer, career.rules.finance, my_team(career).id)
    except ValueError as error:
        raise RuleViolationError(str(error)) from error
    name = sponsor_name(career, offer.sponsor_id)
    career.news(f"Signed sponsor {name}: {offer.monthly:,} per month for {offer.months} months")
    return name


def request_sponsor(career: Career, sponsor_id: str) -> bool:
    """Ask a brand for a sponsorship. Returns True if it agreed (contract signed)."""
    sponsor = next((s for s in career.sponsors if s.id == sponsor_id), None)
    if sponsor is None:
        raise RuleViolationError("unknown sponsor")
    world = career.world
    rng = rng_for(career.seed, "finance", "request", world.season, world.week, sponsor_id)
    try:
        agreed = money.request_sponsor(
            career.finance,
            world,
            team_id=my_team(career).id,
            sponsor=sponsor,
            rules=career.rules.finance,
            rng=rng,
        )
    except ValueError as error:
        raise RuleViolationError(str(error)) from error
    if agreed:
        monthly = career.finance.teams[my_team(career).id].sponsors[-1].monthly
        career.news(f"{sponsor.name} agreed to sponsor the club: {monthly:,} per month")
    return agreed


def set_budget_split(career: Career, *, wages: int, academy: int) -> None:
    try:
        money.set_split(
            career.finance, career.world, my_team(career).id, wages=wages, academy=academy
        )
    except ValueError as error:
        raise RuleViolationError(str(error)) from error


def decline_sponsor(career: Career, index: int) -> None:
    offers = career.finance.sponsor_offers
    if not 0 <= index < len(offers):
        raise RuleViolationError("that offer is no longer available")
    offers.pop(index)


def answer_shoot(career: Career, index: int, kind: ShootKind | None) -> int:
    """Accept a shoot as a one-day shoot or a campaign, or decline it (``kind=None``)."""
    offers = career.finance.shoot_offers
    if not 0 <= index < len(offers):
        raise RuleViolationError("that shoot is no longer available")
    offer = offers.pop(index)
    if kind is None:
        return 0
    try:
        value = money.do_shoot(
            career.finance,
            career.world,
            team_id=my_team(career).id,
            sponsor_id=offer.sponsor_id,
            player_id=offer.player_id,
            kind=kind,
            rules=career.rules.finance,
        )
    except ValueError as error:
        raise RuleViolationError(str(error)) from error
    handle = career.world.players[offer.player_id].handle
    career.news(f"{handle} did a {kind.value} shoot for {sponsor_name(career, offer.sponsor_id)}")
    return value


def move_budget(career: Career, source: Budget, target: Budget, amount: int) -> None:
    try:
        money.move_budget(career.finance, my_team(career).id, source, target, amount)
    except ValueError as error:
        raise RuleViolationError(str(error)) from error


def sponsor_name(career: Career, sponsor_id: str) -> str:
    return next((s.name for s in career.sponsors if s.id == sponsor_id), sponsor_id)
