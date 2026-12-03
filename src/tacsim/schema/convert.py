"""Convert validated data-file schemas into runtime dataclasses for the engine."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from pydantic import BaseModel

from tacsim.core.ratings import parse_rating
from tacsim.models.catalog import AbilityType, AttackPlan, DefenseSetup, MapTag, RangeProfile, Trait
from tacsim.models.circuit import (
    Circuit,
    EventDef,
    QualificationDef,
    ReputationRules,
    StageDef,
)
from tacsim.models.events import EventCondition, EventEffect, RandomEvent
from tacsim.models.finance import SponsorClause, SponsorDef
from tacsim.models.rules import (
    AgeRules,
    BoardRules,
    ConditionRules,
    ContractRules,
    DevelopmentRules,
    EventRules,
    FinanceRules,
    PotentialRules,
    RetirementRules,
    RosterRules,
    Rules,
    StaffRules,
    TrainingPreset,
    TrainingRules,
    TransferRules,
    YouthIntakeRules,
)
from tacsim.models.runtime import (
    Ability,
    Agent,
    Armory,
    AttackPlanConfig,
    DefenseSetupConfig,
    Effect,
    GameContent,
    GameMap,
    Matchups,
    PlayerProfile,
    Shield,
    SimConfig,
    Synergy,
    TeamProfile,
    Weapon,
)
from tacsim.schema.circuit import TournamentsSchema
from tacsim.schema.content import AbilitySchema, AgentSchema, MapSchema, PlayerSchema, TeamSchema
from tacsim.schema.equipment import AgentMatchupsSchema, ShieldSchema, WeaponSchema
from tacsim.schema.loader import DataSet
from tacsim.schema.rules import RulesSchema
from tacsim.schema.tuning import TuningSchema


def tenths(seconds: float) -> int:
    """Seconds to integer tenths of a second."""
    return round(seconds * 10)


def _range(values: tuple[float, float]) -> tuple[int, int]:
    return tenths(values[0]), tenths(values[1])


def build_config(tuning: TuningSchema) -> SimConfig:
    weights = tuning.engagement.skill_weights
    tactics = tuning.tactics
    return SimConfig(
        clamp_min=tuning.probability.clamp_min,
        clamp_max=tuning.probability.clamp_max,
        max_stat_total=tuning.probability.max_stat_total,
        k=tuning.engagement.k,
        w_aim=weights.aim,
        w_react=weights.reflexes,
        w_pos=weights.positioning,
        w_sense=weights.game_sense,
        w_clutch=tuning.engagement.clutch_weight,
        trade_base=tuning.engagement.trade_base,
        info_duel_weight=tuning.engagement.info_duel_weight,
        w_form=tuning.condition.form_weight,
        w_morale=tuning.condition.morale_weight,
        w_fatigue=tuning.condition.fatigue_weight,
        sigma_form=tuning.condition.sigma_form,
        mastery_base=tuning.effect_scaling.mastery_base,
        mastery_span=tuning.effect_scaling.mastery_span,
        utility_base=tuning.effect_scaling.utility_base,
        utility_span=tuning.effect_scaling.utility_span,
        half_start=tuning.economy.half_start,
        round_win=tuning.economy.round_win,
        loss_streak=tuple(tuning.economy.loss_streak),
        kill_reward=tuning.economy.kill,
        activation_reward=tuning.economy.beacon_activation,
        scrip_cap=tuning.economy.cap,
        overtime_scrip=tuning.economy.overtime_scrip,
        round_clock=tenths(tuning.round.round_clock_s),
        plant_time=tenths(tuning.round.plant_s),
        beacon_timer=tenths(tuning.round.beacon_timer_s),
        disarm_time=tenths(tuning.round.disarm_s),
        disarm_checkpoint=tenths(tuning.round.disarm_checkpoint_s),
        rounds_to_win=tuning.match.rounds_to_win,
        half_length=tuning.match.half_length,
        overtime_lead=tuning.match.overtime_lead,
        overtime_guard=tuning.match.max_overtime_rounds_guard,
        tactical_timeouts=tuning.match.tactical_timeouts,
        overtime_timeouts=tuning.match.overtime_timeouts,
        timeout_form_per_loss=tuning.match.timeout_form_per_loss,
        timeout_max_losses=tuning.match.timeout_max_losses,
        timeout_rounds=tuning.match.timeout_rounds,
        shield_keep_chance=tuning.carry_over.shield_keep_chance,
        pickup_chance=tuning.carry_over.pickup_chance,
        ult_per_kill=tuning.ultimate.per_kill,
        ult_per_death=tuning.ultimate.per_death,
        ult_per_activation=tuning.ultimate.per_activation,
        ult_per_disarm=tuning.ultimate.per_disarm,
        ult_per_orb=tuning.ultimate.per_orb,
        orbs_per_map=tuning.ultimate.orbs_per_map,
        orb_capture_chance=tuning.ultimate.orb_capture_chance,
        ult_on_full_buy=tuning.ultimate_policy.use_on_full_buy,
        ult_when_trailing_by=tuning.ultimate_policy.use_when_trailing_by,
        activation_base=tuning.round_flow.activation_base,
        man_advantage=tuning.round_flow.man_advantage,
        trade_base_chance=tuning.round_flow.trade_base_chance,
        communication_weight=tuning.round_flow.communication_weight,
        trade_time=_range(tuning.round_flow.trade_time_s),
        post_plant_time=_range(tuning.round_flow.post_plant_time_s),
        disarm_base=tuning.round_flow.disarm_base,
        checkpoint_chance=tuning.round_flow.checkpoint_chance,
        retake_delay=_range(tuning.round_flow.retake_delay_s),
        post_plant_base_edge=tuning.round_flow.post_plant_base_edge,
        defender_hold_duel_edge=tuning.round_flow.defender_hold_duel_edge,
        bias_duel_weight=tuning.round_flow.bias_duel_weight,
        tactic_duel_weight=tuning.round_flow.tactic_duel_weight,
        opening_trait_percent=dict(tuning.round_flow.opening_trait_percent),
        attack_plans={
            plan: AttackPlanConfig(
                opening_time=_range(item.opening_time_s),
                engagement_time=_range(item.engagement_time_s),
                role_weights=dict(item.role_weights),
                first_contact_edge=item.first_contact_edge,
                info=item.info,
            )
            for plan, item in tactics.attack.items()
        },
        defense_setups={
            setup: DefenseSetupConfig(
                role_weights=dict(item.role_weights), hold_edge=item.hold_edge, info=item.info
            )
            for setup, item in tactics.defense.items()
        },
        tactic_matrix={
            (AttackPlan(plan), DefenseSetup(setup)): value
            for plan, row in tactics.matrix.items()
            for setup, value in row.items()
        },
        map_range_bonus={
            (MapTag(tag), RangeProfile(profile)): value
            for tag, row in tuning.loadout.map_range_bonus.items()
            for profile, value in row.items()
        },
        full_threshold=tuning.buy.full_threshold,
        eco_threshold=tuning.buy.eco_threshold,
        half_budget=tuning.buy.half_budget,
        eco_budget=tuning.buy.eco_budget,
    )


def _ability(schema: AbilitySchema) -> Ability:
    return Ability(
        id=schema.id,
        type=schema.type,
        phase=schema.phase,
        target=schema.target,
        effects=tuple(Effect(effect.stat, effect.op, effect.value) for effect in schema.effects),
        cost=schema.cost or 0,
        max_charges=schema.max_charges or 0,
        free_charges=schema.free_charges_per_round or 0,
        ult_points=schema.ult_points or 0,
    )


def build_agent(schema: AgentSchema) -> Agent:
    by_type = {ability.type: _ability(ability) for ability in schema.abilities}
    return Agent(
        id=schema.id,
        name=schema.name,
        role=schema.role,
        basic=by_type[AbilityType.BASIC],
        signature=by_type[AbilityType.SIGNATURE],
        ultimate=by_type[AbilityType.ULTIMATE],
    )


def build_map(schema: MapSchema) -> GameMap:
    return GameMap(
        id=schema.id,
        name=schema.name,
        attacker_bias=schema.attacker_bias,
        tags=tuple(schema.tags),
        role_affinity=dict(schema.role_affinity),
        agent_affinity=dict(schema.agent_affinity),
    )


def build_armory(weapons: Sequence[WeaponSchema], shields: Sequence[ShieldSchema]) -> Armory:
    return Armory(
        weapons=tuple(
            Weapon(
                id=weapon.id,
                name=weapon.name,
                weapon_class=weapon.weapon_class,
                price=weapon.price,
                strength=weapon.strength,
                range_profile=weapon.range_profile,
                armor_penetration=weapon.armor_penetration,
                default=weapon.default,
            )
            for weapon in sorted(weapons, key=lambda item: (item.price, item.id))
        ),
        shields=tuple(
            Shield(id=shield.id, name=shield.name, cost=shield.cost, value=shield.value)
            for shield in sorted(shields, key=lambda item: (item.cost, item.id))
        ),
    )


def build_matchups(schema: AgentMatchupsSchema) -> Matchups:
    return Matchups(
        pairs={(pair.agent, pair.opponent): pair.value for pair in schema.pairs},
        synergies=tuple(
            Synergy(agents=tuple(sorted(item.agents)), stat=item.stat, value=item.value)
            for item in schema.synergies
        ),
    )


def build_player(schema: PlayerSchema) -> PlayerProfile:
    attributes = schema.attributes.model_dump()
    return PlayerProfile(
        id=schema.id,
        handle=schema.handle,
        primary_role=schema.primary_role,
        ratings={name: parse_rating(value) for name, value in attributes.items()},
        mastery={entry.agent_id: parse_rating(entry.mastery) for entry in schema.agent_pool},
        traits=tuple(Trait(trait) for trait in schema.traits),
    )


def build_team(schema: TeamSchema, players: Mapping[str, PlayerSchema]) -> TeamProfile:
    return TeamProfile(
        id=schema.id,
        name=schema.name,
        tag=schema.tag,
        players=tuple(build_player(players[player_id]) for player_id in schema.roster),
        aggression=schema.playstyle.aggression,
        tempo=schema.playstyle.tempo,
        utility_reliance=schema.playstyle.utility_reliance,
    )


def build_content(data: DataSet) -> GameContent:
    """Bundle the static content a match needs. Requires a fully loaded data set."""
    if data.tuning is None or data.matchups is None:
        raise ValueError("tuning.json and agent_matchups.json must be loaded")
    return GameContent(
        config=build_config(data.tuning),
        agents={agent.id: build_agent(agent) for agent in data.agents},
        maps={game_map.id: build_map(game_map) for game_map in data.maps},
        armory=build_armory(data.weapons, data.shields),
        matchups=build_matchups(data.matchups),
    )


def build_teams(data: DataSet) -> dict[str, TeamProfile]:
    players = {player.id: player for player in data.players}
    return {team.id: build_team(team, players) for team in data.teams}


def build_rules(schema: RulesSchema) -> Rules:
    """Convert rules.json into the runtime ``Rules`` (tuples instead of lists)."""

    def tupled(value: object) -> object:
        if isinstance(value, list | tuple):
            items: list[object] = list(value)  # pyright: ignore[reportUnknownArgumentType]
            return tuple(tupled(item) for item in items)
        return value

    def section[T](cls: type[T], model: BaseModel) -> T:
        values = {key: tupled(value) for key, value in model.model_dump().items()}
        return cls(**values)

    return Rules(
        ages=section(AgeRules, schema.ages),
        contracts=section(ContractRules, schema.contracts),
        roster=section(RosterRules, schema.roster),
        transfers=section(TransferRules, schema.transfers),
        retirement=section(RetirementRules, schema.retirement),
        youth_intake=section(YouthIntakeRules, schema.youth_intake),
        development=section(DevelopmentRules, schema.development),
        potential=section(PotentialRules, schema.potential),
        condition=section(ConditionRules, schema.condition),
        training=TrainingRules(
            **{
                key: tupled(value)
                for key, value in schema.training.model_dump().items()
                if key != "presets"
            },  # pyright: ignore[reportArgumentType]
            presets=tuple(
                TrainingPreset(
                    name=preset.name,
                    attributes=tuple(preset.attributes),
                    practice=preset.practice,
                    rest=preset.rest,
                    stream=preset.stream,
                )
                for preset in schema.training.presets
            ),
        ),
        finance=section(FinanceRules, schema.finance),
        staff=section(StaffRules, schema.staff),
        events=section(EventRules, schema.events),
        board=section(BoardRules, schema.board),
    )


def build_events(data: DataSet) -> tuple[RandomEvent, ...]:
    """Random events, in id order."""
    return tuple(
        RandomEvent(
            id=item.id,
            name=item.name,
            scope=item.scope.value,
            weight=item.weight,
            text_key=item.text_key,
            conditions=tuple(
                EventCondition(c.field.value, c.comparison.value, c.value) for c in item.conditions
            ),
            effects=tuple(
                EventEffect(e.field.value, e.change, e.duration_weeks) for e in item.effects
            ),
        )
        for item in sorted(data.events, key=lambda event: event.id)
    )


def build_sponsors(data: DataSet) -> tuple[SponsorDef, ...]:
    """Sponsor brands, in id order."""
    return tuple(
        SponsorDef(
            id=item.id,
            name=item.name,
            tier=item.tier.value,
            min_reputation=item.min_reputation,
            base_per_month=item.base_per_month,
            duration_months=item.duration_months,
            clauses=tuple(
                SponsorClause(clause.kind.value, clause.threshold, clause.event, clause.bonus)
                for clause in item.clauses
            ),
        )
        for item in sorted(data.sponsors, key=lambda sponsor: sponsor.id)
    )


def build_circuit(schema: TournamentsSchema) -> Circuit:
    """Runtime copy of tournaments.json, events in calendar order."""
    events: list[EventDef] = []
    for event in sorted(schema.events, key=lambda item: item.weeks[0]):
        events.append(
            EventDef(
                id=event.id,
                name=event.name,
                kind=event.kind,
                first_week=event.weeks[0],
                last_week=event.weeks[1],
                teams=event.teams,
                stages=tuple(
                    StageDef(
                        name=stage.name,
                        format=stage.format,
                        teams=stage.teams,
                        best_of=stage.best_of,
                        finals_best_of=stage.finals_best_of or stage.best_of,
                        groups=stage.groups or 1,
                        advance=stage.advance or 0,
                        byes=stage.byes,
                    )
                    for stage in event.stages
                ),
                qualification=tuple(
                    QualificationDef(source=rule.source, places=tuple(rule.places))
                    for rule in event.qualification
                ),
                circuit_points=dict(event.circuit_points),
                attended_points=event.attended_points,
                prize_pool=event.prize.pool,
                prize_split=tuple(event.prize.split_percent),
            )
        )
    reputation = schema.reputation
    return Circuit(
        code=schema.circuit.code,
        name=schema.circuit.name,
        events=tuple(events),
        teams_per_region=schema.teams_per_region,
        reputation=ReputationRules(
            regional_by_place=tuple(reputation.regional_by_place),
            regional_bottom_places=reputation.regional_bottom_places,
            regional_bottom_change=reputation.regional_bottom_change,
            international_by_place=tuple(reputation.international_by_place),
            international_attended=reputation.international_attended,
            minimum=reputation.minimum,
            maximum=reputation.maximum,
        ),
    )
