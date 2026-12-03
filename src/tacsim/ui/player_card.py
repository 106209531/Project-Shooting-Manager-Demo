"""A player profile card (the side panel of the Squad and Transfers pages)."""

from __future__ import annotations

from rich.text import Text

from tacsim.career import manager
from tacsim.career.season import Career
from tacsim.core.ratings import format_rating
from tacsim.models.world import CORE_ATTRIBUTES, PlayerRecord
from tacsim.ui import strings

TOP_AGENTS = 4
#: Attribute colours by (scouted) value, in hundredths: like a traffic light.
BANDS = ((1500, "bold #4ade80"), (1200, "#a3e635"), (900, "#facc15"), (0, "#f87171"))


def _style(value: int) -> str:
    return next(style for floor, style in BANDS if value >= floor)


def _range(low: int, high: int) -> str:
    return format_rating(low) if low == high else f"{format_rating(low)}-{format_rating(high)}"


def player_card(career: Career, player: PlayerRecord) -> Text:
    world, content = career.world, career.content
    seen = manager.scouted(career, player)
    card = Text()
    card.append(f"{player.handle}\n", style="bold #f0c040")
    card.append(f"{player.name}\n", style="italic")
    roles = player.primary_role.value
    if player.secondary_role is not None:
        roles += f" / {player.secondary_role.value}"
    card.append(
        strings.CARD_BIO.format(
            age=player.age, nation=player.nationality, region=player.region.value, roles=roles
        )
        + "\n"
    )
    contract = player.contract
    if contract is None:
        card.append(strings.CARD_FREE + "\n")
    else:
        card.append(
            strings.CARD_CONTRACT.format(
                team=world.teams[contract.team_id].tag,
                type=contract.type.value,
                wage=contract.wage,
                end=contract.end_season,
            )
            + "\n"
        )
    if player.team_id != manager.my_team(career).id:
        known = manager.knowledge(career, player)
        card.append(
            strings.KNOWLEDGE_LINE.format(ability=known.ability, potential=known.potential) + "\n",
            style="dim",
        )
    card.append("\n" + strings.CARD_ATTRIBUTES + "\n", style="bold underline")
    for name in CORE_ATTRIBUTES:
        low, high = seen[name]
        card.append(f"  {name.replace('_', ' ').title():<16}")
        card.append(f"{_range(low, high):>12}\n", style=_style((low + high) // 2))
    for label, key in ((strings.CARD_AVERAGE, "average"), (strings.CARD_POTENTIAL, "potential")):
        low, high = seen[key]
        card.append(f"  {label:<16}", style="bold")
        card.append(f"{_range(low, high):>12}\n", style=_style((low + high) // 2))
    card.append("\n" + strings.CARD_CONDITION + "\n", style="bold underline")
    card.append(
        strings.CARD_CONDITION_LINE.format(
            form=player.form, morale=player.morale, fatigue=player.fatigue
        )
        + "\n"
    )
    card.append("\n" + strings.CARD_AGENTS + "\n", style="bold underline")
    best = sorted(player.mastery.items(), key=lambda item: (-item[1], item[0]))[:TOP_AGENTS]
    for agent_id, mastery in best:
        agent = content.agents[agent_id]
        card.append(f"  {agent.name:<12} {agent.role.value:<9}")
        card.append(f"{format_rating(mastery):>6}\n", style=_style(mastery))
    return card
