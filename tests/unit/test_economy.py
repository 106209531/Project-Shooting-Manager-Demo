from __future__ import annotations

from tacsim.models.catalog import BuyStrategy, WeaponClass
from tacsim.sim.economy import add_scrip, buy, loss_bonus
from tests.conftest import World
from tests.sim_helpers import player_state


def test_loss_bonus_follows_ruleset(world: World) -> None:
    config = world.content.config
    assert [loss_bonus(streak, config) for streak in range(5)] == [1900, 2400, 2900, 2900, 2900]


def test_scrip_is_capped_and_never_negative(world: World) -> None:
    config = world.content.config
    player = player_state(world.content, scrip=8800)
    add_scrip(player, 3000, config)
    assert player.scrip == 9000
    add_scrip(player, -20000, config)
    assert player.scrip == 0


def test_full_buy_gets_rifle_and_heavy_shield(world: World) -> None:
    content = world.content
    player = player_state(content, scrip=3900)
    purchase = buy(player, BuyStrategy.FULL, content.armory, content.config)
    assert player.weapon.weapon_class is WeaponClass.RIFLE
    assert player.weapon.price == 2900
    assert player.shield.id == "sh_heavy"
    assert purchase.spent == 3900
    assert player.scrip == 0


def test_pistol_round_stays_within_800(world: World) -> None:
    content = world.content
    player = player_state(content, scrip=800)
    purchase = buy(player, BuyStrategy.PISTOL, content.armory, content.config)
    assert player.weapon.weapon_class is WeaponClass.SIDEARM
    assert player.shield.id == "sh_light"
    assert purchase.spent <= 800
    assert player.scrip >= 0


def test_eco_only_buys_skills(world: World) -> None:
    content = world.content
    player = player_state(content, scrip=1500)
    buy(player, BuyStrategy.ECO, content.armory, content.config)
    assert player.weapon.default
    assert player.shield.cost == 0
    assert player.scrip >= 1500 - content.config.eco_budget
    assert player.basic_charges == 2  # Ember's basic: 200 each, budget 400


def test_only_the_designated_sniper_buys_a_sniper(world: World) -> None:
    content = world.content
    sniper = player_state(content, scrip=9000, sniper=True)
    rifler = player_state(content, scrip=9000)
    buy(sniper, BuyStrategy.FULL, content.armory, content.config)
    buy(rifler, BuyStrategy.FULL, content.armory, content.config)
    assert sniper.weapon.weapon_class is WeaponClass.SNIPER
    assert rifler.weapon.weapon_class is WeaponClass.RIFLE


def test_kept_weapon_is_not_bought_again(world: World) -> None:
    content = world.content
    player = player_state(content, scrip=3900)
    buy(player, BuyStrategy.FULL, content.armory, content.config)
    player.scrip = 1000
    player.shield = content.armory.no_shield
    purchase = buy(player, BuyStrategy.FULL, content.armory, content.config)
    assert player.weapon.price == 2900
    assert purchase.spent == 1000  # only the shield
