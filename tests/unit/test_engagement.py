from __future__ import annotations

import math

import pytest

from tacsim.models.catalog import Side, Stat
from tacsim.sim.engagement import EngagementKind, Fighter, breakdown
from tacsim.sim.modifiers import ModifierBook, Window
from tests.conftest import World
from tests.sim_helpers import player_state


def duel(world: World, rating_a: int, rating_b: int, book: ModifierBook | None = None):
    content = world.content
    a = player_state(content, player_id="p_a", rating=rating_a)
    b = player_state(content, player_id="p_b", rating=rating_b)
    return breakdown(
        Fighter(a, Side.ATTACK, last_alive=False),
        Fighter(b, Side.DEFENSE, last_alive=False),
        EngagementKind.MID,
        book=book or ModifierBook(content.config),
        game_map=content.maps["m_glassmere"],
        matchups=content.matchups,
        config=content.config,
        activated=False,
    )


def test_mirror_duel_is_even(world: World) -> None:
    terms = duel(world, 1200, 1200)
    assert terms.total == 0.0
    assert terms.probability == 0.5


def test_terms_add_up_to_total(world: World) -> None:
    terms = duel(world, 1500, 900)
    parts = (
        terms.skill + terms.agent_effects + terms.loadout + terms.map + terms.matchup
    ) + terms.condition
    assert math.isclose(parts, terms.total)
    assert terms.skill > 0


def test_probability_is_clamped(world: World) -> None:
    config = world.content.config
    assert duel(world, 2000, 0).probability <= config.clamp_max
    assert duel(world, 0, 2000).probability >= config.clamp_min


def test_better_player_is_favored(world: World) -> None:
    assert duel(world, 1300, 1000).probability > 0.5


def test_logit_stats_are_capped_per_side(world: World) -> None:
    config = world.content.config
    book = ModifierBook(config)
    book.add_team(Side.ATTACK, Window.ALWAYS, Stat.INFO, 5.0)
    assert book.team(Side.ATTACK, Stat.INFO, activated=False) == pytest.approx(
        config.max_stat_total
    )
    # Seconds are not logit stats and are not capped.
    book.add_team(Side.ATTACK, Window.ALWAYS, Stat.TIME_DELAY, 30.0)
    assert book.team(Side.ATTACK, Stat.TIME_DELAY, activated=False) == 30.0


def test_windows_follow_activation(world: World) -> None:
    book = ModifierBook(world.content.config)
    book.add_team(Side.DEFENSE, Window.PRE, Stat.DUEL_EDGE, 0.2)
    book.add_team(Side.DEFENSE, Window.POST, Stat.DUEL_EDGE, 0.1)
    assert book.team(Side.DEFENSE, Stat.DUEL_EDGE, activated=False) == pytest.approx(0.2)
    assert book.team(Side.DEFENSE, Stat.DUEL_EDGE, activated=True) == pytest.approx(0.1)
