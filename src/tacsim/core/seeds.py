"""Derivation of independent child seeds from the master seed.

Each subsystem gets its own RNG stream, so adding a random draw in one system never
shifts the results of another. See ``docs/formulas.md`` section 10.

Example::

    match_rng = rng_for(master_seed, "match", match_id)
    transfers_rng = rng_for(master_seed, "week", week, "transfers")
"""

from __future__ import annotations

import hashlib

from tacsim.core.rng import Rng

_MASK64 = (1 << 64) - 1


def _encode_label(label: str | int) -> bytes:
    # A type tag plus a length prefix keeps ("ab", "c") distinct from ("a", "bc")
    # and the string "1" distinct from the integer 1.
    if isinstance(label, bool):
        raise TypeError("bool is not a valid seed label")
    if isinstance(label, int):
        payload = str(label).encode("ascii")
        tag = b"i"
    else:
        payload = label.encode("utf-8")
        tag = b"s"
    return tag + len(payload).to_bytes(4, "big") + payload


def derive(master_seed: int, *labels: str | int) -> int:
    """Return a stable 64-bit child seed for ``labels`` under ``master_seed``."""
    if not 0 <= master_seed <= _MASK64:
        raise ValueError(f"master_seed must fit in 64 bits, got {master_seed}")
    hasher = hashlib.blake2b(digest_size=8, person=b"tacsim-seed-v1")
    hasher.update(master_seed.to_bytes(8, "big"))
    for label in labels:
        hasher.update(_encode_label(label))
    return int.from_bytes(hasher.digest(), "big")


def rng_for(master_seed: int, *labels: str | int) -> Rng:
    """Return a fresh :class:`Rng` seeded with ``derive(master_seed, *labels)``."""
    return Rng(derive(master_seed, *labels))
