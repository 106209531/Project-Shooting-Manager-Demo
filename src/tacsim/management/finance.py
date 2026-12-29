"""Club finances (docs/management.md section 7).

Income: the regional league's yearly subsidy (week 1, scaled by the league's
reputation), monthly support for small clubs, a half share of ticket sales at every
regional series, player streams, sponsors (monthly plus
clause bonuses), advertising shoots, merchandise (from fans), international event
collections, a bonus for qualifying for an international event, and prize money.
Expenses: wages, operations, travel. Everything else that moves funds (transfer fees,
compensation, payouts) is booked as "transfers" when a month closes.

Budgets: the board gives a season pool split into a monthly wage budget, a season
transfer budget, and a monthly academy budget. The manager may re-split the pool (the
total stays the same). AI teams obey the same budgets.

All amounts are integers. Randomness comes from the caller's ``Rng`` (the finance stream).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from tacsim.core.rng import Rng
from tacsim.management.development import plan_for, stream_income
from tacsim.models.finance import (
    RECURRING,
    TIERS,
    Budget,
    Category,
    Collection,
    FinanceState,
    MonthRecord,
    ShootKind,
    ShootOffer,
    SponsorContract,
    SponsorDef,
    SponsorOffer,
    TeamFinance,
)
from tacsim.models.rules import FinanceRules, TrainingRules, band_value
from tacsim.models.world import ContractType, TeamRecord, WorldState

WEEKS_PER_SEASON = 52
HISTORY_MONTHS = 13
MONTHS_PER_SEASON = 13
SHOOT_FATIGUE_LIMIT = 50  # AI teams turn shoots down above this fatigue


def absolute_week(season: int, week: int) -> int:
    return season * WEEKS_PER_SEASON + week


# ------------------------------------------------------------------ booking


def _add(lines: dict[str, int], category: Category, amount: int) -> None:
    lines[category.value] = lines.get(category.value, 0) + amount


def note(finance: TeamFinance, category: Category, amount: int) -> None:
    """Record money that has already moved (wages, prizes)."""
    _add(finance.month, category, amount)
    _add(finance.season, category, amount)


def book(team: TeamRecord, finance: TeamFinance, category: Category, amount: int) -> None:
    """Move money and record it."""
    team.funds += amount
    note(finance, category, amount)


# ------------------------------------------------------------------ estimates


def wage_bill(world: WorldState, team_id: str, *, youth: bool | None = None) -> int:
    """Monthly wages (``youth``: True = academy stipends only, False = pros only)."""
    total = 0
    for player in world.active_players():
        contract = player.contract
        if contract is None or contract.team_id != team_id:
            continue
        is_youth = contract.type is ContractType.YOUTH
        if youth is None or youth == is_youth:
            total += contract.wage
    return total


def stipend(team: TeamRecord, rules: FinanceRules) -> int:
    """Monthly support for small clubs (by club reputation)."""
    return band_value(rules.stipend_support_bands, team.reputation)


def operations(team: TeamRecord, rules: FinanceRules) -> int:
    """Monthly running costs; a club in debt cuts them back automatically."""
    cost = rules.operations_base + rules.operations_per_reputation * team.reputation
    return cost * rules.debt_operations_percent // 100 if team.funds < 0 else cost


def merch(finance: TeamFinance, rules: FinanceRules) -> int:
    return finance.fans * rules.merch_per_thousand_fans // 1000


def collection_payment(finance: TeamFinance, rules: FinanceRules) -> int:
    return rules.collection_base + finance.fans * rules.collection_per_thousand_fans // 1000


def monthly_income(team: TeamRecord, finance: TeamFinance, rules: FinanceRules) -> int:
    """Recurring income per month (no prizes, bonuses, or shoots)."""
    return (
        stipend(team, rules)
        + finance.subsidy // MONTHS_PER_SEASON
        + sum(contract.monthly for contract in finance.sponsors)
        + merch(finance, rules)
        + len(finance.collections) * collection_payment(finance, rules)
    )


def monthly_costs(world: WorldState, team: TeamRecord, rules: FinanceRules) -> int:
    return wage_bill(world, team.id) + operations(team, rules)


def runway_months(
    world: WorldState, team: TeamRecord, finance: TeamFinance, rules: FinanceRules
) -> int | None:
    """Months until funds run out at the current recurring rate (None = not shrinking).

    One-off items (fees, prizes, travel) are left out, so a big purchase does not make
    the club look doomed.
    """
    net = monthly_income(team, finance, rules) - monthly_costs(world, team, rules)
    if net >= 0:
        return None
    return max(0, team.funds) // -net


def club_value(
    world: WorldState,
    team: TeamRecord,
    finance: TeamFinance,
    rules: FinanceRules,
    valuation: Callable[[str], int],
) -> int:
    """Squad value plus fan base plus cash."""
    squad = sum(valuation(pid) for pid in team.senior)
    return squad + finance.fans * rules.club_value_per_fan + team.funds


def recurring_lines(finance: TeamFinance) -> dict[str, int]:
    """Average of the recurring lines over the recorded months."""
    months = finance.history[-3:]
    if not months:
        return {}
    return {
        category.value: sum(m.lines.get(category.value, 0) for m in months) // len(months)
        for category in RECURRING
    }


# ------------------------------------------------------------------ setup and budgets


def sponsor_monthly(sponsor: SponsorDef, team: TeamRecord, rules: FinanceRules) -> int:
    """What a brand pays this club per month: bigger clubs earn more (50 + reputation)%."""
    value = sponsor.base_per_month * rules.sponsor_value_percent // 100
    return value * (50 + team.reputation) // 100 // 50 * 50


def eligible_sponsors(
    sponsors: Sequence[SponsorDef], team: TeamRecord, finance: TeamFinance
) -> list[SponsorDef]:
    taken = {contract.sponsor_id for contract in finance.sponsors}
    return [
        sponsor
        for sponsor in sponsors
        if sponsor.min_reputation <= team.reputation and sponsor.id not in taken
    ]


def _pick_sponsor(eligible: list[SponsorDef], rng: Rng) -> SponsorDef:
    """Richer brands are likelier (weight = base payment)."""
    return eligible[rng.weighted_index([max(1, s.base_per_month) for s in eligible])]


def init_finance(
    world: WorldState, sponsors: Sequence[SponsorDef], rules: FinanceRules, rng: Rng
) -> FinanceState:
    """Starting fans and sponsors for every team, then budgets."""
    state = FinanceState(teams={})
    for team_id in sorted(world.teams):
        team = world.teams[team_id]
        finance = TeamFinance(fans=team.reputation * rules.fans_per_reputation)
        count = min(rules.sponsor_slots, 1 + team.reputation // 30)
        for _ in range(count):
            eligible = eligible_sponsors(sponsors, team, finance)
            if not eligible:
                break
            sponsor = _pick_sponsor(eligible, rng)
            months = 1 + rng.randbelow(sponsor.duration_months)
            finance.sponsors.append(
                SponsorContract(sponsor.id, sponsor_monthly(sponsor, team, rules), months)
            )
        finance.month_start_funds = team.funds
        state.teams[team_id] = finance
    state.league_reputation = dict(rules.league_reputation_start)
    for team_id, finance in state.teams.items():
        finance.subsidy = league_subsidy(state, world.teams[team_id].region.value, rules)
    set_budgets(state, world, rules)
    return state


def surplus(world: WorldState, team: TeamRecord, rules: FinanceRules) -> int:
    """Funds above ``rich_reserve_months`` of running costs (0 for most clubs)."""
    reserve = monthly_costs(world, team, rules) * rules.rich_reserve_months
    return max(0, team.funds - reserve)


def surplus_upkeep(world: WorldState, team: TeamRecord, rules: FinanceRules) -> int:
    """Monthly scale upkeep on surplus cash above ``rich_reserve_months`` of costs."""
    return surplus(world, team, rules) * rules.rich_surplus_upkeep_permille // 1000


def is_rich(world: WorldState, team: TeamRecord, rules: FinanceRules) -> bool:
    return surplus(world, team, rules) > 0


def set_budgets(state: FinanceState, world: WorldState, rules: FinanceRules) -> None:
    """Season start: the board sets each team's budgets from its recurring income.

    Rich clubs (funds well above their running costs) get room to spend the surplus:
    more wage headroom and part of the surplus in the transfer budget.
    """
    for team_id in sorted(state.teams):
        team = world.teams[team_id]
        finance = state.teams[team_id]
        income = monthly_income(team, finance, rules)
        current = wage_bill(world, team_id, youth=False)
        # A club in debt loses the headroom over its current wages and must cut back.
        headroom = current * (100 + rules.wage_budget_headroom_percent) // 100
        finance.wage_budget = max(
            rules.wage_budget_floor,
            income * rules.wage_budget_percent // 100,
            headroom if team.funds >= 0 else 0,
        )
        finance.transfer_budget = max(0, team.funds) * rules.transfer_budget_percent // 100
        extra = surplus(world, team, rules)
        if extra:
            rich_headroom = current * (100 + rules.rich_wage_headroom_percent) // 100
            finance.wage_budget = max(finance.wage_budget, rich_headroom)
            finance.transfer_budget += extra * rules.rich_transfer_percent // 100
        finance.transfer_spent = 0
        finance.academy_budget = max(rules.academy_budget, wage_bill(world, team_id, youth=True))


def can_afford(
    state: FinanceState,
    world: WorldState,
    team_id: str,
    *,
    wage: int = 0,
    fee: int = 0,
    youth: bool = False,
) -> bool:
    """Would this signing stay inside the team's budgets?"""
    finance = state.teams[team_id]
    team = world.teams[team_id]
    if fee > 0 and (fee > team.funds or fee > finance.transfer_budget - finance.transfer_spent):
        return False
    if youth:
        return wage_bill(world, team_id, youth=True) + wage <= finance.academy_budget
    return wage_bill(world, team_id, youth=False) + wage <= finance.wage_budget


def spend_transfer(state: FinanceState, team_id: str, fee: int) -> None:
    state.teams[team_id].transfer_spent += fee


def move_budget(
    state: FinanceState, team_id: str, source: Budget, target: Budget, amount: int
) -> None:
    """Move money between budgets. Wage and academy budgets are monthly; one month of
    them is worth ``MONTHS_PER_SEASON`` of the transfer budget (``amount`` is monthly)."""
    if amount <= 0 or source is target:
        raise ValueError("move a positive amount between two different budgets")
    finance = state.teams[team_id]
    cost = amount * MONTHS_PER_SEASON if source is Budget.TRANSFERS else amount
    gain = amount * MONTHS_PER_SEASON if target is Budget.TRANSFERS else amount
    available = {
        Budget.WAGES: finance.wage_budget,
        Budget.TRANSFERS: finance.transfer_budget - finance.transfer_spent,
        Budget.ACADEMY: finance.academy_budget,
    }[source]
    if cost > available:
        raise ValueError(f"only {available:,} available in the {source.value} budget")
    for budget, change in ((source, -cost), (target, gain)):
        if budget is Budget.WAGES:
            finance.wage_budget += change
        elif budget is Budget.TRANSFERS:
            finance.transfer_budget += change
        else:
            finance.academy_budget += change


# ------------------------------------------------------------------ budget split


def budget_pool(finance: TeamFinance) -> int:
    """Everything the board gave for the season, in season money (monthly x 13)."""
    return (
        finance.wage_budget * MONTHS_PER_SEASON
        + finance.transfer_budget
        + finance.academy_budget * MONTHS_PER_SEASON
    )


def budget_minimums(state: FinanceState, world: WorldState, team_id: str) -> dict[Budget, int]:
    """What each budget is already committed to (monthly for wages and academy)."""
    return {
        Budget.WAGES: wage_bill(world, team_id, youth=False),
        Budget.TRANSFERS: state.teams[team_id].transfer_spent,
        Budget.ACADEMY: wage_bill(world, team_id, youth=True),
    }


def set_split(
    state: FinanceState, world: WorldState, team_id: str, *, wages: int, academy: int
) -> None:
    """Re-split the season pool: monthly ``wages`` and ``academy``, the rest is transfers."""
    finance = state.teams[team_id]
    pool = budget_pool(finance)
    transfers = pool - (wages + academy) * MONTHS_PER_SEASON
    minimum = budget_minimums(state, world, team_id)
    for budget, value in ((Budget.WAGES, wages), (Budget.ACADEMY, academy)):
        if value < minimum[budget]:
            raise ValueError(
                f"the {budget.value} budget cannot go below {minimum[budget]:,} a month"
            )
    if transfers < minimum[Budget.TRANSFERS]:
        raise ValueError(
            f"the transfer budget cannot go below the {minimum[Budget.TRANSFERS]:,} spent"
        )
    finance.wage_budget, finance.academy_budget, finance.transfer_budget = (
        wages,
        academy,
        transfers,
    )


# ------------------------------------------------------------------ league subsidy


def league_subsidy(state: FinanceState, region: str, rules: FinanceRules) -> int:
    """Per team, paid in week 1: more when the regional league has a better name."""
    reputation = state.league_reputation.get(region, 50)
    return rules.league_subsidy_per_team * (50 + reputation) // 100


def pay_league_subsidies(state: FinanceState, world: WorldState, rules: FinanceRules) -> None:
    for team_id in sorted(state.teams):
        team = world.teams[team_id]
        finance = state.teams[team_id]
        finance.subsidy = league_subsidy(state, team.region.value, rules)
        book(team, finance, Category.SUBSIDY, finance.subsidy)


def update_league_reputation(
    state: FinanceState,
    regions: Mapping[str, str],
    order: Sequence[str],
    rules: FinanceRules,
) -> dict[str, int]:
    """After an international event: regions whose teams beat the average gain
    reputation, the others lose it (zero-sum before clamping)."""
    points: dict[str, int] = {}
    entrants: dict[str, int] = {}
    for index, team_id in enumerate(order):
        region = regions[team_id]
        points[region] = points.get(region, 0) + band_value(
            rules.league_reputation_by_place, index + 1
        )
        entrants[region] = entrants.get(region, 0) + 1
    total = sum(points.values())
    changes: dict[str, int] = {}
    for region in sorted(entrants):
        change = round(points.get(region, 0) - total * entrants[region] / len(order))
        old = state.league_reputation.get(region, 50)
        new = max(rules.league_reputation_min, min(rules.league_reputation_max, old + change))
        state.league_reputation[region] = new
        changes[region] = new - old
    return changes


def revert_league_reputation(state: FinanceState, rules: FinanceRules) -> None:
    """Season start: every league drifts a little back toward 50."""
    for region, value in state.league_reputation.items():
        state.league_reputation[region] = value + (
            (50 - value) * rules.league_reputation_reversion_percent // 100
        )


# ------------------------------------------------------------------ results and events


@dataclass(frozen=True, slots=True)
class TicketSale:
    attendance: int  # the announced crowd
    price: int  # hundredths of funds per ticket
    gross: int
    share: int  # each team's half


def ticket_price(world: WorldState, team_a: str, team_b: str, rules: FinanceRules) -> int:
    """Ticket price in hundredths: dearer when better-known teams meet."""
    reputation = (world.teams[team_a].reputation + world.teams[team_b].reputation) // 2
    return (
        rules.ticket_price_base_hundredths
        + reputation * rules.ticket_price_per_reputation_hundredths
    )


def match_tickets(
    state: FinanceState,
    world: WorldState,
    team_a: str,
    team_b: str,
    *,
    rng: Rng,
    rules: FinanceRules,
) -> TicketSale:
    """Sell tickets for a regional series and split the takings equally between both teams.

    The crowd grows with both teams' fans, varies a little from match to match, and is
    capped by the arena.
    """
    fans = state.teams[team_a].fans + state.teams[team_b].fans
    expected = rules.attendance_base + fans * rules.attendance_per_thousand_fans // 1000
    noise = rules.attendance_noise_percent
    swing = rng.randbelow(2 * noise + 1) - noise if noise else 0
    attendance = max(0, min(rules.arena_capacity, expected * (100 + swing) // 100))
    price = ticket_price(world, team_a, team_b, rules)
    gross = attendance * price // 100
    share = gross // 2
    for team_id in (team_a, team_b):
        book(world.teams[team_id], state.teams[team_id], Category.TICKETS, share)
    return TicketSale(attendance=attendance, price=price, gross=gross, share=share)


def weekly_streams(
    state: FinanceState, world: WorldState, rules: TrainingRules
) -> dict[str, tuple[int, int]]:
    """Pay streaming income and add fans for every player with stream time.

    Returns team id -> (income, fans gained) for teams that streamed.
    """
    results: dict[str, tuple[int, int]] = {}
    for team_id in sorted(world.teams):
        team = world.teams[team_id]
        finance = state.teams[team_id]
        income = fans = 0
        for player_id in [*team.senior, *team.academy]:
            stream = plan_for(team, player_id, rules).stream
            if stream:
                income += stream_income(stream, finance.fans, rules)
                fans += stream * rules.stream_fans_per_point
        if income or fans:
            book(team, finance, Category.STREAMS, income)
            finance.fans += fans
            results[team_id] = (income, fans)
    return results


def series_fans(state: FinanceState, winner: str, loser: str, rules: FinanceRules) -> None:
    state.teams[winner].fans += rules.fans_per_series_win
    loser_finance = state.teams[loser]
    loser_finance.fans = max(0, loser_finance.fans + rules.fans_per_series_loss)


def placement_fans(
    state: FinanceState, order: Sequence[str], *, international: bool, rules: FinanceRules
) -> None:
    for index, team_id in enumerate(order):
        gain = band_value(rules.fans_by_place, index + 1)
        if international:
            gain = gain * rules.fans_international_percent // 100
        state.teams[team_id].fans += gain


def placement_bonuses(
    state: FinanceState,
    world: WorldState,
    *,
    sponsors: Mapping[str, SponsorDef],
    event_id: str,
    order: Sequence[str],
    rules: FinanceRules,
) -> dict[str, int]:
    """Pay sponsor clauses for placing at or above a threshold in ``event_id``."""
    paid: dict[str, int] = {}
    for index, team_id in enumerate(order):
        finance = state.teams[team_id]
        for contract in finance.sponsors:
            for clause in sponsors[contract.sponsor_id].clauses:
                if (
                    clause.kind == "placement"
                    and clause.event == event_id
                    and index + 1 <= clause.threshold
                ):
                    bonus = clause.bonus * rules.sponsor_value_percent // 100
                    book(world.teams[team_id], finance, Category.SPONSOR_BONUS, bonus)
                    paid[team_id] = paid.get(team_id, 0) + bonus
    return paid


def international_trip(
    state: FinanceState,
    world: WorldState,
    team_ids: Sequence[str],
    event_id: str,
    rules: FinanceRules,
) -> None:
    """Teams at an international event pay travel and start selling its collection."""
    bonus = rules.qualification_bonus.get(event_id, 0)
    for team_id in team_ids:
        finance = state.teams[team_id]
        team = world.teams[team_id]
        book(team, finance, Category.QUALIFICATION, bonus)
        book(team, finance, Category.TRAVEL, -rules.travel_per_international_event)
        finance.collections.append(Collection(event_id, world.season, rules.collection_months))


# ------------------------------------------------------------------ offers


@dataclass(frozen=True, slots=True)
class MonthReport:
    """What happened at a month close that the manager should hear about."""

    news: tuple[str, ...]


def _shoot_value(contract: SponsorContract, kind: ShootKind, rules: FinanceRules) -> int:
    percent = rules.shoot_day_percent if kind is ShootKind.DAY else rules.shoot_campaign_percent
    return contract.monthly * percent // 100


def do_shoot(
    state: FinanceState,
    world: WorldState,
    *,
    team_id: str,
    sponsor_id: str,
    player_id: str,
    kind: ShootKind,
    rules: FinanceRules,
) -> int:
    """Run an advertising shoot: income now, fatigue for the player, fans for a campaign."""
    finance = state.teams[team_id]
    contract = next((c for c in finance.sponsors if c.sponsor_id == sponsor_id), None)
    if contract is None:
        raise ValueError("that sponsor no longer backs the club")
    player = world.players[player_id]
    if player.team_id != team_id:
        raise ValueError(f"{player.handle} is no longer at the club")
    value = _shoot_value(contract, kind, rules)
    book(world.teams[team_id], finance, Category.SHOOTS, value)
    if kind is ShootKind.DAY:
        player.fatigue = min(100, player.fatigue + rules.shoot_day_fatigue)
    else:
        player.fatigue = min(100, player.fatigue + rules.shoot_campaign_fatigue)
        finance.fans += rules.shoot_campaign_fans
    return value


def request_chance(sponsor: SponsorDef, team: TeamRecord, rules: FinanceRules) -> int:
    """Percent chance a brand agrees when the manager asks for a sponsorship."""
    chance = (
        rules.request_base_percent
        + (team.reputation - sponsor.min_reputation) * rules.request_per_reputation_point
        - TIERS.index(sponsor.tier) * rules.request_tier_step_percent
    )
    return max(rules.request_min_percent, min(rules.request_max_percent, chance))


def request_sponsor(
    state: FinanceState,
    world: WorldState,
    *,
    team_id: str,
    sponsor: SponsorDef,
    rules: FinanceRules,
    rng: Rng,
) -> bool:
    """The manager asks a brand for a sponsorship. Yes: the contract starts now.
    No: that brand cannot be asked again for ``request_cooldown_weeks``."""
    team = world.teams[team_id]
    finance = state.teams[team_id]
    now = absolute_week(world.season, world.week)
    if len(finance.sponsors) >= rules.sponsor_slots:
        raise ValueError(f"all {rules.sponsor_slots} sponsor slots are taken")
    if any(contract.sponsor_id == sponsor.id for contract in finance.sponsors):
        raise ValueError(f"{sponsor.name} already sponsors the club")
    if state.request_cooldowns.get(sponsor.id, 0) > now:
        weeks = state.request_cooldowns[sponsor.id] - now
        raise ValueError(f"{sponsor.name} said no recently; ask again in {weeks} weeks")
    if state.requests_this_month >= rules.requests_per_month:
        raise ValueError(f"only {rules.requests_per_month} requests a month")
    state.requests_this_month += 1
    if rng.randbelow(100) >= request_chance(sponsor, team, rules):
        state.request_cooldowns[sponsor.id] = now + rules.request_cooldown_weeks
        return False
    state.sponsor_offers = [o for o in state.sponsor_offers if o.sponsor_id != sponsor.id]
    finance.sponsors.append(
        SponsorContract(sponsor.id, sponsor_monthly(sponsor, team, rules), sponsor.duration_months)
    )
    return True


def accept_sponsor(
    state: FinanceState, offer: SponsorOffer, rules: FinanceRules, team_id: str
) -> None:
    finance = state.teams[team_id]
    if len(finance.sponsors) >= rules.sponsor_slots:
        raise ValueError(f"all {rules.sponsor_slots} sponsor slots are taken")
    if offer not in state.sponsor_offers:
        raise ValueError("that offer has expired")
    state.sponsor_offers.remove(offer)
    finance.sponsors.append(SponsorContract(offer.sponsor_id, offer.monthly, offer.months))


def _offers(
    state: FinanceState,
    world: WorldState,
    *,
    sponsors: Sequence[SponsorDef],
    rules: FinanceRules,
    rng: Rng,
    manager: str | None,
    now: int,
    news: list[str],
    names: Mapping[str, str],
) -> None:
    for team_id in sorted(state.teams):
        team = world.teams[team_id]
        finance = state.teams[team_id]
        if len(finance.sponsors) < rules.sponsor_slots and rng.randbelow(100) < (
            rules.sponsor_offer_chance_percent
        ):
            pending: set[str] = (
                {o.sponsor_id for o in state.sponsor_offers} if team_id == manager else set()
            )
            eligible = [
                s for s in eligible_sponsors(sponsors, team, finance) if s.id not in pending
            ]
            if eligible:
                sponsor = _pick_sponsor(eligible, rng)
                monthly = sponsor_monthly(sponsor, team, rules)
                if team_id == manager:
                    state.sponsor_offers.append(
                        SponsorOffer(
                            sponsor.id,
                            monthly,
                            sponsor.duration_months,
                            now + rules.sponsor_offer_weeks,
                        )
                    )
                    news.append(f"Sponsor offer: {sponsor.name}, {monthly:,} per month")
                else:
                    finance.sponsors.append(
                        SponsorContract(sponsor.id, monthly, sponsor.duration_months)
                    )
        for contract in list(finance.sponsors):
            if not team.roster or rng.randbelow(100) >= rules.shoot_chance_percent:
                continue
            player_id = team.roster[rng.randbelow(len(team.roster))]
            if team_id == manager:
                state.shoot_offers.append(
                    ShootOffer(
                        contract.sponsor_id,
                        player_id,
                        contract.monthly,
                        now + rules.sponsor_offer_weeks,
                    )
                )
                news.append(
                    f"{names.get(contract.sponsor_id, contract.sponsor_id)} wants "
                    f"{world.players[player_id].handle} for an advertising shoot"
                )
            elif world.players[player_id].fatigue <= SHOOT_FATIGUE_LIMIT:
                do_shoot(
                    state,
                    world,
                    team_id=team_id,
                    sponsor_id=contract.sponsor_id,
                    player_id=player_id,
                    kind=ShootKind.DAY,
                    rules=rules,
                )


# ------------------------------------------------------------------ month close


def close_month(  # noqa: PLR0917 - one entry point for the career loop
    state: FinanceState,
    world: WorldState,
    sponsors: Sequence[SponsorDef],
    rules: FinanceRules,
    rng: Rng,
    manager: str | None,
    wages_paid: Mapping[str, int],
) -> MonthReport:
    """Every 4 weeks, after wages: income, costs, offers, then close the books."""
    by_id = {sponsor.id: sponsor for sponsor in sponsors}
    names = {sponsor.id: sponsor.name for sponsor in sponsors}
    now = absolute_week(world.season, world.week)
    news: list[str] = []
    for team_id in sorted(state.teams):
        team = world.teams[team_id]
        finance = state.teams[team_id]
        note(finance, Category.WAGES, -wages_paid.get(team_id, 0))
        book(team, finance, Category.STIPEND, stipend(team, rules))
        book(
            team,
            finance,
            Category.OPERATIONS,
            -(operations(team, rules) + surplus_upkeep(world, team, rules)),
        )
        book(team, finance, Category.MERCH, merch(finance, rules))
        for contract in list(finance.sponsors):
            book(team, finance, Category.SPONSORS, contract.monthly)
            for clause in by_id[contract.sponsor_id].clauses:
                if clause.kind == "reputation" and team.reputation >= clause.threshold:
                    bonus = clause.bonus * rules.sponsor_value_percent // 100
                    book(team, finance, Category.SPONSOR_BONUS, bonus)
            contract.months_left -= 1
            if contract.months_left <= 0:
                finance.sponsors.remove(contract)
                if team_id == manager:
                    news.append(f"Sponsorship with {names[contract.sponsor_id]} has ended")
        for collection in list(finance.collections):
            book(team, finance, Category.COLLECTIONS, collection_payment(finance, rules))
            collection.months_left -= 1
            if collection.months_left <= 0:
                finance.collections.remove(collection)
        finance.fans -= finance.fans * rules.fans_monthly_decay_permille // 1000
    state.requests_this_month = 0
    state.request_cooldowns = {k: v for k, v in state.request_cooldowns.items() if v > now}
    state.sponsor_offers = [o for o in state.sponsor_offers if o.expires > now]
    state.shoot_offers = [o for o in state.shoot_offers if o.expires > now]
    _offers(
        state,
        world,
        sponsors=sponsors,
        rules=rules,
        rng=rng,
        manager=manager,
        now=now,
        news=news,
        names=names,
    )
    for team_id in sorted(state.teams):
        _close_books(state.teams[team_id], world.teams[team_id], world)
    if manager is not None:
        news += warnings(state, world, manager, rules)
    return MonthReport(tuple(news))


def _close_books(finance: TeamFinance, team: TeamRecord, world: WorldState) -> None:
    recorded = sum(finance.month.values())
    other = team.funds - finance.month_start_funds - recorded
    if other:
        note(finance, Category.TRANSFERS, other)
    finance.history.append(MonthRecord(world.season, world.week, dict(finance.month), team.funds))
    del finance.history[:-HISTORY_MONTHS]
    finance.month = {}
    finance.month_start_funds = team.funds


def warnings(
    state: FinanceState, world: WorldState, team_id: str, rules: FinanceRules
) -> list[str]:
    """The finance director's notes for the manager."""
    team = world.teams[team_id]
    finance = state.teams[team_id]
    notes: list[str] = []
    income = monthly_income(team, finance, rules)
    wages = wage_bill(world, team_id)
    if income and wages * 100 > income * rules.wage_income_warning_percent:
        notes.append(
            f"Finance: wages are {wages * 100 // income}% of recurring income "
            f"(keep under {rules.wage_income_warning_percent}%)"
        )
    costs = monthly_costs(world, team, rules)
    if team.funds < 0:
        notes.append("Finance: the club is in debt. Cut wages or sell a player")
    elif costs and team.funds < costs * rules.reserve_months_warning:
        notes.append(
            f"Finance: cash covers less than {rules.reserve_months_warning} months of costs"
        )
    return notes


def new_season(state: FinanceState, world: WorldState, rules: FinanceRules) -> None:
    for finance in state.teams.values():
        finance.last_season = dict(finance.season)
        finance.season = {}
    revert_league_reputation(state, rules)
    for team_id, finance in state.teams.items():
        finance.subsidy = league_subsidy(state, world.teams[team_id].region.value, rules)
    set_budgets(state, world, rules)
