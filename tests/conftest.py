from __future__ import annotations

import os

from hypothesis import settings

# CI runs with derandomize=True so property tests never flake between runs.
settings.register_profile("ci", derandomize=True, max_examples=200, deadline=None)
settings.register_profile("dev", max_examples=100, deadline=None)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "dev"))
