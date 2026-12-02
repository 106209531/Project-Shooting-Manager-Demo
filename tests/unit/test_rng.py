from __future__ import annotations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tacsim.core.rng import Rng
from tacsim.core.seeds import derive, rng_for

# Golden values pin the algorithm. If they change, every saved season changes:
# only update them on purpose and explain why in the commit message.
GOLDEN_SEED = 20261202
GOLDEN_FIRST_U32 = [2536781111, 275120727, 2877175309, 2632005740, 2120261042]
GOLDEN_DERIVE = 8006339958251131330


def test_matches_pcg32_reference_vector() -> None:
    # Published output of pcg32_srandom(42, 54) from the PCG reference implementation.
    rng = Rng.from_pcg_seed(42, 54)
    expected = [0xA15C02B7, 0x7B47F409, 0xBA1D3330, 0x83D2F293, 0xBFA4784B, 0xCBED606E]
    assert [rng.next_u32() for _ in range(6)] == expected


def test_same_seed_gives_same_sequence() -> None:
    first, second = Rng(42), Rng(42)
    assert [first.next_u32() for _ in range(1000)] == [second.next_u32() for _ in range(1000)]


def test_different_seeds_give_different_sequences() -> None:
    assert [Rng(1).next_u32() for _ in range(8)] != [Rng(2).next_u32() for _ in range(8)]


def test_golden_sequence() -> None:
    rng = Rng(GOLDEN_SEED)
    assert [rng.next_u32() for _ in range(len(GOLDEN_FIRST_U32))] == GOLDEN_FIRST_U32


def test_golden_derive() -> None:
    assert derive(GOLDEN_SEED, "match", "mt_0001") == GOLDEN_DERIVE


def test_derive_labels_are_unambiguous() -> None:
    assert derive(1, "ab", "c") != derive(1, "a", "bc")
    assert derive(1, "1") != derive(1, 1)
    assert derive(1, "match") != derive(2, "match")


def test_derive_rejects_bool_labels() -> None:
    with pytest.raises(TypeError):
        derive(1, True)


def test_streams_are_independent() -> None:
    # Drawing from one stream must not change another stream's output.
    expected = [rng_for(7, "transfers").next_u32() for _ in range(1)]
    match_rng = rng_for(7, "match", "mt_1")
    for _ in range(100):
        match_rng.next_u32()
    assert [rng_for(7, "transfers").next_u32() for _ in range(1)] == expected


def test_chance_edges() -> None:
    rng = Rng(3)
    assert not any(rng.chance(0.0) for _ in range(1000))
    assert all(rng.chance(1.0) for _ in range(1000))
    with pytest.raises(ValueError):
        rng.chance(1.5)
    with pytest.raises(ValueError):
        rng.chance(float("nan"))


def test_chance_frequency_is_close() -> None:
    rng = Rng(11)
    hits = sum(rng.chance(0.3) for _ in range(20_000))
    assert 0.28 < hits / 20_000 < 0.32


def test_weighted_index_respects_zero_weights() -> None:
    rng = Rng(5)
    picks = {rng.weighted_index([0, 3, 0, 1]) for _ in range(500)}
    assert picks == {1, 3}
    with pytest.raises(ValueError):
        rng.weighted_index([0, 0])


def test_shuffle_is_a_permutation() -> None:
    items = list(range(50))
    Rng(9).shuffle(items)
    assert sorted(items) == list(range(50))


@given(seed=st.integers(min_value=0, max_value=2**64 - 1), upper=st.integers(1, 2**40))
def test_randbelow_in_range(seed: int, upper: int) -> None:
    rng = Rng(seed)
    for _ in range(20):
        assert 0 <= rng.randbelow(upper) < upper


@given(seed=st.integers(min_value=0, max_value=2**32))
def test_random_float_in_unit_interval(seed: int) -> None:
    rng = Rng(seed)
    for _ in range(20):
        assert 0.0 <= rng.random() < 1.0
