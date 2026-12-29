"""Contracts, signings, transfers, and compensation (docs/management.md sections 1-3).

Every action validates the rules first and raises :class:`RuleViolationError` with a readable
reason; nothing is changed when a rule fails.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

from tacsim.management.windows import WindowCalendar, competitive_season
from tacsim.models.rules import Rules
from tacsim.models.world import Contract, ContractType, PlayerRecord, Stint, TeamRecord, WorldState


class RuleViolationError(ValueError):
    """A management action broke a rule. The message says which one."""


@dataclass(frozen=True, slots=True)
class PreContract:
    team_id: str
    wage: int
    seasons: int


@dataclass(frozen=True, slots=True)
class Payment:
    payer: str | None
    payee: str
    amount: int
    reason: str


# ------------------------------------------------------------------ helpers


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise RuleViolationError(reason)


def is_prospect(player: PlayerRecord, rules: Rules) -> bool:
    return player.age < rules.ages.pro_min


def available_to_play(player: PlayerRecord, rules: Rules) -> bool:
    """Eligible and not out injured or held up by a random event."""
    return eligible_to_play(player, rules) and player.unavailable_weeks == 0


def eligible_to_play(player: PlayerRecord, rules: Rules) -> bool:
    """Only players on pro contracts aged 18+ may play tier-1 matches."""
    contract = player.contract
    return (
        not player.retired
        and player.age >= rules.ages.pro_min
        and contract is not None
        and contract.type is ContractType.PRO
    )


def teams_in_season(player: PlayerRecord, season: int) -> set[str]:
    return {stint.team_id for stint in player.history if stint.season == season}


def check_movement(
    world: WorldState, player: PlayerRecord, team_id: str, window_id: str, rules: Rules
) -> None:
    """One move per window, at most N teams per season (owner rules)."""
    _require(
        player.last_move_window != window_id,
        f"{player.handle} already moved in this window ({window_id})",
    )
    season = competitive_season(world.season, world.week)
    seen = teams_in_season(player, season)
    _require(
        team_id in seen or len(seen) < rules.transfers.max_teams_per_season,
        f"{player.handle} has already played for "
        f"{rules.transfers.max_teams_per_season} teams in season {season}",
    )


def _record_move(world: WorldState, player: PlayerRecord, team_id: str, window_id: str) -> None:
    season = competitive_season(world.season, world.week)
    player.last_move_window = window_id
    player.move_seasons.append(season)
    if team_id not in teams_in_season(player, season):
        player.history.append(Stint(season, team_id, player.age))


def _detach(world: WorldState, player: PlayerRecord) -> None:
    for team in world.teams.values():
        for group in (team.roster, team.bench, team.academy):
            if player.id in group:
                group.remove(player.id)


def _senior_room(team: TeamRecord, rules: Rules) -> bool:
    return len(team.senior) < rules.roster.senior_max


def _window(calendar: WindowCalendar, world: WorldState, *, emergency: bool) -> str:
    window_id = calendar.window_id(world.season, world.week)
    if window_id is not None:
        return window_id
    _require(emergency, "the transfer window is closed")
    return calendar.next_window_id(world.season, world.week)


# ------------------------------------------------------------------ compensation


def training_compensation(player: PlayerRecord, from_team: str | None, rules: Rules) -> int:
    """Owed by the new team when an out-of-contract player aged <= 22 changes team."""
    transfers = rules.transfers
    if from_team is None or player.age > transfers.training_compensation_max_age:
        return 0
    seasons = len({stint.season for stint in player.history if stint.team_id == from_team})
    return min(
        transfers.training_compensation_cap, seasons * transfers.training_compensation_per_season
    )


def solidarity_shares(player: PlayerRecord, fee: int, rules: Rules) -> dict[str, int]:
    """5% of a fee, split by seasons each team held the player between ages 16 and 21."""
    transfers = rules.transfers
    pot = fee * transfers.solidarity_percent // 100
    counts = Counter(
        stint.team_id
        for stint in player.history
        if transfers.solidarity_age_min <= stint.age <= transfers.solidarity_age_max
    )
    total = sum(counts.values())
    if pot == 0 or total == 0:
        return {}
    shares = {team_id: pot * count // total for team_id, count in sorted(counts.items())}
    remainder = pot - sum(shares.values())
    if remainder:
        first = sorted(shares)[0]
        shares[first] += remainder
    return shares


def _pay(world: WorldState, payment: Payment) -> None:
    if payment.payer is not None:
        world.teams[payment.payer].funds -= payment.amount
    if payment.payee in world.teams:
        world.teams[payment.payee].funds += payment.amount


def _last_team(player: PlayerRecord) -> str | None:
    return player.history[-1].team_id if player.history else None


# ------------------------------------------------------------------ signings


def sign_pro(
    world: WorldState,
    player_id: str,
    team_id: str,
    *,
    wage: int,
    seasons: int,
    calendar: WindowCalendar,
    rules: Rules,
    release_clause: int | None = None,
    emergency: bool = False,
) -> list[Payment]:
    """Sign a free agent (or the team's own academy player) to a pro contract."""
    player, team = world.players[player_id], world.teams[team_id]
    contracts = rules.contracts
    _require(not player.retired, f"{player.handle} is retired")
    _require(player.age >= rules.ages.pro_min, f"pro contracts need age {rules.ages.pro_min}+")
    _require(
        contracts.pro_min_seasons <= seasons <= contracts.pro_max_seasons,
        f"pro contracts last {contracts.pro_min_seasons}-{contracts.pro_max_seasons} seasons",
    )
    current = player.contract
    own_academy = current is not None and current.team_id == team_id
    _require(current is None or own_academy, f"{player.handle} is under contract elsewhere")
    _require(_senior_room(team, rules), f"{team.tag} has no senior roster space")
    if emergency:
        eligible = sum(1 for pid in team.senior if eligible_to_play(world.players[pid], rules))
        _require(eligible < rules.roster.starters, "emergency signings need fewer than 5 players")
        _require(current is None, "emergency signings are free agents only")
    window_id = _window(calendar, world, emergency=emergency)
    payments: list[Payment] = []
    if not own_academy:
        check_movement(world, player, team_id, window_id, rules)
        previous = _last_team(player)
        amount = training_compensation(player, previous, rules) if previous != team_id else 0
        if amount and previous is not None:
            payments.append(Payment(team_id, previous, amount, "training compensation"))
    start = competitive_season(world.season, world.week)
    _detach(world, player)
    player.contract = Contract(
        type=ContractType.PRO,
        team_id=team_id,
        wage=wage,
        start_season=start,
        end_season=start + seasons - 1,
        release_clause=release_clause,
    )
    team.bench.append(player.id)
    if not own_academy:
        _record_move(world, player, team_id, window_id)
    for payment in payments:
        _pay(world, payment)
    return payments


def sign_youth(
    world: WorldState,
    player_id: str,
    team_id: str,
    *,
    seasons: int,
    calendar: WindowCalendar,
    rules: Rules,
) -> list[Payment]:
    """Sign an unsigned 16-17 year-old prospect to the academy."""
    player, team = world.players[player_id], world.teams[team_id]
    ages, contracts = rules.ages, rules.contracts
    _require(not player.retired, f"{player.handle} is retired")
    _require(
        ages.youth_min <= player.age <= ages.youth_max,
        f"youth contracts are for ages {ages.youth_min}-{ages.youth_max}",
    )
    _require(player.contract is None, f"{player.handle} is already under contract")
    _require(1 <= seasons <= contracts.youth_max_seasons, "youth contracts last 1-2 seasons")
    _require(len(team.academy) < rules.roster.academy_max, f"{team.tag}'s academy is full")
    start = competitive_season(world.season, world.week)
    age_at_start = player.age + (start - world.season)
    last_season = start + (ages.pro_min - age_at_start)
    end = start + seasons - 1
    _require(end <= last_season, "a youth contract must end by the season the player turns 18")
    window_id = _window(calendar, world, emergency=False)
    check_movement(world, player, team_id, window_id, rules)
    stipend = contracts.youth_stipend
    wage = stipend[min(age_at_start - ages.youth_min, len(stipend) - 1)]
    player.contract = Contract(ContractType.YOUTH, team_id, wage, start, end)
    team.academy.append(player.id)
    _record_move(world, player, team_id, window_id)
    return []


def promote_to_pro(
    world: WorldState, player_id: str, *, wage: int, seasons: int, rules: Rules
) -> None:
    """First pro contract for the team's own academy player (the team's priority right)."""
    player = world.players[player_id]
    contract = player.contract
    _require(
        contract is not None and contract.type is ContractType.YOUTH,
        f"{player.handle} is not an academy player",
    )
    assert contract is not None
    team = world.teams[contract.team_id]
    _require(player.age >= rules.ages.pro_min, f"pro contracts need age {rules.ages.pro_min}+")
    _require(_senior_room(team, rules), f"{team.tag} has no senior roster space")
    _require(
        rules.contracts.pro_min_seasons <= seasons <= rules.contracts.pro_max_seasons,
        "invalid contract length",
    )
    start = world.season if world.week < 44 else world.season + 1
    team.academy.remove(player.id)
    team.bench.append(player.id)
    player.contract = Contract(ContractType.PRO, team.id, wage, start, start + seasons - 1)


def transfer(
    world: WorldState,
    player_id: str,
    to_team_id: str,
    *,
    fee: int,
    wage: int,
    seasons: int,
    calendar: WindowCalendar,
    rules: Rules,
) -> list[Payment]:
    """Buy a player under contract. A fee at or above the release clause cannot be refused."""
    player, buyer = world.players[player_id], world.teams[to_team_id]
    contract = player.contract
    _require(contract is not None, f"{player.handle} is a free agent; use sign_pro")
    assert contract is not None
    _require(contract.team_id != to_team_id, "the player is already on this team")
    _require(fee >= 0, "fees cannot be negative")
    window_id = _window(calendar, world, emergency=False)
    check_movement(world, player, to_team_id, window_id, rules)
    seller = contract.team_id
    if contract.type is ContractType.YOUTH:
        _require(len(buyer.academy) < rules.roster.academy_max, f"{buyer.tag}'s academy is full")
    else:
        _require(_senior_room(buyer, rules), f"{buyer.tag} has no senior roster space")
        _require(
            rules.contracts.pro_min_seasons <= seasons <= rules.contracts.pro_max_seasons,
            "invalid contract length",
        )

    shares = solidarity_shares(player, fee, rules)
    payments = [Payment(to_team_id, seller, fee - sum(shares.values()), "transfer fee")]
    payments += [
        Payment(to_team_id, team_id, amount, "solidarity") for team_id, amount in shares.items()
    ]
    start = competitive_season(world.season, world.week)
    _detach(world, player)
    if contract.type is ContractType.YOUTH:
        player.contract = Contract(
            ContractType.YOUTH, to_team_id, contract.wage, start, contract.end_season
        )
        buyer.academy.append(player.id)
    else:
        player.contract = Contract(ContractType.PRO, to_team_id, wage, start, start + seasons - 1)
        buyer.bench.append(player.id)
    _record_move(world, player, to_team_id, window_id)
    for payment in payments:
        _pay(world, payment)
    return payments


def termination_payout(
    world: WorldState, player_id: str, *, payout_percent: int, rules: Rules
) -> int:
    """Payout owed when terminating ``player_id``'s contract at ``payout_percent``."""
    player = world.players[player_id]
    contract = player.contract
    _require(contract is not None, f"{player.handle} has no contract")
    assert contract is not None
    _require(
        payout_percent >= rules.contracts.termination_min_percent,
        f"termination pays at least {rules.contracts.termination_min_percent}% of remaining wages",
    )
    seasons_left = max(0, contract.end_season - world.season) + (1 if world.week <= 41 else 0)
    weeks_left = max(0, 41 - world.week) if seasons_left else 0
    weeks_left += max(0, seasons_left - 1) * 52
    remaining = contract.wage * weeks_left // 4
    return remaining * payout_percent // 100


def terminate(world: WorldState, player_id: str, *, payout_percent: int, rules: Rules) -> Payment:
    """Mutual termination: the team pays a share of the remaining wages."""
    player = world.players[player_id]
    contract = player.contract
    _require(contract is not None, f"{player.handle} has no contract")
    assert contract is not None
    amount = termination_payout(world, player_id, payout_percent=payout_percent, rules=rules)
    payment = Payment(contract.team_id, player.id, amount, "termination")
    _pay(world, payment)
    _detach(world, player)
    player.contract = None
    return payment


def agree_pre_contract(
    world: WorldState,
    pre_contracts: dict[str, PreContract],
    player_id: str,
    team_id: str,
    *,
    wage: int,
    seasons: int,
    rules: Rules,
) -> None:
    """A free move agreed in the final ~6 months of a contract, effective at expiry."""
    player = world.players[player_id]
    contract = player.contract
    _require(
        contract is not None and contract.type is ContractType.PRO,
        "pre-contracts are for players on pro contracts",
    )
    assert contract is not None
    _require(contract.end_season == world.season, "the contract does not expire this season")
    _require(world.week >= rules.contracts.pre_contract_week, "too early for a pre-contract")
    _require(world.week < 41, "the contract has already expired")
    _require(contract.team_id != team_id, "use a renewal for the current team")
    _require(player_id not in pre_contracts, f"{player.handle} already agreed a pre-contract")
    _require(
        rules.contracts.pro_min_seasons <= seasons <= rules.contracts.pro_max_seasons,
        "invalid contract length",
    )
    pre_contracts[player_id] = PreContract(team_id, wage, seasons)


def renew(world: WorldState, player_id: str, *, wage: int, seasons: int, rules: Rules) -> None:
    """Extend a pro contract with the current team (no move, no window needed)."""
    player = world.players[player_id]
    contract = player.contract
    _require(
        contract is not None and contract.type is ContractType.PRO,
        "only pro contracts can be renewed",
    )
    assert contract is not None
    _require(
        rules.contracts.pro_min_seasons <= seasons <= rules.contracts.pro_max_seasons,
        "invalid contract length",
    )
    contract.wage = wage
    contract.end_season = contract.end_season + seasons


def expire_contracts(
    world: WorldState,
    pre_contracts: dict[str, PreContract],
    calendar: WindowCalendar,
    rules: Rules,
) -> list[str]:
    """Week 41: contracts ending this season expire; agreed pre-contracts take effect."""
    expired: list[str] = []
    window_id = calendar.next_window_id(world.season, world.week)
    for player in world.active_players():
        contract = player.contract
        if contract is None or contract.end_season > world.season:
            continue
        expired.append(player.id)
        _detach(world, player)
        player.contract = None
        agreed = pre_contracts.pop(player.id, None)
        if agreed is not None and len(world.teams[agreed.team_id].senior) < rules.roster.senior_max:
            start = world.season + 1
            player.contract = Contract(
                ContractType.PRO, agreed.team_id, agreed.wage, start, start + agreed.seasons - 1
            )
            world.teams[agreed.team_id].bench.append(player.id)
            player.last_move_window = window_id
            player.move_seasons.append(start)
            player.history.append(Stint(start, agreed.team_id, player.age))
    return expired


def pay_wages(world: WorldState) -> None:
    """Monthly (every 4 weeks): teams pay wages and stipends."""
    for player in world.active_players():
        contract = player.contract
        if contract is not None:
            world.teams[contract.team_id].funds -= contract.wage
