"""Deterministic random number generation.

Every random draw in game logic goes through :class:`Rng`. The algorithm (PCG32,
XSH-RR variant) is implemented here instead of using Python's ``random`` module so
that results never change between Python versions or platforms.

See ``docs/formulas.md`` section 10.
"""

from __future__ import annotations

import math
from collections.abc import MutableSequence, Sequence

_MASK64 = (1 << 64) - 1
_MASK32 = (1 << 32) - 1
_PCG_MULTIPLIER = 6364136223846793005

#: Probabilities are quantized to this many steps before comparison, so tiny
#: platform differences in ``math.exp`` cannot flip an outcome.
PROBABILITY_STEPS = 1_000_000_000


def _splitmix64(state: int) -> tuple[int, int]:
    """Return (next_state, output). Used only to expand a seed into PCG state."""
    state = (state + 0x9E3779B97F4A7C15) & _MASK64
    z = state
    z = ((z ^ (z >> 30)) * 0xBF58476D1CE4E5B9) & _MASK64
    z = ((z ^ (z >> 27)) * 0x94D049BB133111EB) & _MASK64
    return state, z ^ (z >> 31)


class Rng:
    """A seeded PCG32 generator.

    Construct it only in ``core`` (or from a seed derived by
    :func:`tacsim.core.seeds.derive`) and pass it explicitly to game logic.
    """

    __slots__ = ("_increment", "_state")

    def __init__(self, seed: int) -> None:
        if seed < 0:
            raise ValueError(f"seed must be non-negative, got {seed}")
        mix_state, initial_state = _splitmix64(seed & _MASK64)
        _, stream = _splitmix64(mix_state)
        self._increment = 1
        self._state = 0
        self._seed_pcg(initial_state, stream)

    @classmethod
    def from_pcg_seed(cls, initial_state: int, sequence: int) -> Rng:
        """Seed exactly like the reference ``pcg32_srandom(initstate, initseq)``.

        Used to check the implementation against the published PCG32 test vector.
        """
        rng = cls.__new__(cls)
        rng._seed_pcg(initial_state, sequence)
        return rng

    def _seed_pcg(self, initial_state: int, sequence: int) -> None:
        self._increment = ((sequence << 1) | 1) & _MASK64
        self._state = 0
        self.next_u32()
        self._state = (self._state + initial_state) & _MASK64
        self.next_u32()

    def next_u32(self) -> int:
        """Return a uniformly distributed integer in [0, 2**32)."""
        old = self._state
        self._state = (old * _PCG_MULTIPLIER + self._increment) & _MASK64
        xorshifted = (((old >> 18) ^ old) >> 27) & _MASK32
        rotation = old >> 59
        return ((xorshifted >> rotation) | (xorshifted << ((-rotation) & 31))) & _MASK32

    def randbelow(self, upper: int) -> int:
        """Return an unbiased integer in [0, upper) using rejection sampling."""
        if upper <= 0:
            raise ValueError(f"upper must be positive, got {upper}")
        if upper > (1 << 32):
            return self._randbelow_big(upper)
        threshold = ((1 << 32) - upper) % upper
        while True:
            value = self.next_u32()
            if value >= threshold:
                return value % upper

    def _randbelow_big(self, upper: int) -> int:
        bits = upper.bit_length()
        words = (bits + 31) // 32
        while True:
            value = 0
            for _ in range(words):
                value = (value << 32) | self.next_u32()
            value >>= words * 32 - bits
            if value < upper:
                return value

    def randint(self, low: int, high: int) -> int:
        """Return an integer in the closed range [low, high]."""
        if high < low:
            raise ValueError(f"empty range [{low}, {high}]")
        return low + self.randbelow(high - low + 1)

    def chance(self, probability: float) -> bool:
        """Return True with the given probability.

        The probability is quantized to :data:`PROBABILITY_STEPS` before the draw.
        """
        if not 0.0 <= probability <= 1.0 or math.isnan(probability):
            raise ValueError(f"probability must be within [0, 1], got {probability}")
        threshold = round(probability * PROBABILITY_STEPS)
        return self.randbelow(PROBABILITY_STEPS) < threshold

    def random(self) -> float:
        """Return a float in [0, 1) with 53 bits of precision."""
        high = self.next_u32() >> 5
        low = self.next_u32() >> 6
        return (high * 67108864 + low) / 9007199254740992

    def normal(self, mean: float, stddev: float) -> float:
        """Return a normally distributed float (Box-Muller)."""
        if stddev < 0:
            raise ValueError(f"stddev must be non-negative, got {stddev}")
        u1 = 1.0 - self.random()  # in (0, 1], avoids log(0)
        u2 = self.random()
        return mean + stddev * math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)

    def weighted_index(self, weights: Sequence[int]) -> int:
        """Pick an index with probability proportional to integer weights."""
        total = 0
        for weight in weights:
            if weight < 0:
                raise ValueError(f"weights must be non-negative, got {weight}")
            total += weight
        if total == 0:
            raise ValueError("at least one weight must be positive")
        target = self.randbelow(total)
        running = 0
        for index, weight in enumerate(weights):
            running += weight
            if target < running:
                return index
        raise AssertionError("unreachable")  # pragma: no cover

    def shuffle[T](self, items: MutableSequence[T]) -> None:
        """Shuffle in place (Fisher-Yates)."""
        for index in range(len(items) - 1, 0, -1):
            swap = self.randbelow(index + 1)
            items[index], items[swap] = items[swap], items[index]
