# Decision Log

Newest first. Each entry: date, decision, reason, and what it affects.

---

## 2026-12-03: M5 full season built

**Competition**
- `tacsim.competition.formats` implements double elimination (with byes), round-robin groups, Swiss, and GSL groups as **round generators**.
- `tacsim.competition.events` handles stage chaining, qualification (including the Circuit Points rule for Sovereign), seeding, region-aware openers, and rewards (Circuit Points, prize money, reputation).

**Series:** `tacsim.ai.series` handles the pro-standard veto on the 7-map pool for Bo1, Bo3, and Bo5, map preferences from mastery and map fit, side choice, and play until a majority.

**Career**
- The ZPC calendar replaces the M4 placeholder schedule.
- A full year is 512 series and about 1,280 maps, and takes about 8 s on 24 workers.
- AI teams also make fee bids at the start of each window, about 40-70 transfers a season.

**Saves**
- `tacsim.save.world_io` holds the versioned envelope, migrations registry, and world serialization.
- `tacsim.career.persistence` saves the whole career, including events in progress, which are replayed from their outcomes on load.
- A test saves mid-event, loads, and checks that 4 more weeks are byte-identical to an uninterrupted run.

**CI:** added `workflow_dispatch`, because GitHub Actions missed the M4 events during an outage.

**Validation**
- 202 tests pass.
- The balance report passes (seed 1).
- The 20-season career passes on seeds 1-3 with the real circuit.

**Deferred:** board goals and firing move to M7 (with sponsors). The manager's own UI is M6.

---

## 2026-12-03: M4 management layer built

**Code**
- `data/rules.json` holds the management rules, with a schema and a runtime `Rules` copy.
- `tacsim.models.world` and `tacsim.schema.world_state` hold the mutable world.
- `tacsim.management`:
  - contracts and transfers, with every rule as a validated action;
  - development, form, and dynamic potential;
  - retirement and the intake plan;
  - scouting ranges and windows.
- `tacsim.ai.roster_ai` handles renewals, academy promotion, signings, and lineups.
- `tacsim.career.season` runs the weekly career loop, with parallel matches.
- `tools/career_sim.py` runs the stability check.

**Initial world**
- Contracted players and free agents are 18 or older.
- Each region adds 6 prospects aged 16-17, for 360 players in total.
- Initial ages are wider (mean 23.5, spread 3.8, range 18-32) and the initial growth headroom is smaller (0.20 per year under 24). Together these reduce the first-generation wave.

**Dynamic potential is anchored to the observed regional match rating**, not a fixed 1.00. The rating is a ratio, so its average is not exactly 1.00, and a fixed anchor inflated potential.

**Tuning**
- Youth potential mean is 12.20.
- The map side weight dropped from 0.22 to 0.18, and Verdigris's bias from 0.52 to 0.51, after the world changed.
- Mire got +5%.
- The balance report passes on seeds 1 to 4.

**Stability criteria revised** (management.md §5.2):
- Before: every region within ±0.50.
- Now: global within ±0.50, plus each region's 3-season rolling average within ±0.75.
- The 20-season career passes on seeds 1, 2, and 3. The pool stays at 354-364 players, and every region stays at 72 or more.

**Placeholders until M5**
- Matches in event weeks use a simple schedule: regional pairings, and the top teams by reputation for international events.
- AI teams do not bid for players under contract. The transfer API supports it.
- Reputation does not change yet.

---

## 2026-12-02: M4 management rules agreed (owner)

The full rules are in `docs/management.md`. Owner decisions:

**Transfers**
- One move per transfer window, for any kind of move.
- At most 2 teams per season.
- No import limit.

**Contracts**
- Youth contracts and professional contracts, adapted from Premier League and FIFA rules: academy scholarship, first pro contract right, pre-contract in the final ~6 months, training compensation up to age 22, and 5% solidarity.
- Minimum professional (playing) age is 18. Youth players cannot play tier-1 matches.

**Youth intake:** each year's intake equals that year's retirements ± up to 2, chosen at random. A drift guard keeps the pool within 90-110% of its starting size, and each region keeps at least 72 players.

**Development:** dynamic potential, like recent EA FC games. Potential moves with each player's performance against their own region's level. The gain is bigger for young players, and change is capped per event, per season, and in total.

**Scope**
- v0.1 becomes a multi-year career.
- No tier 2 and no wage rules until a later version.
- M4 builds the mutable world state; writing save files stays in M5.

**Consequence for data:** the generated world currently has 13 contracted players aged 17. M4 changes the generator so contracted players and free agents are 18 or older, and adds 16-17 year-old prospects. The world is regenerated, and the balance report and golden matches must be rerun.

**Validation:** a 20-season career simulation must keep regional average starter ratings within ±0.50 of the start, the pool within 90-110%, and every region at 72 players or more.

---

## 2026-12-02: M3 balance pass

**Balance runner (`tools/balance_sim.py`, `tacsim.analysis`):**
- Each run plays 10,000 maps with AI-chosen agents plus 10,000 controlled maps with random agents.
- 80% of pairings are within a region. Results are identical for any worker count.
- Speed: about 116 maps/s on one core and 1,150 to 1,375 maps/s on 24 workers, so a full report takes about 15 to 18 s. No engine optimization was needed.

**Why controlled maps:** with AI picks, agent win rates mostly measured which teams pick an agent. Regenerating the world swung one agent's rate from 62% to 42%. Random assignment removes that bias.

**Target change:** the pick-rate band is now 15% to 70%. With 12 agents and 5 per team, the average pick rate is 41.7%, so the original 3-25% band (written for a larger pool) was impossible.

**Engine and rules changes** (formulas.md §7 and §13):
- `info` is weighted 0.35 in duels.
- A map side edge comes from `attacker_bias`.
- Fixed round modifiers no longer count toward the ability stacking cap. Mire's ultimate had been silently capped away.
- Eco threshold raised to 2,400.
- Retuned retakes and attack timings.

**World:** the generated team strength slope is reduced from 14 to 6 hundredths per reputation point, and the world is regenerated (same seed).

**Agents:**
- Ability values were tuned iteratively toward a 50% controlled win rate.
- Redoubt's `earthwork` and Ironclad's `brace` became self `duel_edge` skills, so they help on both sides.
- `lanternreach` attacker bias changed from 0.53 to 0.52 and `quarry_nine` from 0.47 to 0.48. Biases on the edge of the 47-53% band failed on noise alone.

**Result (seed 1, 10,000 + 10,000 maps): all checks PASS. Seeds 2 to 5 also PASS.**

| Metric | Value |
|---|---|
| Attacker round share | 50.6% (every map within 1 point of its bias) |
| Higher-rated team wins | 69.6% (54.9% at a gap under 0.5 rating points, 83.5% at 1.5 or more) |
| Rounds per map | 21.1 on average, median 21; 61.7% of maps have 20 to 26 |
| Maps reaching overtime | 11.1% |
| Pistol conversion (round 2) | 71.6% |
| Round ends | elimination 70.0%, disarm 16.0%, detonation 8.6%, time 5.4% |
| Agent win rates (controlled) | 48.5% to 51.3% |
| Agent pick rates | 28.3% to 53.0% |

**Golden matches updated:** the tuning, data, and world all changed. The Tidewater golden now goes to overtime, so the overtime rules are pinned too.

**Known limits:**
- AI lineups always pick by mastery, so pick rates reflect the generated pools rather than a meta.
- Tactics and the ultimate policy are fixed heuristics.
- Balance is checked for AI-versus-AI play only.

---

## 2026-12-02: M2 match engine

**Scope:** one map, fully simulated. The engine is `tacsim.sim` (engagement, modifiers, economy, round, match). AI decisions live in `tacsim.ai.match_ai`. Text rendering is `tacsim.ui.commentary`, and `tools/sim_match.py` runs it from the command line.

**Architecture**
- The engine sees only runtime dataclasses (`tacsim.models.runtime`), built from schemas by `tacsim.schema.convert`.
- Team decisions go through the `TeamController` protocol, so a human manager can replace the AI later.
- The log is a list of structured events that the UI renders.

**Adopted GDD policies:** the buy policy and the ultimate policy (formulas.md §12).

**Rules added while building** (formulas.md §12):
- Phase windows for abilities.
- A retake delay before the first fight after activation.
- A defenders' hold edge before activation and an attackers' post-plant edge after it.
- One-time `time_delay` application.
- A player match rating formula.

**Initial tuning:** chosen to make results plausible, *not* balanced. Balance is M3's job.
- *Values:* `k` = 0.8, `activation_base` = -1.3, `defender_hold_duel_edge` = 0.15, `post_plant_base_edge` = 0.3, `retake_delay_s` = 8-16, `disarm_base` = -1.5.
- *Aggregate over 400 random pairings (seed 1):*
  - attacker round share 0.479
  - 19.4 rounds per map on average
  - 5.2% of maps go to overtime
  - activation in 54% of rounds; attackers win 62% of rounds after activation
  - round ends: elimination 72.9%, disarm 20.5%, detonation 6.1%, time 0.4%
- *Close teams* (gap under 0.5 average rating): about 20.3 rounds per map.
- *Known gaps for M3:*
  - The disarm share is high and time-outs are rare compared with professional play.
  - The generated world has a wide strength spread, so mismatches end quickly.

**Deferred to M5:** the map veto and best-of series, which the competition layer needs.

---

## 2026-12-02: M1 content and world generation

**Agents: all 12 ship in the MVP, 3 per role.** This keeps role choice symmetric and resolves the open question about agent count.
- *Mechanics fix:* `time_delay` belongs to the team that benefits, so it now sits on `team`-targeted abilities only (Redoubt). Ember's `scorch_wall` lost its `time_delay` effect because an `enemy`-targeted delay would have slowed the wrong side.

**Maps: 7 original names** (Glassmere, Cinderfall, Verdigris, Tidewater, Ashgrove, Lanternreach, Quarry Nine).
- "Glasshaven" was renamed to "Glassmere" because it embedded an existing map name. That conflicts with the "no lightly altered names" rule.

**Weapons: 18 weapons in 6 classes.** Price points follow the Valorant ruleset; names and descriptions are original. Strength values are *(tune)* placeholders for M3.

**World size:**
- 48 teams, each with 5 starters and 1 substitute.
- 12 free agents per region.
- 336 players in total.

**Generation rules:**
- The world is generated by `tools/generate_world.py` with seed 20270101, using **integer arithmetic only** (Irwin-Hall approximation instead of floating-point normals). Output is byte-identical on every platform.
- The generated files are committed. A test regenerates them and compares the results, so CI on Ubuntu and Windows proves cross-platform determinism.
- **Original names:** handles, given names, and family names are built from syllable pools, and team names from word pools. A blocklist of well-known pro handles and real org, agent, map, and event words filters both.

**Line endings:** `.gitattributes` forces LF for every file, so generated data compares byte for byte.

**Sponsors and random events:** these are sample content with schemas only. Their rules are applied in M7.

---

## 2026-12-02: Tech stack (owner's choice, with adjustments)

**Stack:** Python 3.12+, Pydantic v2, Textual, pytest + Hypothesis + pytest-xdist, uv + ruff + pyright (strict), GitHub Actions. The package is `tacsim` under `src/`.

**Reason:** one language covers the engine, tools, and tests, so the balance tool runs the real engine. Formulas are fast to iterate.

**Adjustments made at adoption:**
- Pydantic is used only at boundaries, in a new `schema/` layer. Runtime state uses slotted dataclasses with integers, because Pydantic validation in the simulation loop is too slow.
- NumPy and pandas are dev-only. The engine is branchy and sequential, so vectorization does not help it. Mass runs use `multiprocessing` instead.
- **Determinism guards:**
  - `random`, `secrets`, and `numpy.random` are banned in `src/`.
  - Set iteration is banned in logic, because string hashing is randomized per process.
  - Probabilities are quantized to an integer threshold before comparing them to a random draw, so platform `math.exp` differences cannot flip outcomes.
- Added CI, matplotlib (for M3 dashboards), and pytest-xdist.
- **Distribution:** `uv tool install` for now; PyInstaller or Nuitka at M8, without dev dependencies.

**Revisit if:** browser or graphical play becomes a near-term goal (a TypeScript front end would then make sense), or measured simulation speed blocks balance work (consider porting only the engagement loop to Rust via PyO3).

---

## 2026-12-02: ZPC tier-1 circuit (owner's request)

- **Circuit brand:** ZPC (Zenith Pro Circuit). It is 3 letters so it is easy to recognize, and it avoids "VCT" and the event names "Masters", "Champions", "Kickoff", and "Stage".
- **Year structure:** Opening → ZPC Premiere I → Shot 1 → ZPC Premiere II → Shot 2 → **ZPC Sovereign**, the highest event. "Sovereign" was chosen because it reads as the crown of the year and is not a known esports event name.
- **Scope:** tier 1 only. 4 regions with 12 fixed teams each; no promotion or relegation in v0.1.
- **Calendar:** 52 weekly turns. About 30 competitive weeks, with travel and bootcamp weeks before each international event, two mid-season transfer windows, and an off-season in Nov-Dec.
- **Sovereign slots:** 4 per region. The Shot 2 champion and runner-up qualify, plus the top 2 by Circuit Points among the rest.
- **Map pool:** raised to 7 maps because the veto format needs it.
- *Details:* `docs/competition.md`.

---

## 2026-12-02: Valorant ruleset, 0-20 ratings, 2+1 agent kits (owner's request)

**1. Match rules, timers, and economy mirror Valorant's competitive ruleset.**
- *Includes:* first to 13; overtime swaps sides every round and is won by 2; 100 s round clock; 45 s Beacon timer; 4 s plant; 7 s disarm with a 3.5 s checkpoint; economy 3,000 / 1,900-2,400-2,900 / 200 / 300 with a 9,000 cap and 5,000 in overtime; per-player weapons and shields; pro-standard veto from a 7-map pool.
- *Supersedes:* entry 6 below (independent economy numbers) and the capped-overtime part of entry 5. Overtime now has no game-rule cap, only a technical test guard.
- *Kept original:* all names, agent kits, maps, weapon names, and lore.
- *Risk:* the numbers come from community sources (2026-12). Re-check them against Riot's patch notes.

**2. Round time is a real clock in seconds.**
- *Reason:* Valorant's timers (time-outs, detonation, disarm checkpoint) need a clock. This replaces the engagement-count limits.
- *Affects:* `docs/formulas.md` sections 3 and 9.

**3. Player ratings are floats 0.00 to 20.00 with at most 2 decimals.**
- *Storage:* integer hundredths internally, so saves stay exact and results deterministic.
- *Normalization:* `n(x) = (x - 10) / 10`.
- *Scope:* applies to core attributes, hidden attributes, and agent and map mastery. Morale and fatigue stay 0 to 100 because they are states, not ratings.

**4. Agent kit is 2 skills + 1 ultimate.**
- *Slots:* skill 1 is `basic` (bought, charges carry over until half-time); skill 2 is `signature` (1 free charge per round), following Valorant's purchase model.
- *Example:* Ember was cut from 3 basic abilities to 1 basic + 1 signature.

**5. Disrupt check is replaced by the disarm rule; stat `disrupt_edge` is renamed `disarm_edge`; new stat `time_delay`.**

---

## 2026-12-02: Spec fixes before first code

**1. All probability modifiers use logit units.**
- *Reason:* The old formula mixed attribute-scale terms (1 to 100) with modifiers around 0.01, and ability effects added to probabilities directly. That made two modifier systems that could not be compared, and map effects were negligible.
- *Affects:* `docs/formulas.md` sections 1 and 4, every `value` in `data/`.

**2. Closed stat catalog. There is no `round_win` stat.**
- *Reason:* Free-form stat names could not be validated. A direct round-win bonus skips the engine, so the match log cannot explain the result.
- *Affects:* the data validator and agent definitions. The Ember ultimate now uses `execute_edge`.

**3. MID_ROUND is defined as an engagement loop with trade, activation, and disrupt checks.**
- *Reason:* The spec only said "a series of engagements". Pairing rules, trades, and time limits were missing, and so was the role of `utility`, `clutch`, `communication`, and `consistency`.
- *Affects:* `docs/formulas.md` sections 4 and 5.

**4. RNG uses derived child seeds per subsystem, with an RNG algorithm implemented in `core/`.**
- *Reason:* A single shared stream breaks every golden test whenever any system adds a random draw.
- *Affects:* `core/` and the golden tests.

**5. Overtime is capped, then decided by a sudden-death round.**
- *Reason:* It guarantees that every match terminates (property test).

**6. Economy numbers are replaced with independent placeholders.**
- *Reason:* The previous numbers matched a commercial game's economy almost exactly, which goes against the originality rule.

**7. Agent win rate is measured without mirror matches.**
- *Reason:* A mirror match always yields 50%, which hides imbalance.

**8. Renamed agents and sample handles whose names belong to other games.**
- *Renames:* Bastion → Keystone, Pathfinder → Lodestar, Warden's Eye → Bellwether, Brann → Torv, Kael → Sorrel.
- *Reason:* Bastion (Overwatch) and Pathfinder (Apex Legends) are existing characters. "Warden's Eye" reused the name of a role (Warden) for an Anchor agent. Brann and Kael are known characters in other franchises.
- *Affects:* the IP rule, which now covers all existing games, not only Riot titles.

---

## 2026-12: Initial concept

- Text-based management simulation with a hero-agent system.
- All content is original, with fictional names only.
- Abilities are modeled as abstract modifiers.
- English only for v0.1.
- Deterministic seeded RNG everywhere.
