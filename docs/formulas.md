# Simulation Formulas (v0.2)

This is the source of truth for the match simulation math. `README.md` and `CLAUDE.md` only summarize it. When code and this document disagree, one of them is a bug: fix it and keep both in sync.

**Ruleset policy.** Match rules, timers, and economy numbers mirror Valorant's competitive ruleset as closely as possible. Game rules and numbers are not protected expression. All names, agents, ability kits, maps, weapon names, art, and lore stay original (see the IP rule in `CLAUDE.md`).

Values marked *(Valorant)* follow the current competitive ruleset. They were checked against community sources in 2026-12 and must be re-checked against Riot's patch notes before release. Values marked *(tune)* are our own placeholders. Every number lives in `data/tuning.json` or `data/*.json`, never in code.

---

## 1. Units

| Quantity | Unit / range | Notes |
|---|---|---|
| Player rating attributes | float **0.00 to 20.00**, at most 2 decimals | Stored internally as integer hundredths (0 to 2000); see below |
| Agent mastery, map mastery | same 0.00 to 20.00 scale | |
| Normalized attribute | `n(x) = (x - 10) / 10` | Range -1 to +1; 10.00 is an average professional |
| Probability modifiers | logit units (log-odds) | Every modifier that changes a chance is added in logit space |
| Probabilities | 0 to 1 float | Clamped once, at the end, to `[0.02, 0.98]` *(tune)* |
| Time | seconds, integer tenths internally | Round clock and Beacon timer |
| Scrip | integer, per player | In-round currency |
| Funds | integer, per team | Season money |
| Form | float -1 to +1 | Short-term performance |
| Morale, fatigue | integer 0 to 100 | State values, not ratings; normalized as `(x - 50) / 50` |

**Rating storage rule.** JSON files hold ratings as numbers with at most 2 decimals (for example `14.35`).
- The loader multiplies each rating by 100 and checks that the result is a whole number between 0 and 2000. Otherwise it fails with an error.
- Game logic works on these integer hundredths. It converts to a float only inside `n(x)`.
- Training and aging changes round to the nearest hundredth, with ties rounded to even, and are then clamped to 0.00 to 20.00.
- This keeps saves exact and results deterministic across platforms.

**Reading guide for logit modifiers** (starting from an even 50%):

| Logit modifier | Win chance |
|---|---|
| +0.10 | 52.5% |
| +0.20 | 55.0% |
| +0.40 | 59.9% |
| +0.80 | 69.0% |

---

## 2. Match rules *(Valorant)*

| Rule | Value |
|---|---|
| Teams | 5 vs 5 |
| Regulation | First to 13 rounds; teams play 12 rounds per side |
| Side swap | After round 12 |
| Overtime | Starts at 12-12. Teams swap sides **every round**. The match ends as soon as a team leads by 2 |
| Overtime scrip | Every player is set to 5,000 at the start of each overtime round |
| Draws | Rounds cannot be drawn |
| Tactical timeouts | 2 per team per map *(tune; check the current official pro rulebook)* |

**Tactical timeouts (M6).** Each team has `tactical_timeouts` = 2 per map, plus `overtime_timeouts` = 1 once overtime starts. A timeout is called before a round. It gives every player of that team `timeout_form_per_loss` × min(losing streak, `timeout_max_losses`) extra match form (0.15 per lost round, up to 0.45) for `timeout_rounds` = 2 rounds, so it only helps when the team is on a losing streak. It draws no random numbers. Only one timeout can be in effect at a time. In v0.1 only the human manager calls timeouts; AI teams never do (so AI-only matches and the golden tests are unchanged).

**Technical safety guard.** Overtime has no game-rule cap, but a hard limit of `max_overtime_rounds_guard` = 60 *(tune)* exists only so that property tests can prove every match terminates. Reaching it is logged as an error.

**Map veto (pro-standard)**

- **Pool:** 7 maps.
- **Best of 3:** A bans, B bans, A picks (B picks the starting side), B picks (A picks the side), A bans, B bans. The remaining map is the decider (A picks the side).
- **Best of 1:** teams alternate bans until one map remains. The team that did not make the last ban picks the side.
- **Seeding:** team A is the higher seed.

---

## 3. Round structure *(Valorant)*

| Phase | Duration |
|---|---|
| Buy phase | 30 s; 45 s in the first round of each half *(not simulated in time, kept for UI)* |
| Round clock | 100 s |
| Beacon plant | 4 s |
| Beacon timer after activation | 45 s (replaces the round clock) |
| Disarm (defuse) | 7 s, with a checkpoint at 3.5 s that is kept if the disarm is interrupted |

**Win conditions**

| Situation | Winner |
|---|---|
| All defenders eliminated (before or after activation) | Attackers |
| All attackers eliminated before activation | Defenders |
| Round clock reaches 0 before activation | Defenders |
| Beacon timer reaches 0 | Attackers, even if every attacker is dead |
| Defenders complete a disarm | Defenders |

Eliminating all attackers after activation does **not** win the round by itself. The defenders still have to finish the disarm before the Beacon timer runs out.

**State machine**

```
BUY_PHASE -> TACTIC_SELECT -> OPENING_CONTACT -> MID_ROUND -> OBJECTIVE -> RESOLUTION
```

---

## 4. Economy *(Valorant)*

Per player:

| Event | Scrip |
|---|---|
| First round of each half | 800 |
| Round win | 3,000 |
| Round loss, 1st in a row | 1,900 |
| Round loss, 2nd in a row | 2,400 |
| Round loss, 3rd or more in a row | 2,900 |
| Kill (any weapon or ability) | 200 |
| Beacon activation | 300 to **every** attacker, win or lose |
| Disarm bonus | none beyond the round win |
| Cap | 9,000 |

- A round win resets the loss streak.
- At the start of each half, all scrip and weapons reset, and so do purchased ability charges.
- In overtime, every player is set to 5,000 each round.
- Scrip is an integer and is never negative.

---

## 5. Equipment

**Shields** *(Valorant; re-check against the current patch)*

| Shield | Cost | Protection |
|---|---|---|
| None | 0 | 0 |
| Light | 400 | 25 |
| Regen | 650 | 25, regenerating over time |
| Heavy | 1,000 | 50 |

**Weapon classes.** The full weapon roster with original names lives in `data/weapons.json`. Prices follow Valorant's price points for each class *(Valorant)*:

| Class | Price range | Role in the simulation |
|---|---|---|
| Sidearm | 0 (free default) to 800 | Eco rounds, pistol rounds |
| SMG | 1,100 to 1,600 | Cheap anti-eco, close range |
| Shotgun | 850 to 1,850 | Close range, strong on `tight` maps |
| Rifle | 2,050 to 2,900 | Standard full buy |
| Sniper | 950 to 4,700 | Strong on `long_range` and `open` maps |
| Machine gun | 1,600 to 3,200 | Suppression, rarely bought |

Each weapon defines:
- `price`
- `strength`: logit units, relative to the default sidearm
- `range_profile`: `close`, `mid`, or `long`
- `armor_penetration`: 0 to 1

**Loadout term in an engagement**

```
loadout(P) = weapon.strength
           + map_range_bonus(weapon.range_profile, map.tags)
           + shield_value(P.shield) * (1 - enemy_weapon.armor_penetration)
```

The shield values in logit units are *(tune)*: none 0, light 0.15, regen 0.18, heavy 0.30.

**Carry-over between rounds** *(Valorant)*
- Survivors keep their weapon.
- Survivors keep their shield with probability `shield_keep_chance` = 0.5 *(tune)*. This stands in for shield damage, since hit points are not simulated.
- A killer may pick up the victim's weapon if it is stronger, with probability `pickup_chance` = 0.35 *(tune)*.
- Ultimate points carry over between rounds and halves.

**Buy strategies.** `eco`, `half`, `force`, and `full` are team-level buy decisions, not items. An AI or the manager's chosen policy picks one. Each player then buys the best weapon, shield, and abilities that strategy allows with their own scrip.

---

## 6. Agents and abilities

Every agent has exactly **2 skills and 1 ultimate**:

| Slot | Type | How it is obtained *(Valorant-style)* |
|---|---|---|
| Skill 1 | `basic` | Bought in the buy phase: `cost` per charge, up to `max_charges` |
| Skill 2 | `signature` | 1 free charge every round (some agents may also buy a 2nd) |
| Ultimate | `ultimate` | Usable when ultimate points reach `ult_points` (typically 6 to 9) |

**Charges and points** *(Valorant)*
- Unused purchased charges carry over to the next round, even if the player died. They reset at half-time.
- Ultimate points are earned as follows: +1 per kill, +1 per death, +1 to the player who activates the Beacon, +1 to the player who completes a disarm, and +1 per ultimate orb collected.
- **Ultimate orbs:** each map has 2. Each orb is collected with probability `orb_capture_chance` per round *(tune)*. Taking an orb costs `orb_time` seconds from the collecting side's clock budget.

**Effects** use the closed stat catalog in section 7.

**Effect scaling.** An ability's value scales with how well the player uses it:

```
effective_value = value * mastery_factor * utility_factor
mastery_factor  = 0.6 + 0.4 * (agent_mastery / 20)    (tune)
utility_factor  = 0.8 + 0.4 * (utility / 20)          (tune)
```

---

## 7. Stat catalog

Ability effects, maps, tactics, and traits may only modify stats from this list. The data validator rejects unknown stats.

| Stat | Unit | Read when | Side that benefits |
|---|---|---|---|
| `duel_edge` | logit | every engagement | owner |
| `first_contact_edge` | logit | opening engagement only | owner |
| `trade_edge` | logit | trade engagements only | owner |
| `post_plant_edge` | logit | engagements after activation | attackers |
| `retake_edge` | logit | engagements after activation | defenders |
| `info` | logit | every engagement and the activation check, as `info_own - info_enemy` | owner team |
| `execute_edge` | logit | activation check | attackers |
| `hold_edge` | logit | activation check (subtracted) | defenders |
| `disarm_edge` | logit | disarm-while-contested check | defenders |
| `trade_chance` | logit | trade check | team of the player who died |
| `time_delay` | seconds | added to the clock cost of the enemy's next action | owner team |
| `ability_cost` | multiplier | buy phase | owner |
| `ult_gain` | multiplier | ultimate point awards | owner |

There is no `round_win` stat. Every outcome must come from engagements, checks, and the clock so the match log can explain it.

**Operations**
- `add`: allowed on logit stats and `time_delay`.
- `mul`: allowed on `ability_cost` and `ult_gain` only.

**Stacking**
- The same ability never stacks with itself.
- Different sources add up.
- After summing, each logit stat from **abilities and synergies** is capped per side at `max_stat_total` = 0.6 *(tune)*.
- Fixed round modifiers (tactics, the defenders' hold edge, the post-plant edge, the map side edge) are added after the cap. The cap exists to stop ability stacking, not to swallow fixed rules.

**Resolution order** for every check:
1. base skill
2. agent effects
3. loadout
4. map
5. matchup
6. condition
7. caps, sigmoid, clamp

The match log prints the breakdown in this order.

---

## 8. Engagement

An engagement is one duel between player A and player B. The loser is eliminated.

**Skill**

```
n(x) = (x - 10) / 10
skill(P) = w_aim   * n(aim)
         + w_react * n(reflexes)
         + w_pos   * n(positioning)
         + w_sense * n(game_sense)
         + w_clutch * n(clutch)   only when P is the last player alive on their side
```

The weights `w_aim`, `w_react`, `w_pos`, and `w_sense` sum to 1. Defaults *(tune)*: aim 0.35, react 0.25, pos 0.20, sense 0.20, clutch 0.15.

**Condition**

```
cond(P) = w_form * match_form + w_morale * n_state(morale) - w_fatigue * n_state(fatigue)
match_form = form + Normal(0, sigma_form * (1 - consistency / 20))
```

**Win chance**

```
logit(A beats B) = k * (skill(A) - skill(B))
                 + (edges(A) - edges(B))
                 + (info(A) - info(B))
                 + (loadout(A) - loadout(B))
                 + (map(A) - map(B))
                 + matchup(agent(A), agent(B))   pair(A vs B) - pair(B vs A)
                 + (cond(A) - cond(B))
P(A beats B) = clamp(sigmoid(logit))
```

Default `k` = 2.0 *(tune)*. With this value, a skill gap of 0.2 (about 2 rating points across the board) gives roughly 60%.

**Engagement types**

| Type | Extra edges counted |
|---|---|
| `opening` | `first_contact_edge` |
| `mid` | none |
| `trade` | `trade_edge` for the trading side, plus `trade_base` = 0.2 *(tune)* |
| `post_plant` | `post_plant_edge` for attackers, `retake_edge` for defenders |

---

## 9. Round flow with the clock

**Clock costs.** Every action costs time from the active clock (the 100 s round clock, or the 45 s Beacon timer after activation):

| Action | Clock cost |
|---|---|
| Opening contact | Drawn from `opening_time[attack_plan]` *(tune)*, for example `rush` 8 to 15 s and `slow` 30 to 55 s |
| Each later engagement | Drawn from `engagement_time[plan]` *(tune)*, plus any enemy `time_delay` |
| Plant | 4 s |
| Disarm | 7 s, or 3.5 s if the checkpoint was already reached |

**Steps**

1. **BUY_PHASE.** Each team picks a buy strategy. Players buy weapons, shields, and abilities (section 5).
2. **TACTIC_SELECT.** Attackers pick a plan (`rush`, `default`, `split`, `slow`, `fake`). Defenders pick a setup (`stack`, `balanced`, `aggressive`, `retake`). `tactic_matrix[plan][setup]` gives an `execute_edge` value, and each plan and setup sets role weights for who takes engagements. The same matrix value, minus the matrix's mean and times `tactic_duel_weight` (2.0), is added to the attackers' `duel_edge` before activation, so a plan that counters the setup also wins more of the early fights. Centring keeps the attacker round share unchanged on average; only the counter matters.
3. **OPENING_CONTACT.** One attacker and one defender are drawn by `engage_weight = role_weight * trait_multiplier * tactic_role_weight`. They fight an `opening` engagement, which costs opening time.
4. **MID_ROUND loop.** After every kill:
   1. **End check.** Apply the win conditions in section 3.
   2. **Trade check.**
      ```
      P(trade) = sigmoid(trade_base_chance + w_comm * mean n(communication) + trade_chance)
      ```
      On success, a `trade` engagement follows immediately and costs `trade_time` = 1 to 3 s *(tune)*.
   3. **Activation check** (only before activation, and only if the clock has at least 4 s left):
      ```
      P(activate) = sigmoid(activation_base
                            + c_man * (alive_attackers - alive_defenders)
                            + execute_edge - hold_edge
                            + (info_att - info_def)
                            + logit(map.attacker_bias))
      ```
      On success: spend 4 s, award 300 scrip to every attacker and +1 ultimate point to the planter, and switch the clock to the 45 s Beacon timer.
   4. **Next engagement.** Draw one alive player per side by `engage_weight`. The engagement is `mid` before activation and `post_plant` after. Spend its clock cost.
   5. **Clock check.** Before activation, if the round clock runs out, the defenders win. After activation, if the Beacon timer runs out, the attackers win.
5. **OBJECTIVE: the disarm.**
   - **All attackers dead after activation.** The defenders disarm. They win if the Beacon timer has at least 7 s left, or at least 3.5 s if the checkpoint was reached. Otherwise the Beacon completes and the attackers win.
   - **Attackers still alive after activation.** The defenders may try a contested disarm when they have at least as many players alive:
     ```
     P(contested disarm) = sigmoid(disarm_base + c_man * (alive_def - alive_att) + disarm_edge - post_plant_edge)
     ```
     - Success: the disarm completes and the defenders win.
     - Failure: the attempt stops at the checkpoint with probability `checkpoint_chance` *(tune)*, then a `post_plant` engagement follows.
6. **RESOLUTION.** Apply the economy (section 4), award ultimate points (section 6), and handle carry-over (section 5).

---

## 10. Determinism and RNG streams

- **One algorithm.** The RNG algorithm (for example PCG32 or xoshiro128\*\*) is implemented in `core/`. It never relies on a language's default random module.
- **Derived seeds.** `core` derives child seeds from the master seed with a stable hash, for example `derive(master_seed, "match", match_id)` or `derive(master_seed, "week", week, "transfers")`.
- **Separate streams.** Each subsystem uses its own stream, so adding a draw in one system never shifts another.
- **Ordered iteration.** Iterate collections in sorted ID order before drawing from the RNG.
- **Integer state.** Ratings (hundredths), scrip, and time (tenths of a second) are integers, so they compare exactly. Golden tests compare floats with a tolerance.

---

## 11. Balance measurement

`tools/balance_sim` reports the following metrics against the targets in `CLAUDE.md` section 11:

- **Agent win rate.** Computed over **controlled maps** where agents are assigned at random, and only where one team fielded that agent. Mirror matches are excluded, because they always come out at 50%. Random assignment removes the bias of strong teams preferring certain agents.
- **Agent pick rate.**
- **Attacker round share per map.** Within ±0.02 of the map's `attacker_bias`, and inside 47% to 53%.
- **Higher-rated team win rate.** Bucketed by rating gap.
- **Match length.** Distribution of total rounds, plus the share of matches that go to overtime.
- **Round-end reasons.** Share of rounds ending by elimination, time, detonation, and disarm. Compare these with professional Valorant statistics as a sanity check.
- **Pistol-round conversion.** Win rate of round 2 for the team that won round 1.

---

## 12. Engine details fixed in M2

These rules close gaps that sections 4 to 9 left open. The engine in `src/tacsim/sim/` implements exactly this.

**Ability use per round**
- **Signature skill:** used every round (the free charge).
- **Basic skill:** one purchased charge is used per round while any remain.
- **Ultimate:** used when the player has enough points and the team's controller allows it. The AI uses it on full buys, in overtime, or when trailing by `use_when_trailing_by` rounds.
- **Phase to window:**

  | Phase | Active |
  |---|---|
  | `pre_round`, `engagement` | the whole round |
  | `execute` | until activation |
  | `post_plant`, `retake` | after activation |

- Effects with `op: mul` (`ability_cost`, `ult_gain`) are not applied yet. No shipped agent uses them.

**Fixed round modifiers** *(tune)*
- `defender_hold_duel_edge` is added to the defenders' `duel_edge` before activation, for holding prepared angles.
- `post_plant_base_edge` is added to the attackers' `post_plant_edge` after activation.

**Clock details**
- The first fight after activation also costs `retake_delay_s`, the time defenders need to reach the site.
- The defenders' `time_delay` is added once, to the plant cost. The attackers' `time_delay` is added once, to the disarm cost.
- A failed contested disarm costs 3.5 s if it reached the checkpoint, otherwise 1 s.

**Order of checks after each kill**
1. Trade check.
2. Activation check (before activation) or contested-disarm check (after activation).
3. The next engagement.

**Buying (per player, deterministic)**
1. **Budget by strategy:**
   - eco: `eco_budget`
   - half: `half_budget`
   - pistol, force, full: all of the player's scrip
2. **Weapon:** the strongest affordable weapon after reserving money for a shield (1,000 on full; 400 on force, half, and pistol).
   - Shotguns and machine guns are skipped.
   - Snipers are bought only by the lineup's designated sniper, and only on full buys.
   - A kept weapon is never bought again.
3. **Shield:** the best shield the remaining money affords (none on eco).
4. **Skill charges:** basic charges up to `max_charges` with the remaining money.

**AI buy strategy**
- Pistol on the first round of each half; full in overtime.
- Full when the team's average scrip is at least `full_threshold`.
- Force on the last round of a half or when the enemy is on match point.
- Eco when the average is below `eco_threshold`.
- Half otherwise.

**Player match rating** (scoreboard and MVP):

```
rating = (kills + 0.5 * first_kills + 0.5 * (activations + disarms) + 0.2 * rounds)
         / (deaths + 0.2 * rounds)
```

The MVP is the highest-rated player on the winning team.

**Unfamiliar agent:** a player on an agent outside their pool plays at mastery 5.00.

---

## 13. Balance changes in M3

**Information in duels.** `info` counts at `info_duel_weight` = 0.35 in engagements and at full weight in the activation check. At full weight, information agents dominated because the stat applies to every fight.

**Map side edge.** The attackers get `bias_duel_weight * logit(attacker_bias)` (weight 0.22) on `duel_edge` all round. It is a fixed modifier, so the stacking cap does not apply. This makes each map's attacker round share track its `attacker_bias`.

**Buying.** `eco_threshold` = 2,400. A team that loses the pistol round now saves on round 2, so the pistol winner converts round 2 about 72% of the time.

**Round flow** *(tune)*:

| Setting | Value |
|---|---|
| `activation_base` | -1.5 |
| `post_plant_base_edge` | 0.45 |
| `retake_delay_s` | 10 to 20 |
| `defender_hold_duel_edge` | 0.10 |
| Slow plan timing | opening 40 to 65 s, engagements 8 to 18 s |
| Default plan engagements | 6 to 15 s |
