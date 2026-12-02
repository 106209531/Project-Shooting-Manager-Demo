# CLAUDE.md

Guidance for Claude (Claude Code or any AI coding assistant) working in this repository. Read this file fully before changing code or data. When this file and a request conflict, ask the user before proceeding.

---

## 1. Project Summary

**Valosim** (working title) is a **text-based esports management simulation**. The player manages a professional team in a fictional 5v5 tactical shooter scene: recruiting players, managing finances, picking agents and tactics, and entering regional and world tournaments.

It draws on the management genre (Football Manager, Esport Manager, Teamfight Manager). Its distinctive feature is a **hero-agent system** with unique abilities, modeled as numeric modifiers in a round-by-round simulation.

- Overview, features, and roadmap: `README.md`
- Detailed design: `docs/GDD.md` (create it if missing)
- Formulas and math: `docs/formulas.md`
- Decision history: `docs/decisions.md`

**Language policy (v0.1):** everything is in English: code, comments, docs, commit messages, and in-game text. Keep all player-facing strings in one place (see section 9) so localization can be added later.

---

## 2. Golden Rules

These override convenience. Follow them in every change.

1. **Original content only (IP rule).** Never use names, logos, characters, agents, abilities, maps, weapons, locations, or lore from Valorant or any Riot Games product. This applies to code, comments, variable names, sample data, tests, and docs. When creating new names, invent them; do not lightly alter existing ones. Ability effects must be original and expressed as abstract modifiers.
2. **Deterministic simulation.** All randomness goes through a seeded RNG that is passed in explicitly. Same seed plus same inputs must produce the same outputs. Never call a global or unseeded random function in game logic.
3. **Logic and UI are separate.** Simulation and management code must run headless. Nothing in `sim/`, `management/`, `competition/`, `ai/`, `events/`, or `save/` may import from `ui/`.
4. **Data-driven balance.** Tuning constants, formulas' weights, agent effects, map values, and economy numbers live in `data/` (especially `data/tuning.json`), not hard-coded in logic.
5. **Never destroy user data.** Do not delete or overwrite files in `data/` or any save file without explicit instruction. Prefer adding new files or making targeted edits.
6. **Small, verifiable steps.** Make focused changes, run tests after each, and report results honestly, including failures.

---

## 3. Tech Stack

> **Status: not decided.** When the user picks a stack, fill this table and add an entry to `docs/decisions.md`. Until then, do not assume a language. If a task requires code, ask which stack to use.

| Item | Choice |
|---|---|
| Language | _TBD_ |
| UI library | _TBD_ (terminal/text) |
| Test framework | _TBD_ |
| Formatter / linter | _TBD_ |
| Data validation | _TBD_ (JSON Schema or equivalent) |
| Package manager | _TBD_ |

Fixed decisions:
- Static game data: JSON (CSV allowed for bulk tables)
- Save files: JSON with a `version` field
- Version control: Git

---

## 4. Commands

> Fill these in once the stack is chosen. Keep this section accurate; other contributors and AI tools rely on it.

```bash
# install dependencies
# <TBD>

# run the game
# <TBD>

# run all tests
# <TBD>

# run a single test file
# <TBD>

# lint and format
# <TBD>

# validate data files against schemas
# <TBD>

# headless balance simulation (default 10,000 matches, fixed seed)
# <TBD>
```

Before declaring a task done, run: tests, lint/format, and data validation (if data changed). If any command is not yet available, say so in your report.

---

## 5. Repository Layout and Dependency Rules

```
data/           Static content and tuning (JSON/CSV)
src/core/       Seeded RNG, config loading, ID generation, calendar/time
src/models/     Plain data structures: Player, Team, Agent, Map, Contract, Tournament
src/sim/        Match simulation: veto, round, engagement, economy
src/management/ Finance, transfers, scouting, training, morale, contracts
src/competition/ Leagues, brackets, standings, rankings
src/ai/         AI team decision-making
src/events/     Random event engine
src/ui/         Text interface: menus, tables, commentary rendering
src/save/       Serialization, versioning, migrations
tests/          unit/, integration/, regression/
tools/          generate_players, balance_sim, validate_data
docs/           GDD, formulas, decisions
```

**Allowed dependency direction** (arrow means "may import"):

```
ui -> management, competition, sim, models, core, save
save -> models, core
ai -> management, sim, models, core
events -> management, models, core
competition -> sim, models, core
management -> models, core
sim -> models, core
models -> core
core -> (nothing in src)
```

Rules:
- No circular imports.
- `models/` contains data and simple helpers only; no I/O, no RNG calls, no UI.
- `tools/` may import from `src/` but `src/` must never import from `tools/`.
- Only `core/` constructs RNG instances; everything else receives one as a parameter.

---

## 6. Domain Glossary

| Term | Meaning |
|---|---|
| Agent | Playable character with a unique kit (3 basic abilities + 1 ultimate) |
| Role | Agent category: `vanguard`, `warden`, `seeker`, `anchor` |
| Beacon | Attacker objective activated at a site (generic stand-in for a bomb-style objective) |
| Scrip | In-round currency |
| Funds | Team-level money |
| Loadout tier | `eco`, `half`, `force`, `full` |
| Engagement | One duel or fight inside a round |
| Execute | Coordinated attacker push on a site |
| Retake | Defenders recovering a site after the Beacon is activated |
| Form | Short-term performance modifier |
| Mastery | A player's skill with a specific agent or map (1 to 100) |
| Veto | Pre-match map pick/ban phase |

Use these terms consistently in code and docs. Do not introduce synonyms.

---

## 7. Domain Model and Invariants

**Core entities:** `Player`, `Team`, `Agent`, `Ability`, `Map`, `Contract`, `Match`, `Round`, `Tournament`, `Season`, `Sponsor`, `Event`.

**Invariants to enforce (with validation and tests):**
- A team has exactly 5 starters when entering a match; bench size is within configured limits.
- A player belongs to at most one team at a time; contract dates are consistent.
- Attributes are integers in the range 1 to 100 unless a field says otherwise.
- Agent composition for a match: 5 agents, no duplicates on the same team (configurable).
- Each agent has exactly 3 basic abilities and 1 ultimate.
- Probabilities are clamped to a configured range (for example 0.02 to 0.98) after all modifiers.
- A match ends when a team reaches 13 rounds with a lead of at least 2 after overtime rules apply; side swap happens after round 12; overtime begins at 12-12 and is played in pairs of rounds.
- Team funds may go negative only if the board-confidence rules allow it; otherwise block the action.
- IDs are unique and prefixed (`p_`, `t_`, `a_`, `m_`, `tr_`, `sp_`, `ev_`).

---

## 8. Simulation Specification (summary)

Full details belong in `docs/formulas.md`. Keep that document in sync with code.

**Round state machine**

```
BUY_PHASE -> TACTIC_SELECT -> OPENING_CONTACT -> MID_ROUND -> OBJECTIVE -> RESOLUTION
```

**Inputs per round:** team states, economy, chosen tactics, agent compositions, map, side, form/morale/fatigue, seeded RNG.
**Outputs per round:** winner, kill log, economy updates, ultimate points update, narrative events.

**Engagement formula (reference)**

```
score(P) = w_aim*aim + w_react*reflexes + w_pos*positioning + w_sense*game_sense
         + w_agent*agent_effect + w_loadout*loadout_value + w_form*form
         + map_modifier + matchup_modifier
P(A wins) = 1 / (1 + exp(-k * (score(A) - score(B))))
```

All weights and `k` come from `data/tuning.json`.

**Ability modeling**
- Abilities are modifiers (`stat`, `op`, `value`) with a `phase`, `target`, `cost`, and `charges`/`ult_points`.
- No coordinates, movement, or line-of-sight. If a mechanic seems to need space, translate it into an abstract modifier (for example, "reduces enemy info" or "raises execute success").
- Resolve modifiers in a fixed, documented order: base stats, agent effects, loadout, map, matchup, form/morale, then clamp.

**Design preference:** simple, explainable rules beat detailed realism. Every outcome should be traceable in the match log.

---

## 9. Data and Content Conventions

- **Naming:** `snake_case` for fields and file names. IDs are lowercase with prefixes.
- **Schema versioning:** every data file type has a schema; validate on load and in CI. Changing a schema requires updating loader, validator, tests, docs, and (for saves) a migration.
- **Save files:** include `version`, `seed`, current `week`, and world state. Write migrations for each version bump and test them against old fixtures.
- **Player-facing text:** keep strings in a single module or data file (for example `src/ui/strings.*` or `data/strings.json`), not scattered in logic. This enables localization later.
- **Generated content:** name pools in `data/names/`; the generator takes a seed and must be reproducible. Generated names must not match real pro players or known characters where avoidable.
- **Units and ranges:** document units (scrip, funds, weeks, percentages as 0 to 1 floats) in the schema.
- **Sample data:** always use fictional names following the IP rule.

---

## 10. Coding Conventions

- Follow the formatter and linter once chosen; do not hand-format against them.
- Use clear, full-word names. Avoid abbreviations except common ones (`id`, `rng`).
- Prefer pure functions in `sim/` and `management/`: take state and RNG, return new state plus a log, with no hidden global state.
- Use explicit types or type hints where the language supports them.
- Fail loudly on invalid data with informative errors; do not silently clamp except where the design says so.
- Keep functions small and single-purpose; keep modules cohesive.
- Comments explain **why**, not what. Document formulas with a reference to `docs/formulas.md`.
- Log simulation events via a structured event list, not print statements. `ui/` renders those events into text.
- Do not add new dependencies without a stated reason. Prefer the standard library.

---

## 11. Testing Strategy

**Unit tests** cover: engagement probability math, economy rules (win/loss/bonus, buy decisions), match end conditions (13 rounds, side swap, overtime), contract and finance rules, morale/form updates, ability modifier ordering, ID and schema validation.

**Integration tests** cover: a full match with a fixed seed, a full season with AI teams, save and load round trips, transfer negotiation flows.

**Regression (golden) tests:** with a fixed seed, a match or season produces a known result. When an intentional change alters it, update the golden file and explain why in the commit message.

**Property-style checks** (where supported): probabilities always within the clamp range; scrip never negative; match always terminates; the same seed gives identical results across runs.

**Balance tests (headless simulation):** run at least 10,000 matches with varied seeds using `tools/balance_sim`.

| Metric | Target band (tunable) |
|---|---|
| Win rate for each agent (when picked) | 47% to 53% |
| Pick rate for each agent | Not below 3% and not above 25% |
| Attacker win share per map | 47% to 53% |
| Win rate of the higher-rated team | Meaningfully above 50% but with real upsets (about 60% to 75% depending on gap) |
| Average match length | Mostly 20 to 26 rounds |

Report results as a table in your summary whenever a balance-affecting change is made.

---

## 12. Working Agreement for Claude

**Before coding**
- For large or ambiguous work (new system, formula change, schema change), propose a short plan first and wait for confirmation.
- If a design question has no answer in the GDD, ask the user and record the decision in `docs/decisions.md`.

**While coding**
- Work in small steps; run tests after each.
- Keep changes scoped to the request. Mention nearby issues instead of silently fixing them.
- Obey the Golden Rules in section 2 and the dependency rules in section 5.

**After coding (definition of done)**
- Tests pass; lint/format clean; data validated.
- Docs updated if behavior, schema, or formulas changed.
- A brief report: what changed, how it was verified, what remains, and any risks or assumptions.

**Commit messages:** imperative mood, short subject, optional body. Example: `Add overtime handling to match engine`.

**Branches:** `feature/<short-name>`, `fix/<short-name>`, `balance/<short-name>`.

**Pull request checklist**
- [ ] Follows the IP rule (all names original)
- [ ] No UI imports in logic layers
- [ ] RNG is seeded and passed in
- [ ] Tuning values are in data, not code
- [ ] Tests added or updated
- [ ] Balance simulation run and results attached (if relevant)
- [ ] Docs and schemas updated

---

## 13. Things Claude Must Not Do

- Use or invent content that closely mirrors Valorant agents, abilities, maps, weapons, or lore.
- Use unseeded or global randomness in game logic.
- Hard-code balance numbers inside logic.
- Add UI code to logic layers, or game rules to the UI.
- Modify save files or existing `data/` content destructively without being asked.
- Introduce a large dependency or framework without approval.
- Claim tests pass without running them; if something cannot be run, say so.
- Make sweeping refactors that were not requested.

---

## 14. Open Questions and Next Steps

Keep this list current; remove items when resolved.

**Open design questions**
- Tech stack choice (language, UI library)
- Exact number of agents and maps for MVP (current target: about 10 agents, 3 to 4 maps)
- Whether agent compositions may contain duplicate roles or duplicate agents
- Difficulty model for AI teams
- Final project name (the working title should be changed before public release)
- License choice

**Next steps**
- [ ] Choose the tech stack; update sections 3 and 4
- [ ] Write `docs/GDD.md` v0.1 (core loop, MVP scope, systems overview)
- [ ] Define and validate JSON schemas for player, agent, map, team, tournament
- [ ] Build `tools/generate_players` (50 to 100 fictional players, seeded)
- [ ] Prototype a single-round simulation, then a full match with overtime
- [ ] Build `tools/balance_sim` and set up the first win-rate report
- [ ] Add save/load with versioning

---

## 15. Decision Log (starter)

Move detailed entries to `docs/decisions.md`.

| Date | Decision | Reason |
|---|---|---|
| 2026-12 | Text-based management sim with hero-agent system | Core product concept |
| 2026-12 | All content is original; fictional names only | Avoid IP infringement |
| 2026-12 | Abilities modeled as abstract modifiers | Keeps simulation simple, explainable, and balanceable |
| 2026-12 | English only for v0.1 | Simplify first version; strings centralized for later localization |
| 2026-12 | Deterministic seeded RNG everywhere | Reproducible bugs and balance testing |
