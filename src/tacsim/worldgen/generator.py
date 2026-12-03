"""Generate the 48 tier-1 teams, their players, and a pool of free agents.

Every number is drawn in integer hundredths through :class:`tacsim.core.rng.Rng`, so
generation never depends on platform floating-point behavior.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from tacsim.core.ratings import RATING_MAX, RATING_MIN, to_float
from tacsim.core.rng import Rng
from tacsim.core.seeds import rng_for
from tacsim.models.catalog import Region, Role, Trait
from tacsim.schema.content import AgentSchema
from tacsim.schema.rules import RulesSchema
from tacsim.schema.world import NamePoolsSchema, SyllablePoolSchema

DEFAULT_SEED = 20270101

ROSTER_SIZE = 5
BENCH_SIZE = 1
FREE_AGENTS_PER_REGION = 12

CORE_ATTRIBUTES = (
    "aim",
    "reflexes",
    "game_sense",
    "positioning",
    "utility",
    "clutch",
    "communication",
    "mentality",
    "consistency",
)

#: Starting reputations for the 12 teams of a region, before jitter.
REPUTATION_LADDER = (85, 80, 76, 72, 68, 64, 60, 56, 52, 48, 44, 40)

#: Role tendencies in rating hundredths (+0.60 aim for a vanguard, and so on).
ROLE_BONUS: dict[Role, dict[str, int]] = {
    Role.VANGUARD: {"aim": 60, "reflexes": 60, "utility": -40},
    Role.WARDEN: {"utility": 70, "game_sense": 30, "aim": -30},
    Role.SEEKER: {"game_sense": 60, "utility": 40, "communication": 30, "reflexes": -30},
    Role.ANCHOR: {"positioning": 70, "clutch": 40, "reflexes": -20},
}

CONTRACT_START = "2026-11-15"
FIRST_CONTRACT_END_YEAR = 2027
FREE_AGENT_MEAN = 950
ATTRIBUTE_FLOOR = 300
ATTRIBUTE_CEILING = 1950


MIN_PRO_AGE = 18
#: Rating points (hundredths) of room to grow per year below age 24 in the initial world.
INITIAL_HEADROOM_PER_YEAR = 20


@dataclass(frozen=True, slots=True)
class ProspectProfile:
    """How unsigned 16-17 year-old prospects are generated (rules.json youth_intake)."""

    count: int = 0
    youth_min_age: int = 16
    youth_max_age: int = 17
    rating_mean: int = 800
    rating_spread: int = 120
    potential_mean: int = 1350
    potential_spread: int = 150
    wonderkid_percent: int = 5
    wonderkid_min_potential: int = 1700


@dataclass(slots=True)
class GeneratedWorld:
    teams: list[dict[str, Any]]
    players: list[dict[str, Any]]


def int_normal(rng: Rng, mean: int, stddev: int) -> int:
    """Approximately normal integer (Irwin-Hall with 12 uniforms), no floats involved."""
    total = sum(rng.randbelow(1001) for _ in range(12)) - 6000
    return mean + (total * stddev) // 1000


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, value))


def _word(rng: Rng, pool: SyllablePoolSchema, middle_chance: float) -> str:
    middle = pool.middles[rng.randbelow(len(pool.middles))] if rng.chance(middle_chance) else ""
    start = pool.starts[rng.randbelow(len(pool.starts))]
    end = pool.ends[rng.randbelow(len(pool.ends))]
    return (start + middle + end).capitalize()


def syllable_word(rng: Rng, pool: SyllablePoolSchema, middle_chance: float) -> str:
    """A generated name part (public for staff generation)."""
    return _word(rng, pool, middle_chance)


def _weighted_key(rng: Rng, weights: dict[str, int]) -> str:
    keys = list(weights)
    return keys[rng.weighted_index([weights[key] for key in keys])]


class PlayerFactory:
    """Creates teams, players, and prospects with unique IDs, handles, and team names.

    Used for the initial world and, with ``used_handles``/``next_player``, for yearly
    youth intake in a running career.
    """

    def __init__(
        self,
        seed: int,
        pools: NamePoolsSchema,
        agents: Sequence[AgentSchema],
        *,
        used_handles: Sequence[str] = (),
        next_player: int = 1,
    ) -> None:
        self.seed = seed
        self.pools = pools
        self.agents_by_role: dict[Role, list[str]] = {
            role: sorted(agent.id for agent in agents if agent.role is role) for role in Role
        }
        missing = [role.value for role, ids in self.agents_by_role.items() if not ids]
        if missing:
            raise ValueError(f"no agents for roles: {missing}")
        self.used_handles: set[str] = set(pools.blocked_handles)
        self.used_handles.update(handle.lower() for handle in used_handles)
        self.used_team_names: set[str] = set()
        self.used_tags: set[str] = set()
        self.next_player = next_player
        self.next_team = 1

    # ----------------------------------------------------------------- teams

    def team_identity(self, rng: Rng) -> tuple[str, str]:
        parts = self.pools.team_names
        for _ in range(1000):
            prefix = parts.prefixes[rng.randbelow(len(parts.prefixes))]
            suffix = parts.suffixes[rng.randbelow(len(parts.suffixes))]
            name = f"{prefix} {suffix}"
            if name in self.used_team_names:
                continue
            for tag in (
                (prefix[0] + suffix[0] + prefix[1]).upper(),
                (prefix[:2] + suffix[0]).upper(),
                (prefix[0] + suffix[:2]).upper(),
                prefix[:3].upper(),
            ):
                if tag not in self.used_tags:
                    self.used_team_names.add(name)
                    self.used_tags.add(tag)
                    return name, tag
        raise RuntimeError("ran out of unique team names")

    def make_team(self, rng: Rng, region: Region, reputation: int) -> dict[str, Any]:
        team_id = f"t_{self.next_team:04d}"
        self.next_team += 1
        name, tag = self.team_identity(rng)
        return {
            "id": team_id,
            "name": name,
            "tag": tag,
            "region": region.value,
            "reputation": reputation,
            "budget": 300_000 + reputation * 12_000,
            "roster": [],
            "bench": [],
            "playstyle": {
                "aggression": (20 + rng.randbelow(61)) / 100,
                "tempo": (20 + rng.randbelow(61)) / 100,
                "utility_reliance": (20 + rng.randbelow(61)) / 100,
            },
        }

    # --------------------------------------------------------------- players

    def handle(self, rng: Rng) -> str:
        for _ in range(10_000):
            candidate = _word(rng, self.pools.handles, 0.35)
            key = candidate.lower()
            readable = any(vowel in key for vowel in "aeiouy") and key[:2] != key[-2:]
            if 3 <= len(candidate) <= 12 and readable and key not in self.used_handles:
                self.used_handles.add(key)
                return candidate
        raise RuntimeError("ran out of unique handles")

    def attributes(self, rng: Rng, mean: int, role: Role) -> dict[str, int]:
        bonus = ROLE_BONUS[role]
        return {
            name: clamp(
                mean + bonus.get(name, 0) + int_normal(rng, 0, 110),
                ATTRIBUTE_FLOOR,
                ATTRIBUTE_CEILING,
            )
            for name in CORE_ATTRIBUTES
        }

    def agent_pool(
        self, rng: Rng, primary: Role, secondary: Role | None, average: int
    ) -> list[dict[str, Any]]:
        own = list(self.agents_by_role[primary])
        rng.shuffle(own)
        chosen = own[: 2 + rng.randbelow(2)]
        if secondary is not None and rng.chance(0.6):
            options = self.agents_by_role[secondary]
            chosen.append(options[rng.randbelow(len(options))])
        pool: list[dict[str, Any]] = []
        for index, agent_id in enumerate(chosen):
            mastery = clamp(average + 100 - index * 80 + int_normal(rng, 0, 120), 300, RATING_MAX)
            pool.append({"agent_id": agent_id, "mastery": to_float(mastery)})
        return pool

    def traits(self, rng: Rng, role: Role, age: int, attrs: dict[str, int]) -> list[str]:
        candidates: list[tuple[Trait, float]] = []
        role_trait = {
            Role.VANGUARD: (Trait.ENTRY_FRAGGER, 0.4),
            Role.ANCHOR: (Trait.LURKER, 0.25),
            Role.SEEKER: (Trait.SUPPORT_PLAYER, 0.3),
            Role.WARDEN: (Trait.SUPPORT_PLAYER, 0.25),
        }[role]
        candidates.append(role_trait)
        if attrs["clutch"] >= 1400:
            candidates.append((Trait.CLUTCH_MASTER, 0.5))
        if attrs["mentality"] < 900:
            candidates.append((Trait.TILT_PRONE, 0.4))
        if attrs["communication"] >= 1300 and age >= 23:
            candidates.append((Trait.LEADER, 0.4))
        if attrs["consistency"] < 900:
            candidates.append((Trait.STREAKY, 0.35))
        if age >= 28:
            candidates.append((Trait.MENTOR, 0.3))
        candidates.append((Trait.BIG_GAME, 0.08))
        traits = [trait.value for trait, chance in candidates if rng.chance(chance)]
        return traits[:2]

    def make_player(
        self,
        rng: Rng,
        region: Region,
        mean: int,
        primary: Role,
        *,
        flex: bool = False,
        team_id: str | None = None,
        age: int | None = None,
        potential: int | None = None,
    ) -> dict[str, Any]:
        names = self.pools.regions[region]
        player_id = f"p_{self.next_player:04d}"
        self.next_player += 1

        drawn_age = clamp(int_normal(rng, 2350, 380) // 100, MIN_PRO_AGE, 32)
        age = drawn_age if age is None else age
        others = [role for role in Role if role is not primary]
        secondary: Role | None = others[rng.randbelow(len(others))]
        if not flex and rng.chance(0.2):
            secondary = None

        attrs = self.attributes(rng, mean + int_normal(rng, 0, 100), primary)
        average = sum(attrs.values()) // len(attrs)
        headroom = max(0, 24 - age) * INITIAL_HEADROOM_PER_YEAR + int_normal(rng, 0, 60)
        if potential is None:
            potential = average + max(0, headroom)
        hidden = {
            "potential": clamp(potential, average, RATING_MAX),
            "injury_proneness": 200 + rng.randbelow(1201),
            "professionalism": clamp(int_normal(rng, 1200, 250), RATING_MIN, RATING_MAX),
            "ambition": clamp(int_normal(rng, 1200, 300), RATING_MIN, RATING_MAX),
            "loyalty": clamp(int_normal(rng, 1000, 300), RATING_MIN, RATING_MAX),
        }
        traits = self.traits(rng, primary, age, attrs)
        if flex:
            traits = [Trait.FLEX.value, *traits[:1]]

        given = _word(rng, names.given, 0.4)
        family = _word(rng, names.family, 0.3)
        player: dict[str, Any] = {
            "id": player_id,
            "handle": self.handle(rng),
            "name": f"{given} {family}",
            "age": age,
            "nationality": _weighted_key(rng, names.nationalities),
            "region": region.value,
            "primary_role": primary.value,
            "secondary_role": secondary.value if secondary else None,
            "attributes": {name: to_float(value) for name, value in attrs.items()},
            "hidden": {name: to_float(value) for name, value in hidden.items()},
            "agent_pool": self.agent_pool(rng, primary, secondary, average),
            "traits": traits,
            "contract": None,
        }
        if team_id is not None:
            wage = max(1500, (average - 600) * 6) // 50 * 50
            player["contract"] = {
                "team_id": team_id,
                "wage": wage,
                "start": CONTRACT_START,
                "end": f"{FIRST_CONTRACT_END_YEAR + rng.randbelow(3)}-11-01",
                "release_clause": wage * 30,
            }
        return player

    def make_prospect(self, rng: Rng, region: Region, profile: ProspectProfile) -> dict[str, Any]:
        """A 16-17 year-old without a contract (docs/management.md section 4.2)."""
        role = list(Role)[rng.randbelow(len(Role))]
        age = profile.youth_min_age + rng.randbelow(
            profile.youth_max_age - profile.youth_min_age + 1
        )
        if rng.randbelow(100) < profile.wonderkid_percent:
            potential = profile.wonderkid_min_potential + rng.randbelow(
                RATING_MAX - profile.wonderkid_min_potential + 1
            )
        else:
            potential = int_normal(rng, profile.potential_mean, profile.potential_spread)
        return self.make_player(
            rng,
            region,
            profile.rating_mean + int_normal(rng, 0, profile.rating_spread),
            role,
            age=age,
            potential=clamp(potential, RATING_MIN, RATING_MAX),
        )

    # ----------------------------------------------------------------- world

    def region(
        self, region: Region, teams_per_region: int, prospects: ProspectProfile
    ) -> GeneratedWorld:
        rng = rng_for(self.seed, "worldgen", region.value)
        reputations = [
            clamp(base + rng.randint(-3, 3), 0, 100)
            for base in REPUTATION_LADDER[:teams_per_region]
        ]
        teams: list[dict[str, Any]] = []
        players: list[dict[str, Any]] = []
        for reputation in reputations:
            team = self.make_team(rng, region, reputation)
            team_mean = 1150 + (reputation - 60) * 6
            roles = [Role.VANGUARD, Role.WARDEN, Role.SEEKER, Role.ANCHOR]
            flex_role = list(Role)[rng.randbelow(len(Role))]
            for slot in range(ROSTER_SIZE + BENCH_SIZE):
                if slot < len(roles):
                    role, flex = roles[slot], False
                elif slot == len(roles):
                    role, flex = flex_role, True
                else:
                    role, flex = list(Role)[rng.randbelow(len(Role))], False
                mean = team_mean if slot < ROSTER_SIZE else team_mean - 80
                player = self.make_player(rng, region, mean, role, flex=flex, team_id=team["id"])
                players.append(player)
                (team["roster"] if slot < ROSTER_SIZE else team["bench"]).append(player["id"])
            teams.append(team)
        for _ in range(FREE_AGENTS_PER_REGION):
            role = list(Role)[rng.randbelow(len(Role))]
            players.append(self.make_player(rng, region, FREE_AGENT_MEAN, role))
        for _ in range(prospects.count):
            players.append(self.make_prospect(rng, region, prospects))
        return GeneratedWorld(teams=teams, players=players)


def generate_world(
    pools: NamePoolsSchema,
    agents: Sequence[AgentSchema],
    *,
    seed: int = DEFAULT_SEED,
    teams_per_region: int = 12,
    prospects: ProspectProfile | None = None,
) -> GeneratedWorld:
    """Return every tier-1 team and player for a new save, fully determined by ``seed``."""
    if teams_per_region > len(REPUTATION_LADDER):
        raise ValueError(f"at most {len(REPUTATION_LADDER)} teams per region are supported")
    generator = PlayerFactory(seed, pools, agents)
    profile = prospects or ProspectProfile()
    world = GeneratedWorld(teams=[], players=[])
    for region in Region:
        part = generator.region(region, teams_per_region, profile)
        world.teams.extend(part.teams)
        world.players.extend(part.players)
    return world


def prospect_profile(rules: RulesSchema) -> ProspectProfile:
    """Prospect settings for the initial world, from rules.json."""
    intake = rules.youth_intake
    return ProspectProfile(
        count=intake.initial_prospects_per_region,
        youth_min_age=rules.ages.youth_min,
        youth_max_age=rules.ages.youth_max,
        rating_mean=intake.rating_mean,
        rating_spread=intake.rating_spread,
        potential_mean=intake.potential_mean,
        potential_spread=intake.potential_spread,
        wonderkid_percent=intake.wonderkid_percent,
        wonderkid_min_potential=intake.wonderkid_min_potential,
    )
