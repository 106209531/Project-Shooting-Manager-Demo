"""Collect stat modifiers for one round (abilities, tactics, synergies).

Phases map to time windows (formulas.md section 6):
``pre_round`` and ``engagement`` last the whole round, ``execute`` lasts until the
Beacon is activated, and ``post_plant``/``retake`` apply after activation.
"""

from __future__ import annotations

from collections import defaultdict
from enum import Enum

from tacsim.models.catalog import STAT_UNITS, Op, Phase, Side, Stat, StatUnit, Target
from tacsim.models.runtime import Ability, SimConfig
from tacsim.sim.state import PlayerState


class Window(Enum):
    ALWAYS = "always"
    PRE = "pre_activation"
    POST = "post_activation"


PHASE_WINDOW: dict[Phase, Window] = {
    Phase.PRE_ROUND: Window.ALWAYS,
    Phase.ENGAGEMENT: Window.ALWAYS,
    Phase.EXECUTE: Window.PRE,
    Phase.POST_PLANT: Window.POST,
    Phase.RETAKE: Window.POST,
}

type _Bucket = defaultdict[tuple[Window, Stat], float]


def _bucket() -> _Bucket:
    return defaultdict(float)


def effect_scale(player: PlayerState, config: SimConfig) -> float:
    """mastery_factor * utility_factor (formulas.md section 6)."""
    mastery = config.mastery_base + config.mastery_span * (player.mastery / 2000)
    utility = config.utility_base + config.utility_span * (player.rating("utility") / 2000)
    return mastery * utility


class ModifierBook:
    def __init__(self, config: SimConfig) -> None:
        self._config = config
        self._team: dict[Side, _Bucket] = {Side.ATTACK: _bucket(), Side.DEFENSE: _bucket()}
        self._self: dict[str, _Bucket] = {}
        self._base: dict[Side, _Bucket] = {Side.ATTACK: _bucket(), Side.DEFENSE: _bucket()}

    def add_base(self, side: Side, window: Window, stat: Stat, value: float) -> None:
        """Fixed round modifiers (side and map edges). Not subject to the stacking cap."""
        self._base[side][(window, stat)] += value

    def add_team(self, side: Side, window: Window, stat: Stat, value: float) -> None:
        self._team[side][(window, stat)] += value

    def add_ability(self, user: PlayerState, side: Side, ability: Ability) -> None:
        """Apply one use of ``ability`` by ``user`` playing on ``side``."""
        scale = effect_scale(user, self._config)
        window = PHASE_WINDOW[ability.phase]
        for effect in ability.effects:
            # Multiplier stats (ability_cost, ult_gain) act outside the round; no
            # shipped agent uses them yet, so they are ignored here on purpose.
            if effect.op is not Op.ADD:
                continue
            value = effect.value * scale
            if ability.target is Target.SELF:
                bucket = self._self.setdefault(user.id, _bucket())
                bucket[(window, effect.stat)] += value
            elif ability.target is Target.TEAM:
                self._team[side][(window, effect.stat)] += value
            else:
                self._team[side.other][(window, effect.stat)] += value

    def _sum(self, bucket: _Bucket | None, stat: Stat, activated: bool) -> float:
        if bucket is None:
            return 0.0
        phase_window = Window.POST if activated else Window.PRE
        return bucket.get((Window.ALWAYS, stat), 0.0) + bucket.get((phase_window, stat), 0.0)

    def _cap(self, stat: Stat, value: float) -> float:
        if STAT_UNITS[stat] is not StatUnit.LOGIT:
            return value
        limit = self._config.max_stat_total
        return max(-limit, min(limit, value))

    def team(self, side: Side, stat: Stat, *, activated: bool) -> float:
        capped = self._cap(stat, self._sum(self._team[side], stat, activated))
        return capped + self._sum(self._base[side], stat, activated)

    def player(self, player: PlayerState, side: Side, stat: Stat, *, activated: bool) -> float:
        """Team plus personal modifiers for ``player``, capped together."""
        total = self._sum(self._team[side], stat, activated)
        total += self._sum(self._self.get(player.id), stat, activated)
        return self._cap(stat, total) + self._sum(self._base[side], stat, activated)
