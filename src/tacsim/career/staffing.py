"""Staff inside the career: what a head coach brings to a series, and the analyst's view
of the opponent (docs/management.md section 8)."""

from __future__ import annotations

from collections.abc import Mapping

from tacsim.ai.head_coach import CoachSetup
from tacsim.ai.match_ai import attack_plan_weights, defense_setup_weights
from tacsim.core.rng import Rng
from tacsim.core.seeds import rng_for
from tacsim.models.catalog import AttackPlan, DefenseSetup
from tacsim.models.rules import StaffRules
from tacsim.models.runtime import TeamProfile
from tacsim.models.staff import StaffState


def noisy_weights[T](weights: Mapping[T, int], noise_percent: int, rng: Rng) -> dict[T, int]:
    """Each weight off by up to ±``noise_percent`` (what a weak analyst reports)."""
    if noise_percent <= 0:
        return dict(weights)
    return {
        key: max(1, value * (100 + rng.randbelow(2 * noise_percent + 1) - noise_percent) // 100)
        for key, value in weights.items()
    }


def analyst_noise(power: int, at_zero: int) -> int:
    return at_zero * (100 - power) // 100


def coach_setup(
    staff: StaffState,
    team_id: str,
    opponent: TeamProfile,
    rules: StaffRules,
    *,
    seed: int,
    labels: tuple[str | int, ...],
) -> CoachSetup:
    """The team's head coach for one series, briefed by its analyst (if any).

    A team without a head coach gets a coach with every skill at 0.
    """
    coach = staff.head_coach(team_id)
    analyst = staff.analyst(team_id)
    enemy_attack: tuple[tuple[AttackPlan, int], ...] = ()
    enemy_defense: tuple[tuple[DefenseSetup, int], ...] = ()
    if analyst is not None:
        power = analyst.skills["power_analysis"]
        noise = analyst_noise(power, rules.analyst_habit_noise_at_0)
        rng = rng_for(seed, "analyst", team_id, *labels)
        attack = noisy_weights(attack_plan_weights(opponent), noise, rng)
        defense = noisy_weights(defense_setup_weights(opponent), noise, rng)
        enemy_attack = tuple((plan, attack[plan]) for plan in AttackPlan)
        enemy_defense = tuple((setup, defense[setup]) for setup in DefenseSetup)
    skills = coach.skills if coach is not None else {}
    return CoachSetup(
        veto_pick=skills.get("veto_pick", 0),
        tactics=skills.get("tactics", 0),
        feedback=skills.get("feedback", 0),
        enemy_attack=enemy_attack,
        enemy_defense=enemy_defense,
        veto_noise_per_point=rules.veto_noise_per_point,
        lineup_noise_per_point=rules.lineup_noise_per_point,
        sharpness_per_point=rules.tactics_sharpness_per_point,
        memory_rounds=rules.feedback_memory_rounds,
        timeout_after_losses_at_0=rules.timeout_after_losses_at_0,
        timeout_feedback_step=rules.timeout_feedback_step,
    )
