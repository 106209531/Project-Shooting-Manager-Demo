"""Balance metrics over many simulated maps, checked against CLAUDE.md section 11."""

from __future__ import annotations

import statistics
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from tacsim.models.catalog import Side
from tacsim.models.runtime import TeamProfile
from tacsim.sim.match import MatchResult

# Targets (CLAUDE.md section 11). Pick-rate band is adjusted for a 12-agent pool:
# 5 of 12 agents per composition means an average pick rate of 41.7%.
AGENT_WIN_RATE = (0.47, 0.53)
AGENT_PICK_RATE = (0.15, 0.70)
ATTACKER_SHARE = (0.47, 0.53)
ATTACKER_BIAS_TOLERANCE = 0.02
FAVORITE_WIN_RATE = (0.60, 0.75)
MATCH_LENGTH = (20, 26)
MATCH_LENGTH_SHARE = 0.5  # "mostly": at least half of all maps
MIN_SAMPLE = 200  # agent rows with fewer non-mirror games are reported, not judged

GAP_BUCKETS = ((0, 50), (50, 100), (100, 150), (150, 10_000))


def team_strength(team: TeamProfile) -> int:
    """Average core rating of the five starters, in hundredths."""
    total = sum(sum(player.ratings.values()) for player in team.players)
    count = sum(len(player.ratings) for player in team.players)
    return total // count


@dataclass(frozen=True, slots=True)
class RoundRecord:
    attacker_is_home: bool
    attacker_won: bool
    reason: str


@dataclass(frozen=True, slots=True)
class MatchRecord:
    """A compact, picklable summary of one map for aggregation."""

    map_id: str
    home_strength: int
    away_strength: int
    home_agents: tuple[str, ...]
    away_agents: tuple[str, ...]
    home_won: bool
    total_rounds: int
    overtime: bool
    rounds: tuple[RoundRecord, ...]


def make_record(result: MatchResult, home: TeamProfile, away: TeamProfile) -> MatchRecord:
    def agents(team_id: str) -> tuple[str, ...]:
        return tuple(sorted(line.agent_id for line in result.players if line.team_id == team_id))

    return MatchRecord(
        map_id=result.map_id,
        home_strength=team_strength(home),
        away_strength=team_strength(away),
        home_agents=agents(result.home_team),
        away_agents=agents(result.away_team),
        home_won=result.winner_team == result.home_team,
        total_rounds=result.total_rounds,
        overtime=result.overtime_rounds > 0,
        rounds=tuple(
            RoundRecord(
                attacker_is_home=summary.attack_team == result.home_team,
                attacker_won=summary.winner_side is Side.ATTACK,
                reason=summary.reason.value,
            )
            for summary in result.rounds
        ),
    )


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    value: str
    target: str
    ok: bool | None  # None: not judged (sample too small)


@dataclass(frozen=True, slots=True)
class AgentRow:
    agent_id: str
    pick_rate: float
    non_mirror_games: int
    win_rate: float


@dataclass(frozen=True, slots=True)
class MapRow:
    map_id: str
    rounds: int
    attacker_share: float
    attacker_bias: float


@dataclass(frozen=True, slots=True)
class GapRow:
    label: str
    matches: int
    favorite_win_rate: float
    average_rounds: float


@dataclass(frozen=True, slots=True)
class BalanceReport:
    matches: int
    agents: tuple[AgentRow, ...]
    maps: tuple[MapRow, ...]
    gaps: tuple[GapRow, ...]
    favorite_win_rate: float
    attacker_share: float
    mean_rounds: float
    median_rounds: float
    length_share: float
    overtime_share: float
    pistol_conversion: float
    end_reasons: Mapping[str, float]
    checks: tuple[Check, ...]

    @property
    def passed(self) -> bool:
        return all(check.ok is not False for check in self.checks)


def _within(value: float, band: tuple[float, float]) -> bool:
    return band[0] <= value <= band[1]


def _band(band: tuple[float, float]) -> str:
    return f"{band[0]:.0%} to {band[1]:.0%}"


def agent_win_rates(
    records: Sequence[MatchRecord], agent_ids: Sequence[str]
) -> dict[str, tuple[int, float]]:
    """(non-mirror games, win rate) per agent."""
    games: Counter[str] = Counter()
    wins: Counter[str] = Counter()
    for record in records:
        home, away = set(record.home_agents), set(record.away_agents)
        for agent in sorted(home - away):
            games[agent] += 1
            wins[agent] += record.home_won
        for agent in sorted(away - home):
            games[agent] += 1
            wins[agent] += not record.home_won
    return {
        agent: (games[agent], wins[agent] / games[agent] if games[agent] else 0.0)
        for agent in agent_ids
    }


def summarize(
    records: Sequence[MatchRecord],
    agent_ids: Sequence[str],
    attacker_bias: Mapping[str, float],
    controlled: Sequence[MatchRecord] | None = None,
) -> BalanceReport:
    """``controlled`` (random-agent maps) is used for agent win rates when given."""
    if not records:
        raise ValueError("no matches to summarize")
    matches = len(records)

    # Agents: pick rate over all compositions, win rate only when one side has the agent.
    # Win rates come from the controlled random-agent maps when available, so team
    # strength does not leak into agent strength.
    picks: Counter[str] = Counter()
    for record in records:
        picks.update(record.home_agents)
        picks.update(record.away_agents)
    rates = agent_win_rates(controlled if controlled else records, agent_ids)
    agent_rows = tuple(
        AgentRow(
            agent_id=agent,
            pick_rate=picks[agent] / (2 * matches),
            non_mirror_games=rates[agent][0],
            win_rate=rates[agent][1],
        )
        for agent in sorted(agent_ids)
    )

    # Maps: attacker round share.
    map_rounds: Counter[str] = Counter()
    map_attack_wins: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    total_rounds = 0
    attack_wins = 0
    pistol_pairs = 0
    pistol_conversions = 0
    for record in records:
        for round_record in record.rounds:
            map_rounds[record.map_id] += 1
            map_attack_wins[record.map_id] += round_record.attacker_won
            reasons[round_record.reason] += 1
            total_rounds += 1
            attack_wins += round_record.attacker_won
        for pistol in (0, 12):
            if len(record.rounds) > pistol + 1:
                first, second = record.rounds[pistol], record.rounds[pistol + 1]
                first_home = first.attacker_is_home == first.attacker_won
                second_home = second.attacker_is_home == second.attacker_won
                pistol_pairs += 1
                pistol_conversions += first_home == second_home
    map_rows = tuple(
        MapRow(
            map_id=map_id,
            rounds=map_rounds[map_id],
            attacker_share=map_attack_wins[map_id] / map_rounds[map_id],
            attacker_bias=attacker_bias[map_id],
        )
        for map_id in sorted(map_rounds)
    )

    # Favorites and match length.
    gap_rows: list[GapRow] = []
    favorite_games = favorite_wins = 0
    for low, high in GAP_BUCKETS:
        bucket = [
            record
            for record in records
            if low <= abs(record.home_strength - record.away_strength) < high
            and record.home_strength != record.away_strength
        ]
        bucket_wins = sum(
            (record.home_strength > record.away_strength) == record.home_won for record in bucket
        )
        favorite_games += len(bucket)
        favorite_wins += bucket_wins
        label = f"{low / 100:.1f}-{high / 100:.1f}" if high < 10_000 else f"{low / 100:.1f}+"
        gap_rows.append(
            GapRow(
                label=label,
                matches=len(bucket),
                favorite_win_rate=bucket_wins / len(bucket) if bucket else 0.0,
                average_rounds=statistics.fmean(r.total_rounds for r in bucket) if bucket else 0.0,
            )
        )
    favorite_rate = favorite_wins / favorite_games if favorite_games else 0.0
    lengths = [record.total_rounds for record in records]
    length_share = sum(MATCH_LENGTH[0] <= value <= MATCH_LENGTH[1] for value in lengths) / matches

    checks: list[Check] = []
    for row in agent_rows:
        judged = row.non_mirror_games >= MIN_SAMPLE
        checks.append(
            Check(
                f"win rate {row.agent_id}",
                f"{row.win_rate:.1%} (n={row.non_mirror_games})",
                _band(AGENT_WIN_RATE),
                _within(row.win_rate, AGENT_WIN_RATE) if judged else None,
            )
        )
        checks.append(
            Check(
                f"pick rate {row.agent_id}",
                f"{row.pick_rate:.1%}",
                _band(AGENT_PICK_RATE),
                _within(row.pick_rate, AGENT_PICK_RATE),
            )
        )
    for row in map_rows:
        near_bias = abs(row.attacker_share - row.attacker_bias) <= ATTACKER_BIAS_TOLERANCE
        checks.append(
            Check(
                f"attacker share {row.map_id}",
                f"{row.attacker_share:.1%} (bias {row.attacker_bias:.0%})",
                f"{_band(ATTACKER_SHARE)}, within 2 pts of bias",
                _within(row.attacker_share, ATTACKER_SHARE) and near_bias,
            )
        )
    checks.append(
        Check(
            "higher-rated team wins",
            f"{favorite_rate:.1%}",
            _band(FAVORITE_WIN_RATE),
            _within(favorite_rate, FAVORITE_WIN_RATE),
        )
    )
    checks.append(
        Check(
            "maps with 20-26 rounds",
            f"{length_share:.1%} (median {statistics.median(lengths)})",
            f"at least {MATCH_LENGTH_SHARE:.0%}",
            length_share >= MATCH_LENGTH_SHARE,
        )
    )

    return BalanceReport(
        matches=matches,
        agents=agent_rows,
        maps=map_rows,
        gaps=tuple(gap_rows),
        favorite_win_rate=favorite_rate,
        attacker_share=attack_wins / total_rounds,
        mean_rounds=statistics.fmean(lengths),
        median_rounds=float(statistics.median(lengths)),
        length_share=length_share,
        overtime_share=sum(record.overtime for record in records) / matches,
        pistol_conversion=pistol_conversions / pistol_pairs if pistol_pairs else 0.0,
        end_reasons={reason: count / total_rounds for reason, count in sorted(reasons.items())},
        checks=tuple(checks),
    )


def render_markdown(report: BalanceReport, *, title: str = "Balance report") -> str:
    def mark(ok: bool | None) -> str:
        return "n/a" if ok is None else ("PASS" if ok else "FAIL")

    lines = [f"# {title}", "", f"Matches: {report.matches}", ""]
    failed = sum(check.ok is False for check in report.checks)
    lines += [f"**Result: {'PASS' if report.passed else f'FAIL ({failed} checks)'}**", ""]
    lines += ["## Overview", "", "| Metric | Value |", "|---|---|"]
    lines += [
        f"| Attacker round share | {report.attacker_share:.1%} |",
        f"| Higher-rated team wins | {report.favorite_win_rate:.1%} |",
        f"| Rounds per map (mean / median) | {report.mean_rounds:.2f} / {report.median_rounds:g} |",
        f"| Maps with 20-26 rounds | {report.length_share:.1%} |",
        f"| Maps reaching overtime | {report.overtime_share:.1%} |",
        f"| Pistol-round conversion (round 2) | {report.pistol_conversion:.1%} |",
    ]
    for reason, share in report.end_reasons.items():
        lines.append(f"| Round ends: {reason} | {share:.1%} |")
    lines += ["", "## Agents", "", "Win rates come from the controlled maps (random agents)."]
    lines += ["", "| Agent | Pick rate | Non-mirror games | Win rate |"]
    lines.append("|---|---|---|---|")
    for row in report.agents:
        lines.append(
            f"| {row.agent_id} | {row.pick_rate:.1%} | {row.non_mirror_games} "
            f"| {row.win_rate:.1%} |"
        )
    lines += ["", "## Maps", "", "| Map | Rounds | Attacker share | Bias |", "|---|---|---|---|"]
    for row in report.maps:
        lines.append(
            f"| {row.map_id} | {row.rounds} | {row.attacker_share:.1%} | {row.attacker_bias:.0%} |"
        )
    lines += ["", "## Strength gap (average rating points)", ""]
    lines += ["| Gap | Matches | Higher-rated wins | Avg rounds |", "|---|---|---|---|"]
    for row in report.gaps:
        lines.append(
            f"| {row.label} | {row.matches} | {row.favorite_win_rate:.1%} | "
            f"{row.average_rounds:.2f} |"
        )
    lines += ["", "## Checks", "", "| Check | Value | Target | Result |", "|---|---|---|---|"]
    for check in report.checks:
        lines.append(f"| {check.name} | {check.value} | {check.target} | {mark(check.ok)} |")
    return "\n".join(lines) + "\n"
