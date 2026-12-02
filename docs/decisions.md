# Decision Log

Newest first. Each entry: date, decision, reason, and what it affects.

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
