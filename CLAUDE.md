# CLAUDE.md

Guidance for Claude (Claude Code or any AI coding assistant) working in this repository. Read this file fully before changing code or data. When this file and a request conflict, ask the user before proceeding.

---

## 1. Project Summary

**ZPC Manager** is a **text-based esports management simulation**. The player manages a professional team in a fictional 5v5 tactical shooter scene: recruiting players, managing finances, picking agents and tactics, and entering regional and world tournaments.

It draws on the management genre (Football Manager, Esport Manager, Teamfight Manager). Its distinctive feature is a **hero-agent system** with unique abilities, modeled as numeric modifiers in a round-by-round simulation.

- Overview, features, and roadmap: `README.md`
- Detailed design: `docs/GDD.md`
- Formulas and math: `docs/formulas.md`
- Competition circuit, calendar, and formats: `docs/competition.md`
- Contracts, transfers, retirement, youth intake, development: `docs/management.md`
- Decision history: `docs/decisions.md`

**Language policy (v0.1):** everything is in English: code, comments, docs, commit messages, and in-game text. Keep all player-facing strings in one place (see section 9) so localization can be added later.

---

## 2. Golden Rules

These override convenience. Follow them in every change.

1. **Original content only (IP rule).** Never use names, logos, characters, agents, abilities, maps, weapons, locations, or lore from Valorant or any Riot Games product, and never reuse a known character name from any other game or franchise (for example, Overwatch or Apex Legends). This applies to code, comments, variable names, sample data, tests, and docs. When creating new names, invent them; do not lightly alter existing ones. Ability effects must be original and expressed as abstract modifiers. **Exception by design:** match rules, timers, and economy numbers deliberately mirror Valorant's competitive ruleset (rules and numbers are mechanics, not protected expression); when a rule question comes up, follow Valorant's competitive behavior unless `docs/formulas.md` says otherwise. Agent kits must not copy specific Valorant abilities. Competition names never use "VCT", "Masters", "Champions", "Kickoff", or "Stage"; use the ZPC names in `docs/competition.md`.
2. **Deterministic simulation.** All randomness goes through a seeded RNG that is passed in explicitly. Same seed plus same inputs must produce the same outputs. Never call a global or unseeded random function in game logic. Each subsystem uses its own RNG stream derived from the master seed (see `docs/formulas.md` section 8), so adding a draw in one system never changes another.
3. **Logic and UI are separate.** Simulation and management code must run headless. Nothing in `sim/`, `management/`, `competition/`, `ai/`, `events/`, or `save/` may import from `ui/`.
4. **Data-driven balance.** Tuning constants, formulas' weights, agent effects, map values, and economy numbers live in `data/` (especially `data/tuning.json`), not hard-coded in logic.
5. **Never destroy user data.** Do not delete or overwrite files in `data/` or any save file without explicit instruction. Prefer adding new files or making targeted edits.
6. **Small, verifiable steps.** Make focused changes, run tests after each, and report results honestly, including failures.

---

## 3. Tech Stack

> **Status: decided 2026-12-02** (see `docs/decisions.md`).

| Item | Choice |
|---|---|
| Language | Python 3.12+ (`requires-python >= 3.12`); package `tacsim` under `src/` |
| Runtime state | `@dataclass(slots=True)` with integer state (ratings in hundredths, scrip, time in tenths) |
| Data validation | Pydantic v2, **only at boundaries** (`schema/`, `save/`, tools); JSON Schema exported to `docs/schemas/` |
| UI library | Textual (with Rich), version pinned |
| Test framework | pytest + Hypothesis (`derandomize=True` in CI) + pytest-xdist |
| Formatter / linter | ruff (lint + format) |
| Type checker | pyright, strict mode |
| Package manager | uv (lockfile `uv.lock` is committed) |
| Balance analysis | `multiprocessing` for runs; pandas + matplotlib are optional in the `analysis` dependency group (not currently imported by tools) |
| CI | GitHub Actions (`.github/workflows/ci.yml`) |
| Distribution | PyInstaller one-folder builds zipped per platform by the Release workflow (tag `v*`); `uv tool install` from source also works |

**Python-specific rules for determinism and speed**
- Never import `random`, `secrets`, or `numpy.random` inside `src/tacsim/`. Use `tacsim.core.rng`.
- Never iterate a `set`/`frozenset` in game logic (string hash order changes between runs). Sort first or use a list or dict.
- No Pydantic models inside `sim/`, `management/`, `competition/`, `ai/`, or `events/`. Convert at the boundary to plain dataclasses.
- Before comparing to a random draw, quantize probabilities to an integer threshold (`tacsim.core.rng.Rng.chance`), so platform `math.exp` differences cannot flip outcomes.
- NumPy and pandas are for tools only, never for the engine.

Fixed decisions:
- Static game data: JSON (CSV allowed for bulk tables)
- Save files: JSON with a `version` field
- Version control: Git

---

## 4. Commands

Keep this section accurate; other contributors and AI tools rely on it.

```bash
# install dependencies (creates .venv from uv.lock)
uv sync

# run the game
uv run zpc-manager          # or: uv run tacsim; add --check for a headless self-test

# run all tests (parallel)
uv run pytest -n auto

# run a single test file
uv run pytest tests/unit/test_rng.py

# lint and format
uv run ruff check .
uv run ruff format .

# type check
uv run pyright

# validate data files against schemas
uv run python tools/validate_data.py

# regenerate teams.json and players.json (seeded); --check verifies them
uv run python tools/generate_world.py

# export JSON Schemas to docs/schemas/
uv run python tools/export_schemas.py

# simulate one map with full commentary (teams by id or tag; add --breakdown for logit terms)
uv run python tools/sim_match.py --home t_0001 --away t_0013 --map m_glassmere --seed 1

# quick aggregate over random pairings (attacker share, round length, end reasons)
uv run python tools/sim_match.py --count 500

# headless balance simulation: 10,000 AI maps + 10,000 random-agent maps, report in reports/
uv run python tools/balance_sim.py              # add --seed N, --strict (exit 1 on any FAIL)

# multi-season career stability check (20 seasons, about 2 minutes on many cores)
uv run python tools/career_sim.py --seasons 20 --seed 1

# scripted manager plays seasons and checks invariants
uv run python tools/playtest.py --seasons 3 --seed 1 --team t_0012

# name check against other games (hashed list) and the third-party license list
uv run python tools/ip_check.py
uv run python tools/licenses.py

# packaged build: install PyInstaller, then build, self-test, and zip into dist/
uv sync --group release
uv run python tools/build_release.py
```

Before declaring a task done, run: tests, lint/format, and data validation (if data changed). If any command is not yet available, say so in your report.

---

## 5. Repository Layout and Dependency Rules

All source lives in the package `src/tacsim/`; the short names below are subpackages of it.

```
data/                    Static content and tuning (JSON/CSV)
src/tacsim/core/         Seeded RNG, seed derivation, rating conversion, IDs, calendar/time
src/tacsim/models/       Plain dataclasses: Player, Team, Agent, Map, Contract, Tournament
src/tacsim/schema/       Pydantic v2 models for data files (boundary only) and loaders
src/tacsim/sim/          Match simulation: veto, round, engagement, economy
src/tacsim/management/   Finance, transfers, scouting, training, morale, contracts
src/tacsim/competition/  Circuit, brackets, standings, Circuit Points
src/tacsim/ai/           AI team decision-making
src/tacsim/events/       Random event engine
src/tacsim/ui/           Textual interface: screens, tables, commentary rendering
src/tacsim/save/         Serialization, versioning, migrations
src/tacsim/worldgen/     Seeded generation of teams and players (integer math only)
src/tacsim/analysis/     Balance metrics and the parallel balance runner
src/tacsim/career/       Multi-season career loop (weeks, events, season close, intake) and save/load
tests/                   unit/, integration/, regression/
tools/                   validate_data, export_schemas, generate_world, balance_sim, career_sim,
                         playtest, ip_check, licenses, build_release
packaging/               PyInstaller entry point (launcher.py)
docs/                    GDD, formulas, competition, management, decisions, legal, playtest, schemas/
```

**Allowed dependency direction** (arrow means "may import"):

```
ui -> career, ai, management, competition, events, sim, models, core, save, schema
save -> schema, models, core
schema -> models, core
worldgen -> schema, models, core
analysis -> ai, sim, models, core
career -> ai, events, management, competition, sim, worldgen, schema, save, models, core
ai -> management, sim, models, core
events -> management, models, core
competition -> sim, models, core
management -> models, core
sim -> models, core
models -> core
core -> (nothing in src)
```

Rules:
- No circular imports. `tests/unit/test_architecture.py` enforces these arrows by scanning imports.
- `models/` contains data and simple helpers only; no I/O, no RNG calls, no UI.
- `tools/` may import from `src/` but `src/` must never import from `tools/`.
- Only `core/` constructs RNG instances and derives child seeds; everything else receives one as a parameter.
- The RNG algorithm is implemented in `core/`, not taken from the language's default random module.
- Iterate collections in sorted ID order before drawing random numbers; never rely on hash-map order.

---

## 6. Domain Glossary

| Term | Meaning |
|---|---|
| Agent | Playable character with a unique kit (2 skills + 1 ultimate) |
| Skill | One of an agent's two non-ultimate abilities: `basic` (bought) or `signature` (1 free charge per round) |
| Role | Agent category: `vanguard`, `warden`, `seeker`, `anchor` |
| Beacon | Attacker objective activated at a site (generic stand-in for a bomb-style objective) |
| Scrip | In-round currency |
| Funds | Team-level money |
| Buy strategy | Team-level buy decision: `eco`, `half`, `force`, `full` |
| Disarm | Defenders neutralizing an active Beacon (7 s, checkpoint at 3.5 s) |
| Rating | A player attribute on the 0.00 to 20.00 scale |
| Engagement | One duel or fight inside a round |
| Execute | Coordinated attacker push on a site |
| Retake | Defenders recovering a site after the Beacon is activated |
| Form | Short-term performance modifier |
| Mastery | A player's skill with a specific agent or map (0.00 to 20.00) |
| Veto | Pre-match map pick/ban phase |
| ZPC | Zenith Pro Circuit, the tier-1 circuit; prefix of every event name |
| Opening, Shot 1, Shot 2 | The three regional splits of a year |
| ZPC Premiere I / II | International events after Opening and after Shot 1 |
| ZPC Sovereign | Year-end world championship (highest event) |
| Circuit Points (CP) | Placement points used for seeding and the last Sovereign slots |
| Fans | A team's supporter count; drives merchandise and event collection income |
| Budgets | Board limits on monthly wages, season transfer fees, and academy stipends (one season pool) |
| League reputation | A regional league's standing; sets its yearly subsidy to teams |
| Board confidence | 0 to 100; the board's trust in the manager, judged against season goals |
| Manager reputation | The manager's own standing; decides which clubs offer a job after a dismissal |
| Training plan | A player's weekly plan: up to 3 attributes to work on and a practice / rest / stream split that adds up to 100 |
| Staff | Head coach, coaches, analyst, scouts; ten skills from 0 to 100 each, the role decides which count |
| Attribute groups | Control (aim, reflexes, clutch), Judgment (game sense, positioning, utility), Mental (communication, mentality, consistency) |
| Knowledge | How well the club knows another player (0 = ±5.00 ranges, 100 = exact); raised by scouts |
| Delegate | Hand the manager's match decisions to the head coach |

Use these terms consistently in code and docs. Do not introduce synonyms.

---

## 7. Domain Model and Invariants

**Core entities:** `Player`, `Team`, `Agent`, `Ability`, `Map`, `Contract`, `Match`, `Round`, `Tournament`, `Season`, `Sponsor`, `Event`.

**Invariants to enforce (with validation and tests):**
- A team has exactly 5 starters when entering a match; bench size is within configured limits.
- A player belongs to at most one team at a time; contract dates are consistent.
- Player ratings (attributes, hidden attributes, mastery) are floats from 0.00 to 20.00 with at most 2 decimals in JSON, and integer hundredths (0 to 2000) inside the game. The loader rejects anything else.
- Agent composition for a match: 5 agents, no duplicates on the same team (configurable).
- Each agent has exactly 2 skills (one `basic`, one `signature`) and 1 ultimate.
- All probability modifiers are in logit units; probabilities are clamped once, at the end, to a configured range (for example 0.02 to 0.98).
- Effects only use stats from the closed stat catalog in `docs/formulas.md` section 2; `mul` is only allowed on multiplier stats. There is no direct round-win effect.
- Match end (Valorant rules): first to 13; side swap after round 12; at 12-12, overtime swaps sides every round and ends as soon as a team leads by 2. A technical guard (`max_overtime_rounds_guard`) exists only so tests can prove termination; hitting it is an error.
- Round end follows the win conditions in `docs/formulas.md` section 3 (100 s clock, 45 s Beacon timer, 7 s disarm). Killing all attackers after activation does not win the round without a disarm.
- Scrip is per player, an integer, never negative, and never above 9,000.
- Team funds may go negative only if the board-confidence rules allow it; otherwise block the action.
- IDs are unique and prefixed (`p_`, `t_`, `a_`, `m_`, `tr_`, `sp_`, `ev_`, `st_`).

---

## 8. Simulation Specification (summary)

Full details belong in `docs/formulas.md`. Keep that document in sync with code.

**Round state machine**

```
BUY_PHASE -> TACTIC_SELECT -> OPENING_CONTACT -> MID_ROUND -> OBJECTIVE -> RESOLUTION
```

**Inputs per round:** team states, economy, chosen tactics, agent compositions, map, side, form/morale/fatigue, seeded RNG.
**Outputs per round:** winner, kill log, economy updates, ultimate points update, narrative events.

**Engagement formula (reference; full version in `docs/formulas.md` section 8)**

```
n(x) = (x - 10) / 10        ratings are on the 0.00 to 20.00 scale
skill(P) = w_aim*n(aim) + w_react*n(reflexes) + w_pos*n(positioning) + w_sense*n(game_sense)
           (+ w_clutch*n(clutch) when P is last alive)
logit(A beats B) = k*(skill(A) - skill(B)) + edges + info + loadout + map + matchup + condition
P(A beats B) = clamp(sigmoid(logit))
```

Every term is in logit units. All weights and `k` come from `data/tuning.json`.

**Where each attribute enters:** aim, reflexes, positioning, and game_sense go into skill. Clutch counts when the player is last alive. Utility scales ability effects. Communication drives the trade check. Consistency sets match-form noise. Mentality sets how fast form changes between matches.

**Ability modeling**
- Abilities are modifiers (`stat`, `op`, `value`) with a `phase`, `target`, `cost`, and `charges`/`ult_points`. The stat must come from the catalog.
- Effect value is scaled by agent mastery and the `utility` attribute. The same ability never stacks with itself, and each stat is capped per side.
- No coordinates, movement, or line-of-sight. If a mechanic seems to need space, translate it into an abstract modifier (for example, "reduces enemy info" or "raises execute success").
- Fixed order for every check: base skill, agent effects, loadout, map, matchup, condition, then caps, sigmoid, and clamp. The match log prints the breakdown in this order.

**Design preference:** simple, explainable rules beat detailed realism. Every outcome should be traceable in the match log.

---

## 9. Data and Content Conventions

- **Naming:** `snake_case` for fields and file names. IDs are lowercase with prefixes.
- **Schema versioning:** every data file type has a schema; validate on load and in CI. Changing a schema requires updating loader, validator, tests, docs, and (for saves) a migration.
- **Save files:** include `version`, `seed`, current `week`, and world state. Write migrations for each version bump and test them against old fixtures.
- **Player-facing text:** keep strings in a single module or data file (for example `src/tacsim/ui/strings.py` or `data/strings.json`), not scattered in logic. This enables localization later.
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

**Unit tests** cover: engagement probability math, economy rules (3,000 / 1,900-2,400-2,900 / 200 / 300 / cap 9,000, overtime 5,000, buy decisions), round clock and Beacon timer outcomes (time-out, detonation, disarm with checkpoint), rating parsing (0.00 to 20.00, 2 decimals), match end conditions (13 rounds, side swap, overtime win by 2), contract and finance rules, morale/form updates, ability modifier ordering, ID and schema validation.

**Integration tests** cover: a full match with a fixed seed, a full season with AI teams, save and load round trips, transfer negotiation flows.

**Regression (golden) tests:** with a fixed seed, a match or season produces a known result. When an intentional change alters it, update the golden file and explain why in the commit message.

**Property-style checks** (where supported): probabilities always within the clamp range; scrip never negative; match always terminates; the same seed gives identical results across runs.

**Balance tests (headless simulation):** run `tools/balance_sim.py` (10,000 AI maps plus 10,000 controlled maps with random agents). Agent win rates come from the controlled maps, so strong teams' agent preferences do not bias them. After a balance change, check at least seeds 1 to 3.

| Metric | Target band (tunable) |
|---|---|
| Win rate for each agent (controlled maps, mirror matches excluded) | 47% to 53% |
| Pick rate for each agent | 15% to 70% (12-agent pool: 5 of 12 per team gives a 41.7% average) |
| Attacker round share per map | 47% to 53%, and within ±0.02 of the map's `attacker_bias` |
| Win rate of the higher-rated team | Meaningfully above 50% but with real upsets (about 60% to 75% depending on gap) |
| Average match length | At least half of all maps have 20 to 26 rounds |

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
- Whether agent compositions may contain duplicate roles or duplicate agents
- Difficulty model for AI teams

- Exact shield and weapon prices for the current Valorant patch (re-check against Riot's patch notes); original names for the weapon roster
- Prize pool sizes, league stipend, and Circuit Point values (placeholders in `docs/competition.md`)
- Tier 2, promotion/relegation, and academy matches: planned for a later version
- Wage and financial rules (squad cost limits): planned for a later version

**Next steps**
- [x] Define the simulation math: logit units, stat catalog, engagement loop, RNG streams (`docs/formulas.md`)
- [x] Choose the tech stack; update sections 3 and 4
- [x] Write `docs/GDD.md` v0.1 (core loop, MVP scope, systems overview)
- [x] Define and validate schemas for player, agent, map, team, tuning (validator rejects unknown stats)
- [x] Schemas for tournaments, weapons, shields, matchups, sponsors, events, name pools (M1)
- [x] Build `tools/generate_world` (48 teams, 360 players incl. 48 free agents and 24 prospects, seeded) (M1)
- [x] Author 12 agents, 7 maps, 18 weapons, 4 shields, the ZPC circuit, sponsors, events (M1)
- [x] Match engine: engagement, round clock, economy, buys, tactics, ultimates, overtime (M2)
- [x] AI match decisions (lineup, buys, tactics, ultimates), commentary, `tools/sim_match.py` (M2)
- [x] Map veto and best-of series (M5)
- [x] Management rules: contracts, transfers, compensation, retirement, youth intake (M4)
- [x] Development, form, morale, fatigue, dynamic potential, scouting ranges (M4)
- [x] Career loop with AI rosters; 20-season stability check passes on seeds 1 to 3 (M4)
- [x] Real ZPC schedule: brackets, groups, Swiss, GSL, qualification, Circuit Points, prizes, reputation (M5)
- [x] AI fee transfers between teams (M5)
- [x] Save/load with versioning, including events in progress (M5)
- [x] Board goals, confidence, season review, dismissal and job offers (M7)
- [x] Random events from data/events.json with inbox letters (M7)
- [x] Playable text UI: start/load, weekly hub, squad, market, contracts, circuit, interactive series (M6)
- [x] Agent selection by the manager, tactical timeouts, opponent report, event progress, market search and sorting (M6 follow-ups)
- [x] Keyboard shortcuts and club finances: stipend, sponsors, shoots, merch, collections, budgets (M6)
- [x] Per-player training plans with practice / rest / stream; shared ticket takings (M6)
- [x] Staff: head coach (delegation), coaches (training by group), analyst (opponent report), scouts (hidden ratings, negotiation); Development hub (M6)
- [x] Schedule (month calendar), Club pages for every team, Home summary; sortable tables everywhere (M6)
- [x] M8: renamed to ZPC Manager, data and saves found outside the repo, PyInstaller release builds, guide letters and tips, playtest bot, name and license checks
- [x] Day-by-day Continue that stops for mail and match days; mail-client inbox; no sideways scrolling at 150 columns (M6)
- [x] AI teams calling tactical timeouts; AI clubs spending surplus cash (M7)
- [x] Rich-club money sink: monthly surplus upkeep (`rich_surplus_upkeep_permille`) and bench-churn upgrades for rich AI clubs (max funds ~3.62M vs 9.56M over 12 seasons on seed 2)
- [x] Build `tools/balance_sim` and set up the first win-rate report (M3)
- [x] First balance pass: all targets met on seeds 1 to 5 (M3)

---

## 15. Decision Log (starter)

Move detailed entries to `docs/decisions.md`.

| Date | Decision | Reason |
|---|---|---|
| 2026-12-23 | Rich-club money sink (`rich_surplus_upkeep_permille` + rich bench-churn upgrades), UI/market/save-load fixes, `rules.schema.json` export, doc sync | Resolve remaining hoarding issue and sync docs with v0.1.0 |
| 2026-12 | Text-based management sim with hero-agent system | Core product concept |
| 2026-12 | All content is original; fictional names only | Avoid IP infringement |
| 2026-12 | Abilities modeled as abstract modifiers | Keeps simulation simple, explainable, and balanceable |
| 2026-12 | English only for v0.1 | Simplify first version; strings centralized for later localization |
| 2026-12 | Deterministic seeded RNG everywhere | Reproducible bugs and balance testing |
| 2026-12-02 | Logit units for all modifiers; closed stat catalog; no round-win effect | One comparable modifier space; every outcome explainable |
| 2026-12-02 | Per-subsystem RNG streams; capped overtime | Stable golden tests; guaranteed termination |
| 2026-12-02 | Renamed Bastion, Pathfinder, Warden's Eye | Avoid other games' IP |
| 2026-12-02 | Rules, timers, and economy mirror Valorant's competitive ruleset | Owner's request: mechanics as close to Valorant as possible |
| 2026-12-02 | Ratings are floats 0.00 to 20.00 (2 decimals), stored as integer hundredths | Owner's request; exact and deterministic storage |
| 2026-12-02 | Agent kit is 2 skills (basic + signature) + 1 ultimate | Owner's request |
| 2026-12-03 | M8: name ZPC Manager, PyInstaller release zips per platform, guide, playtest bot, legal review | See docs/decisions.md, docs/legal.md |
| 2026-12-03 | M7: board goals and dismissal, random events, AI surplus spending and timeouts | See docs/decisions.md, docs/management.md §10-12 |
| 2026-12-03 | Day-by-day play, inbox messages, pages fit 150 columns | See docs/decisions.md, docs/management.md §9 |
| 2026-12-03 | Schedule, Club, and Home pages; every table sorts by header | See docs/decisions.md |
| 2026-12-03 | Staff (head coach, coaches, analyst, scouts), delegation, hidden ratings, Development hub; tactic counters also in early fights | See docs/decisions.md, docs/management.md §8 |
| 2026-12-03 | Per-player training plans (drag bar); ticket takings split between both teams by attendance × price | See docs/decisions.md |
| 2026-12-03 | Finance round 2: sponsor tiers D-S, asking brands, budget bar, league reputation and subsidy, tickets, qualification bonus | See docs/decisions.md |
| 2026-12-03 | Shortcuts (Space to continue, ? for the list) and club finances with budgets | See docs/decisions.md, docs/management.md §7 |
| 2026-12-03 | M6 follow-ups: agent picks, tactical timeouts (manager only), opponent report, event progress, market filters and sorting | See docs/decisions.md |
| 2026-12-03 | M6 built: Textual UI; per-round and per-half match control, switchable between rounds | See docs/decisions.md |
| 2026-12-03 | M5 built: ZPC formats as round generators, veto and series, circuit rewards, AI fee bids, versioned saves | See docs/decisions.md |
| 2026-12-03 | M4 built: management layer, career loop, career_sim; youth potential 12.20; stability criteria revised | See docs/decisions.md |
| 2026-12-02 | M4 rules agreed: youth and pro contracts, one move per window, minimum pro age 18, dynamic potential, youth intake = retirements ± 2 | See docs/management.md §6 |
| 2026-12-02 | M3: balance runner with controlled random-agent maps; first tuning pass passes all targets | See docs/decisions.md |
| 2026-12-02 | M2: engine per formulas.md §12; GDD buy and ultimate policies adopted | First playable map simulation |
| 2026-12-02 | M1: 12 agents, 7 maps, generated world (seed 20270101), roster 5 + 1 bench | Full M1 content; see docs/decisions.md |
| 2026-12-02 | Python 3.12+ / Pydantic v2 (boundary only) / Textual / pytest+Hypothesis / uv+ruff+pyright / GitHub Actions | One language for engine, tools, and tests; fast formula iteration |
| 2026-12-02 | Tier-1 ZPC circuit: 4 regions × 12 teams; Opening → Premiere I → Shot 1 → Premiere II → Shot 2 → Sovereign over 52 weeks | Owner's request; recognizable 3-letter brand without "VCT" |
