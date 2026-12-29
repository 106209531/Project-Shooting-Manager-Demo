# ZPC Manager

A **text-based esports management simulation**. You are the manager of a professional team in a fictional 5v5 tactical shooter scene: scout and sign players, balance the books, pick agents and tactics, compete through the ZPC circuit up to the ZPC Sovereign world championship, and build a dynasty.

Inspired by the management genre (Football Manager, Esport Manager, Teamfight Manager) with one distinctive twist: a **hero-agent system** where every agent has a unique kit that changes how rounds play out.

> **Disclaimer.** This is an independent fan-inspired project. It is not affiliated with, endorsed by, or sponsored by Riot Games or any other company. All players, teams, agents, abilities, maps, weapons, regions, and lore in this game are original fictional creations. Match rules, timers, and economy numbers deliberately mirror Valorant's competitive ruleset, since game rules are not protected expression. See [IP and Legal](#ip-and-legal).

> **Name.** The game is called **ZPC Manager**, after its own fictional Zenith Pro Circuit. The Python package is `tacsim` (internal name).

---

## Table of Contents

1. [Overview](#overview)
2. [Feature List](#feature-list)
3. [The Fictional World](#the-fictional-world)
4. [Core Loop and Calendar](#core-loop-and-calendar)
5. [Game Systems](#game-systems)
   - [Players](#players)
   - [Agents and Abilities](#agents-and-abilities)
   - [Maps](#maps)
   - [Match Simulation](#match-simulation)
   - [Team Finance](#team-finance)
   - [Scouting and Transfers](#scouting-and-transfers)
   - [Training, Form, and Morale](#training-form-and-morale)
   - [Tournaments](#tournaments)
   - [AI Teams](#ai-teams)
   - [Random Events](#random-events)
6. [Tech Stack](#tech-stack)
7. [Project Structure](#project-structure)
8. [Getting Started](#getting-started)
9. [How to Play](#how-to-play)
10. [Data Schemas](#data-schemas)
11. [Sample Match Log](#sample-match-log)
12. [Roadmap](#roadmap)
13. [IP and Legal](#ip-and-legal)
14. [Contributing](#contributing)
15. [License](#license)
16. [Glossary](#glossary)

---

## Overview

| Item | Detail |
|---|---|
| Genre | Management simulation, text-based |
| Perspective | Team manager (no direct control in matches) |
| Players per team | 5 starters plus bench |
| Ruleset | Mirrors Valorant's competitive rules: first to 13, side swap after round 12, overtime at 12-12 until a 2-round lead, 100 s rounds, 45 s Beacon timer |
| Player ratings | Float 0.00 to 20.00, at most 2 decimals |
| Agent kit | 2 skills + 1 ultimate |
| Scope of v0.1 (MVP) | Tier 1 only: 4 regions × 12 teams, 12 agents, 7-map pool, a multi-year career on the 52-week ZPC circuit |
| Language (v0.1) | English only |
| Status | v0.1.0 (first playable release) |

**Design pillars**

1. **Readable simulation.** Every outcome should be explainable. The match log and post-match report tell the player why they won or lost.
2. **Agents matter.** Roster building is not just "best five players." Agent pools, role balance, and map fit decide results.
3. **Meaningful money.** Every contract, bonus, and facility costs something. Financial pressure should force interesting trade-offs.
4. **Data-driven.** Agents, maps, players, formulas, and tuning values live in data files so the game can be balanced without touching code.
5. **Deterministic.** The same seed produces the same season. This makes bugs reproducible and balance testing possible.

---

## Feature List

**Team management**
- Build a roster of 5 starters, substitutes, and (post-MVP) coaching staff
- Set a team strategy: playstyle, preferred maps, default agent compositions
- Set each player's weekly training plan (attributes, practice / rest / stream)
- Handle player morale, form, and personalities

**Players and agents**
- Detailed player attributes (aim, game sense, positioning, utility usage, clutch, communication, mentality, and more)
- Player potential, age curves, traits, and role preferences
- Agent pools per player with mastery levels
- Agents with 2 skills (one bought, one free signature) and 1 ultimate, grouped into 4 roles

**Matches**
- Round-by-round simulation on a real round clock (100 s, 45 s Beacon timer, 4 s plant, 7 s disarm with a half checkpoint)
- Per-player economy, weapons, and shields priced like Valorant; buy strategies (eco, half, force, full)
- Agent counters and synergies
- Map advantages and side bias
- Play-by-play text commentary and a post-match report
- Pre-match veto phase (map pick and ban)
- Tactical timeouts and between-half adjustments

**Business**
- Budget, wages, prize money, sponsors, and operating costs
- Contract negotiation with release clauses and bonuses
- Scouting with imperfect information (fuzzy attribute ranges)
- Transfer market with AI-driven competition

**Competition**
- The ZPC circuit: three regional splits (Opening, Shot 1, Shot 2), two international ZPC Premiere events, and the ZPC Sovereign world championship
- Circuit Points for seeding and Sovereign qualification
- Travel weeks with a rest-or-bootcamp trade-off
- Rankings and a reputation system that affects sponsors and recruitment

**Technical**
- Seeded RNG for reproducible results
- JSON save files with versioning
- Headless simulation mode for balance testing
- Data-driven content (JSON/CSV)

---

## The Fictional World

All names here are original placeholders and can be changed freely.

**Regions (circuits)**

| Code | Region | Notes |
|---|---|---|
| NR | Northern Reach | Disciplined, structured, strong in defense |
| EA | Eastern Archipelago | Fast, aggressive, mechanically gifted talent |
| SS | Southern Sprawl | Unpredictable, creative, high variance |
| WF | Western Federation | Well funded, deep sponsorship market |

**Currencies**
- **Funds**: team-level money (wages, prizes, sponsors)
- **Scrip**: in-round currency used to buy loadouts

**Buy strategies** (team-level decisions): `eco`, `half`, `force`, `full`. Players then buy weapons, shields, and skills with their own Scrip.

**Objective**: attackers carry a **Beacon** and activate it at a site (4 s). It then completes after 45 s unless defenders disarm it (7 s, with progress saved at 3.5 s). Attackers win by eliminating all defenders or when the Beacon completes. Defenders win by eliminating all attackers before activation, by running out the 100 s round clock, or by disarming.

---

## Core Loop and Calendar

```
        +--------------------------------------------------+
        |                                                  |
        v                                                  |
  Weekly management ---> Match day ---> Results & report --+
  (training, scouting,   (veto, sim,    (money, morale,
   contracts, staff)      timeouts)      rankings, news)
```

**Time model.** The game advances in **weekly turns**. One year is 52 weeks, and week 1 is early January. International weeks can contain several match days.

| Weeks | Approx. dates | Phase |
|---|---|---|
| 1-2 | early Jan | Pre-season, roster lock |
| 3-7 | mid Jan - mid Feb | **ZPC Opening** (regional) |
| 8 | late Feb | Travel / bootcamp |
| 9-10 | late Feb - early Mar | **ZPC Premiere I** (international, 8 teams) |
| 11 | mid Mar | Mid-season transfer window 1 |
| 12-19 | mid Mar - mid May | **ZPC Shot 1** (regional: groups, then playoffs) |
| 20-21 | late May | Travel / bootcamp |
| 22-24 | June | **ZPC Premiere II** (international, 12 teams) |
| 25-26 | late Jun - early Jul | Mid-season transfer window 2, final roster lock |
| 27-34 | July - early Sep | **ZPC Shot 2** (regional; decides Sovereign slots) |
| 35-36 | mid Sep | Travel / bootcamp |
| 37-40 | late Sep - mid Oct | **ZPC Sovereign** (world championship, 16 teams) |
| 41-43 | late Oct - early Nov | Season close: awards, contract expiries, retirements |
| 44-52 | Nov - Dec | Off-season: main transfer window, youth intake |

Full calendar, formats, and qualification rules: `docs/competition.md`. Week counts are tunable in `data/tournaments.json`.

---

## Game Systems

### Players

Each player has:

| Group | Fields |
|---|---|
| Identity | id, handle, real name, age, nationality, region |
| Role | primary role, secondary role |
| Core attributes (0.00 to 20.00) | aim, reflexes, game_sense, positioning, utility, clutch, communication, mentality, consistency |
| Hidden (0.00 to 20.00) | potential, injury_proneness, professionalism, ambition, loyalty |
| Dynamic | form (-1 to +1), morale and fatigue (0 to 100) |
| Agent pool | list of `{agent_id, mastery}` with mastery 0.00 to 20.00 |
| Contract | type (`pro`/`youth`), team, wage, start season, end season, optional release clause |
| Traits | tags such as `entry_fragger`, `clutch_master`, `tilt_prone`, `leader` |

**Rating scale.** Every rating is a float from 0.00 to 20.00 with at most 2 decimals. 10.00 is an average professional and 16 or more is world class. Internally, ratings are stored as integer hundredths so that saves and simulations stay exact.

**Development.** Attributes grow with age and training until a peak window (about 22 to 26) and decline slowly after. Potential caps long-term growth. Mentality and consistency affect how much form fluctuates.

### Agents and Abilities

Agents are grouped into four **roles**. These names are original; the functions are common genre archetypes.

| Role | Purpose | Typical strengths |
|---|---|---|
| Vanguard | Create space and take first contact | Entry success, trade potential |
| Warden | Control areas and deny vision | Site take, post-plant control |
| Seeker | Gather information and enable teammates | Info advantage, retake support |
| Anchor | Hold sites and punish pushes | Defense hold, late-round clutch |

**Ability structure.** Every agent has exactly **2 skills and 1 ultimate**, modeled as **modifiers** applied to the simulation, not spatial effects:

| Slot | Type | How it is obtained |
|---|---|---|
| Skill 1 | `basic` | Bought in the buy phase; unused charges carry over until half-time |
| Skill 2 | `signature` | 1 free charge every round |
| Ultimate | `ultimate` | Needs 6 to 9 points: +1 per kill, death, Beacon activation, disarm, or ultimate orb |

An ability definition specifies:
- **phase**: when it can apply (`pre_round`, `engagement`, `execute`, `post_plant`, `retake`)
- **target**: `self`, `team`, `enemy`
- **stat** or **probability** modified
- **magnitude** and **duration** (in rounds or engagements)
- **cost** (scrip) and **charges** per round
- **ultimate points** required (ultimates only)

**Example roster (placeholder agents)**

| Agent | Role | Hook |
|---|---|---|
| Ember | Vanguard | Burst entry that boosts first-contact odds |
| Kestrel | Vanguard | Speed window that improves trades |
| Ironclad | Vanguard | Shield push that absorbs the first opposing kill |
| Mire | Warden | Slows enemy site takes, boosts post-plant holds |
| Vesper | Warden | Layered vision denial, penalizes enemy info |
| Tallow | Warden | Smoke-like cover that raises execute success |
| Sonar | Seeker | Reveals enemy count, improves retake odds |
| Halcyon | Seeker | Reduces enemy reaction advantage on pushes |
| Lodestar | Seeker | Teammate buff after a successful scan |
| Keystone | Anchor | Strengthens a single site hold |
| Bellwether | Anchor | Early warning that blunts rushes |
| Redoubt | Anchor | Delays enemy Beacon activation |

The MVP ships all 12 (3 per role). Full kits are in `data/agents.json`.

**Effects use a closed stat catalog** (`duel_edge`, `first_contact_edge`, `trade_edge`, `info`, `execute_edge`, `hold_edge`, `post_plant_edge`, `retake_edge`, `disarm_edge`, `trade_chance`, `time_delay`, `ability_cost`, `ult_gain`). Probability stats are in logit units. There is no direct "win the round" effect: every outcome goes through engagements and checks so the log can explain it. Effect strength scales with the player's agent mastery and `utility` attribute. See `docs/formulas.md`.

**Counters and synergies.** A matrix in `data/agent_matchups.json` gives pairwise modifiers (for example, an agent that punishes area denial) and composition synergies (for example, two Wardens on one site).

### Maps

Each map has:

| Field | Description |
|---|---|
| id, name | Original fictional name |
| sites | Number of Beacon sites (2 or 3) |
| attacker_bias | Baseline attacker round share (about 0.47 to 0.53); enters the activation check and is verified by the balance simulation |
| role_affinity | Per-role modifier on this map |
| agent_affinity | Per-agent modifier on this map |
| site_profiles | Per-site attributes: openness, chokes, retake difficulty |
| tags | `tight`, `open`, `vertical`, `long_range` |

### Match Simulation

**Match flow**

1. **Pre-match**: scouting report, pro-standard veto from a 7-map pool (Bo3: ban, ban, pick, pick, ban, ban, decider), agent selection.
2. **Rounds**: each round runs the state machine below.
3. **Half-time**: side swap after round 12; scrip, weapons, and purchased skill charges reset (ultimate points carry over).
4. **Overtime**: starts at 12-12, sides swap every round, every player gets 5,000 scrip per round, and the match ends as soon as a team leads by 2.
5. **Post-match**: result, player ratings, report, morale and finance updates.

**Round state machine**

```
BUY_PHASE -> TACTIC_SELECT -> OPENING_CONTACT -> MID_ROUND -> OBJECTIVE -> RESOLUTION
```

- **BUY_PHASE**: each team picks a buy strategy; each player buys a weapon, a shield, and skill charges with their own scrip.
- **TACTIC_SELECT**: attackers choose a plan (`rush`, `default`, `split`, `slow`, `fake`); defenders choose a setup (`stack`, `balanced`, `aggressive`, `retake`).
- **OPENING_CONTACT**: one attacker and one defender, drawn by role and tactic weights, fight the first engagement.
- **MID_ROUND**: after each kill, a trade check (driven by `communication`), then an activation check for attackers, then the next engagement. Every action spends time on the 100 s round clock.
- **OBJECTIVE**: after activation the 45 s Beacon timer runs; engagements use post-plant and retake edges. Defenders must finish a 7 s disarm in time, even if every attacker is dead.
- **RESOLUTION**: winner, kills, economy update, ultimate points update.

**Engagement resolution (summary)**

Every term is in logit units, so skill, abilities, loadout, map, and matchup are directly comparable:

```
skill(P) = w_aim*n(aim) + w_react*n(reflexes) + w_pos*n(positioning) + w_sense*n(game_sense)
           (+ w_clutch*n(clutch) when last alive)        where n(x) = (x - 10) / 10

logit(A beats B) = k*(skill(A) - skill(B)) + edges + info + loadout + map + matchup + condition
P(A beats B)     = clamp(sigmoid(logit))
```

The full model (every term, check, and default) is in `docs/formulas.md`. All weights and `k` are tunable in `data/tuning.json`. Randomness comes from per-subsystem RNG streams derived from the save's master seed.

**Economy model (per player, Valorant values)**

| Event | Scrip |
|---|---|
| First round of each half | 800 |
| Round win | 3,000 |
| Round loss | 1,900 / 2,400 / 2,900 for the 1st / 2nd / 3rd+ loss in a row |
| Kill | 200 |
| Beacon activation | 300 to every attacker, win or lose |
| Overtime | 5,000 per player each round |
| Cap | 9,000 |

Weapons (6 classes priced like Valorant, original names) live in `data/weapons.json`. Shields (light 400, regen 650, heavy 1,000) live in `data/shields.json`. Survivors keep their weapon, and killers may pick up stronger weapons.

**Outputs of a match**: final score, per-round log, per-player stats (kills, deaths, assists, impact), rating, MVP, and a short narrative summary.

### Team Finance

**Income**: the regional league's yearly subsidy (scaled by league reputation), monthly support for small clubs, half the ticket takings of every regional series, player streams, prize money for the top places, a bonus for qualifying for an international event, sponsors (35 brands in tiers D to S, up to 5 at once; brands make offers and the manager can ask them), advertising shoots, merchandise from fans, international event collections, transfer fees.
**Expenses**: player wages, academy stipends, staff wages and severance, operations (plus scale upkeep on cash reserves above 36 months of running costs), travel to international events, transfer fees, termination payouts.

**Budgets**: the board gives a season pool split into wages, transfers, and academy; the manager re-splits it by dragging the budget bar on the Finances page. AI clubs obey the same budgets. Details: `docs/management.md` section 7.

Rules:
- Budget and board confidence are reviewed monthly and at season close; running a deficit lowers board confidence.
- Sponsors have minimum reputation requirements and placement/reputation bonus clauses.
- Falling below the board confidence threshold or bankrupt limit leads to dismissal (with job offers to continue your career elsewhere).

### Scouting and Transfers

- **Scouting** reveals attributes as ranges (±5.00 when unscouted) that narrow with 2-week scout missions.
- **Transfer market**: free agents, 16-17 year-old prospects, and contracted players (regional and abroad). Scout negotiation can lower prices or risk collapsed talks.
- **Contracts**: pro contracts (1-3 seasons, wage, optional release clause) and youth academy contracts (1-2 seasons, fixed stipend).
- **Windows**: open in pre-season, mid-season, and off-season, plus emergency signings when a roster drops below 5 eligible players.

### Training, Form, and Morale

- **Training plan** (per player, weekly): up to three attributes to work on, and a practice / rest / stream split that adds up to 100, set by dragging a bar. Practice drives growth, rest clears fatigue and boosts morale, streaming earns money and fans.
- **Form** moves with recent results and individual performance.
- **Morale** responds to match results, heavy rest plans, and random events (such as team retreats or locker-room conflicts).
- **Fatigue** builds with matches, heavy training, and shoots; high fatigue increases burnout/injury event risk.

### Tournaments

v0.1 covers **tier 1 only**: 4 regions with 12 fixed teams each (48 teams), no promotion or relegation. Every event belongs to the **ZPC (Zenith Pro Circuit)**.

| Event | Type | Teams | Format (default) | Qualifies |
|---|---|---|---|---|
| ZPC Opening | Regional | 12 per region | Double elimination; top 4 seeds get byes | Top 2 → Premiere I |
| ZPC Premiere I | International | 8 | Double elimination | — |
| ZPC Shot 1 | Regional | 12 per region | 2 groups of 6 (round robin), then 8-team double elimination | Top 3 → Premiere II |
| ZPC Premiere II | International | 12 | Swiss stage (seeds 2-3), then 8-team double elimination with the regional champions | — |
| ZPC Shot 2 | Regional | 12 per region | Same as Shot 1 | Champion and runner-up → Sovereign |
| **ZPC Sovereign** | World championship | 16 | 4 GSL groups, then 8-team double elimination | — |

All matches are best of 3; upper finals, lower finals, and grand finals are best of 5. **Circuit Points** from every event seed later events and award the last 2 Sovereign slots per region. Prize pools, CP tables, and slots are data-driven (`data/tournaments.json`). Details: `docs/competition.md`.

### AI Teams

AI-managed teams:
- Hold budgets and make signing, renewal, and transfer decisions within club budgets (with rich clubs shopping internationally, renewing starters at a premium, upgrading staff, and replacing bench depth when buying upgrades)
- Choose tactics and map vetoes using team playstyle plus head-coach and analyst skills, and select distinct agents by mastery and map affinity
- Call tactical timeouts through their head coach based on losing streaks and Feedback skill
- *(Post-MVP)* Difficulty scaling and meta-adoption delay are planned for a future release

### Random Events

Examples: injuries, visa delays, burnout, locker-room conflict, sponsor offers, viral clips, rival poaching attempts. Events are defined in `data/events.json` with conditions, weights, and effects.

---

## Tech Stack

Decided on 2026-12-02 (see `docs/decisions.md`).

| Part | Tool | Why |
|---|---|---|
| Engine and management logic | Python 3.12+ (`dataclass(slots=True)`, type hints) | Fast to write and tune; formulas read like the math |
| Data and schemas | JSON + Pydantic v2 (boundary only) | Typed, range-checked loading; JSON Schema export |
| Text UI | Textual (with Rich) | Full terminal UI on Windows, macOS, Linux |
| Balance tools | Python + `multiprocessing` (optional `analysis` group: numpy, pandas, matplotlib) | Runs the real engine headless in the same codebase |
| Tests | pytest + Hypothesis + pytest-xdist | Unit, seed-based regression, and property tests |
| Tooling | uv, ruff, pyright (strict on `src`), GitHub Actions | Reproducible env, lint/format, type checks, CI |
| Distribution | PyInstaller one-folder release zips (Windows, Linux, macOS) + `uv tool install` | Built and self-tested via GitHub Actions |

---

## Project Structure

```
.
├── README.md
├── CLAUDE.md
├── CHANGELOG.md
├── THIRD_PARTY_NOTICES.md
├── LICENSE                  # MIT
├── pyproject.toml / uv.lock
├── packaging/
│   └── launcher.py          # PyInstaller entry point
├── data/
│   ├── agents.json
│   ├── maps.json
│   ├── rules.json           # management, finance, staff, board, lifecycle rules
│   ├── tuning.json          # match simulation balance constants
│   ├── agent_matchups.json  # counters and synergies
│   ├── weapons.json         # 18 weapons, 6 classes
│   ├── shields.json
│   ├── players.json         # generated (seeded, 360 players)
│   ├── teams.json           # generated (seeded, 48 teams)
│   ├── tournaments.json     # ZPC circuit and calendar
│   ├── events.json          # random events
│   ├── sponsors.json        # 35 brands across tiers D-S
│   └── names/pools.json     # name pools for generation
├── src/tacsim/
│   ├── core/                # seeded PCG32 RNG, seed derivation, ratings, IDs
│   ├── models/              # plain dataclasses
│   ├── schema/              # Pydantic v2 models and loaders for data files
│   ├── sim/                 # round, engagement, economy, match, modifiers
│   ├── management/          # finance, contracts, scouting, development, staff, board
│   ├── competition/         # ZPC circuit, brackets, progress, Circuit Points
│   ├── ai/                  # match AI, head coach, roster AI, series runner
│   ├── events/              # random event engine and inbox texts
│   ├── worldgen/            # seeded generation of teams, players, and staff
│   ├── analysis/            # balance metrics and parallel balance runner
│   ├── career/              # day-by-day/weekly career loop, guide, inbox, persistence
│   ├── ui/                  # Textual app (13 hub pages + start, series, job offers)
│   └── save/                # serialization, versioning, migrations
├── tests/
│   ├── unit/
│   ├── integration/
│   └── regression/          # seed-based golden outputs
├── tools/
│   ├── validate_data.py
│   ├── export_schemas.py
│   ├── generate_world.py    # teams.json + players.json
│   ├── sim_match.py
│   ├── balance_sim.py
│   ├── career_sim.py
│   ├── playtest.py
│   ├── ip_check.py
│   ├── licenses.py
│   └── build_release.py
└── docs/
    ├── GDD.md
    ├── formulas.md
    ├── competition.md
    ├── management.md
    ├── decisions.md
    ├── legal.md
    ├── playtest.md
    └── schemas/             # exported JSON Schemas
```

---

## Getting Started

**Players:** download the zip for your system from the GitHub Releases page
(`zpc-manager-<version>-windows-x86_64.zip`, `...-linux-x86_64.zip`, or `...-macos-arm64.zip`),
unzip it, and run `zpc-manager` (`zpc-manager.exe` on Windows) in a terminal at least 150
columns wide. No Python needed. Saves go to your user folder (`%APPDATA%\ZPC Manager` on
Windows, `~/Library/Application Support/ZPC Manager` on macOS, `~/.local/share/zpc-manager`
on Linux). `zpc-manager --check` runs a quick self-test. The macOS build is not signed:
right-click it and choose Open the first time.

**From source:** requires [uv](https://docs.astral.sh/uv/). uv installs a matching Python automatically.

```bash
git clone <repo-url>
cd Project-Shooting-Manager-Demo

uv sync                                  # install dependencies
uv run zpc-manager                       # run the game (uv run tacsim also works)
uv run pytest -n auto                    # run tests
uv run ruff check . && uv run pyright    # lint and type check
uv run python tools/validate_data.py     # validate data files
uv run python tools/generate_world.py    # regenerate teams and players (seeded)
uv run python tools/sim_match.py --home t_0001 --away t_0013 --breakdown   # simulate a map
uv run python tools/balance_sim.py      # balance report: 20,000 maps, checks against targets
uv run python tools/career_sim.py       # 20-season career: checks the world stays stable
uv run python tools/playtest.py --seasons 3   # a scripted manager plays and checks invariants
uv run python tools/ip_check.py         # no data name matches another game's names
uv run python tools/licenses.py         # rewrite THIRD_PARTY_NOTICES.md

uv sync --group release                 # PyInstaller, for builds
uv run python tools/build_release.py    # build, self-test, and zip into dist/
```

Releases: push a tag such as `v0.1.0`; the Release workflow builds and tests the zips on
Windows, Linux, and macOS and attaches them to a GitHub Release (notes from CHANGELOG.md).

`tools/sim_match.py --count 500` gives a quick aggregate; `tools/balance_sim.py` runs the full balance report (about 20 seconds on a multi-core machine). **First milestone for a new contributor:** run the tests and the data validator, then read `docs/formulas.md`.

---

## How to Play

```bash
uv run zpc-manager
```

New careers start with letters from your assistant manager in the inbox, and every page
shows a short tip the first time you open it (switch tips off on the Guide page).

1. **Start:** pick a team from the table, set a world seed, and press *Start career* — or click *Load saved game* to resume from your user saves folder (with fallback to a legacy `saves/career.json` checkout save).
2. **Hub (day-by-day):** press `Space` to continue day by day until new mail or a match day (`N` advances 1 day, `M` advances to your next match), `Ctrl+S` to save, `Q`/`E` or `1`-`9` and `0` to switch pages, `[` and `]` to switch tabs/lists/months, `Esc` to go back, `?` to view every shortcut, and `Ctrl+Q` to quit. The 13 pages are:
   - **Home:** this week at a glance: next match, recent results, regional standings, a to-do list, club money, squad condition, the next two weeks, and the latest news.
   - **Inbox:** messages from your staff, the board, and the league, in a mail-client layout: folders, message list, reading pane.
   - **Schedule:** a month calendar with every day: events, match days and results, transfer windows, wage days, and season dates. A season is a calendar year (week 1 starts on 1 January); `[` and `]` change the month.
   - **Club:** your board's confidence and season goals (live ✓ / ✗) and the profile of any club (standing, trophies, best players, staff, sponsors, playstyle, recent series) and its squad. Pick a club in the selector, or press Enter on a team in Competitions.
   - **Squad:** choose your five starters (*Start / bench*) and promote academy players.
   - **Training:** each player's plan: attributes to work on and the practice / rest / stream split bar; presets for the whole squad.
   - **Development:** your coaches' monthly report: every player's change in control, judgment, and mental attributes since last month, with each coach's notes.
   - **Staff:** your head coach, coaches, analyst, and scouts (ten skills each, 0 to 100); change roles, release, or hire from the staff market.
   - **Transfers:** free agents, prospects, and players at other teams (in your region or abroad). Ratings of players you have not scouted are ranges 10 points wide (±5); *Send scout* narrows them. You can sign, sign to the academy, or bid, yourself or with *Scout negotiates* (a good negotiator gets a lower price, a weak one pays more or the talks collapse).
   - **Contracts:** renew or release your players.
   - **Finances:** overview ledger, finance director notes, interactive budget split bar (wages / transfers / academy), active sponsors & shoot offers, and brand market to ask for sponsorships.
   - **Competitions:** regional and international brackets, standings, and Circuit Points for every region.
   - **Guide:** full assistant manager handbook, keyboard shortcuts table, and toggle for first-visit page tips.
3. **Matches:** when your team has a series, the match screen opens. First comes your analyst's report on the opponent (none without an analyst), then the veto, then the side choice when it is yours. Press *Delegate to head coach* (`D`) at any time to let your head coach make every choice; their picks are shown one by one. Shortcuts on match day: `Space` advances round/half/veto, `H` plays a half, `End`/`X` simulates to map end, `T` calls a tactical timeout, `O` re-prints the opponent report, and `M` toggles per-round / per-half mode. Each map can be played in two ways, switchable before any round:
   - **Per round:** before every round, choose the buy, the attack plan or defense setup, and whether to use ultimates. Buys and ultimates left on *Standard* follow the standard economy rules; nothing is decided by the AI.
   - **Per half:** set a half plan (plan, setup, buy policy, ultimate policy), then press *Play half*.
   - *Simulate to the end of the map* finishes the map with the current half plan.

## Data Schemas

Field names are `snake_case`. IDs are prefixed strings.

### Player (`data/players.json`)

```json
{
  "id": "p_0001",
  "handle": "Sorrel",
  "name": "Sorrel Vanterra",
  "age": 21,
  "nationality": "VN",
  "region": "EA",
  "primary_role": "vanguard",
  "secondary_role": "seeker",
  "attributes": {
    "aim": 15.6,
    "reflexes": 16.05,
    "game_sense": 14.2,
    "positioning": 13.75,
    "utility": 12.8,
    "clutch": 15.0,
    "communication": 13.15,
    "mentality": 14.0,
    "consistency": 12.4
  },
  "hidden": {
    "potential": 17.5,
    "injury_proneness": 6.0,
    "professionalism": 14.4,
    "ambition": 16.0,
    "loyalty": 9.0
  },
  "agent_pool": [
    { "agent_id": "a_ember", "mastery": 16.4 },
    { "agent_id": "a_kestrel", "mastery": 13.6 }
  ],
  "traits": ["entry_fragger"],
  "contract": {
    "team_id": "t_0003",
    "wage": 4000,
    "start": "2026-01-01",
    "end": "2027-12-31",
    "release_clause": 120000
  }
}
```

### Agent (`data/agents.json`)

```json
{
  "id": "a_ember",
  "name": "Ember",
  "role": "vanguard",
  "abilities": [
    {
      "id": "scorch_wall",
      "type": "basic",
      "phase": "execute",
      "target": "enemy",
      "effects": [{ "stat": "info", "op": "add", "value": -0.2 }],
      "cost": 200,
      "max_charges": 2
    },
    {
      "id": "flare_dash",
      "type": "signature",
      "phase": "engagement",
      "target": "self",
      "effects": [{ "stat": "first_contact_edge", "op": "add", "value": 0.25 }],
      "free_charges_per_round": 1
    },
    {
      "id": "inferno_rush",
      "type": "ultimate",
      "phase": "execute",
      "target": "team",
      "effects": [
        { "stat": "execute_edge", "op": "add", "value": 0.40 },
        { "stat": "duel_edge", "op": "add", "value": 0.10 }
      ],
      "ult_points": 7
    }
  ]
}
```

### Map (`data/maps.json`)

```json
{
  "id": "m_glassmere",
  "name": "Glassmere",
  "sites": 2,
  "attacker_bias": 0.49,
  "tags": ["open", "long_range"],
  "role_affinity": { "vanguard": 0.05, "warden": 0.10, "seeker": 0.00, "anchor": -0.05 },
  "site_profiles": [
    { "id": "A", "openness": 0.7, "retake_difficulty": 0.55 },
    { "id": "B", "openness": 0.4, "retake_difficulty": 0.65 }
  ]
}
```

### Team (`data/teams.json`)

```json
{
  "id": "t_0003",
  "name": "Nightfall Collective",
  "tag": "NFC",
  "region": "EA",
  "reputation": 62,
  "budget": 850000,
  "roster": ["p_0001", "p_0002", "p_0003", "p_0004", "p_0005"],
  "bench": ["p_0006"],
  "playstyle": { "aggression": 0.6, "tempo": 0.7, "utility_reliance": 0.5 }
}
```

### Save file

```json
{
  "format": "tacsim-save",
  "version": 4,
  "seed": 123456789,
  "manager_team_id": "t_0003",
  "day": 0,
  "world": { "season": 2027, "week": 7, "teams": [], "players": [] },
  "circuit": {},
  "finance": {},
  "staff": {},
  "board": {},
  "inbox": []
}
```

Every schema change bumps the save `version` and adds a migration.

---

## Sample Match Log

```
=== Nightfall Collective vs Ironwood Syndicate | Map: Glassmere ===
Round 1 | NFC attack | Pistol round: 800 vs 800
  0:12  Sorrel (Ember) wins the opening duel against Torv (Keystone). 5v4.
  0:31  NFC execute on A with Tallow smoke cover.
  0:44  Beacon activated (+300 each). 45 s timer. 4v3.
  1:18  Ironwood retake fails. Beacon completes. NFC win.   Score: 1-0
Round 2 | NFC attack | Buys: half vs eco
  ...
Half-time: NFC 7 - 5 IWS. Sides swap.
...
Final: NFC 13 - 10 IWS
MVP: Sorrel (Ember) | 22 kills, 15 deaths, 9 assists | Rating 1.34
```

---

## Roadmap

| Milestone | Goal | Key deliverables |
|---|---|---|
| M0 Foundations | Project setup | Tech stack chosen, repo, CI, GDD v0.1, schemas |
| M1 Data | World content | Fake player generator, 10 agents, 3 maps, validation tool |
| M2 Engine | Playable match | Round engine, economy, tactics, 13-round matches, overtime, headless runner |
| M3 Balance | Fair simulation | Mass simulation tool, win-rate dashboards, tuning pass |
| M4 Management | Manager layer | Roster, contracts, finance, scouting, transfers, training |
| M5 Season | Full season | Opening and Shot splits for 4 regions, standings, Circuit Points, save/load, AI teams |
| M6 UI polish | Playable MVP | Menus, tables, commentary, reports, tutorial |
| M7 Expansion | Global scope | ZPC Premiere I/II, ZPC Sovereign, travel, sponsors, events, staff |
| M8 Release prep | Shareable build | Rename to ZPC Manager, guide, playtest bot, packaged builds, name and license checks |

**Post-MVP ideas**: tier 2 with promotion/relegation, academy matches, AI difficulty scaling, meta-game patch system, modding support, localization, graphical UI.

---

## IP and Legal

- No names, logos, characters, agents, abilities, maps, weapons, locations, or story content from Valorant or any Riot Games product are used.
- The same applies to every other existing game and franchise (for example, hero shooters and battle royales): no agent, map, or player handle may reuse a known character's name.
- All names are original. Do not create names by lightly altering existing ones.
- Match rules, timers, and economy numbers intentionally follow Valorant's competitive ruleset. Rules and numbers are game mechanics, not protected expression; names, kits, maps, weapon names, art, and lore stay original.
- Ability effects are original and expressed as abstract modifiers.
- General genre conventions (5v5 teams, round-based economy, hero-style agents with abilities) are not owned by any single title, but copying specific designs is avoided.
- `tools/ip_check.py` compares every name in the data with names from well-known shooter and hero games (stored as hashes); `THIRD_PARTY_NOTICES.md` lists every shipped library and its license. See `docs/legal.md` for the M8 review.
- If you plan to sell or monetize, read the publisher's guidelines for fan-created content and get proper legal advice. This README is not legal advice.

---

## Contributing

1. Read `CLAUDE.md` and `docs/GDD.md`.
2. Open an issue before large changes.
3. Keep logic and UI separate (see architecture rules in `CLAUDE.md`).
4. Add or update tests for every behavior change.
5. After any balance-affecting change, run the headless simulation and include the results in your pull request.
6. Use original names for all new content.

---

## License

This project is licensed under the [MIT License](LICENSE). It covers the code and the data content in this repository.

---

## Glossary

| Term | Meaning |
|---|---|
| Agent | A playable character with a unique ability kit |
| Beacon | The attacker objective that is activated on a site (placeholder for the genre's bomb-style objective) |
| Engagement | A single duel or fight inside a round |
| Execute | The attackers' coordinated push onto a site |
| Form | A short-term performance modifier |
| Buy strategy | Team-level buy decision for a round: eco, half, force, full |
| Disarm | Defenders neutralizing an active Beacon (7 s, checkpoint at 3.5 s) |
| Signature | The agent skill that gets 1 free charge every round |
| Retake | Defenders' attempt to recover a site after the Beacon is activated |
| Scrip | In-round currency |
| Veto | The pick/ban phase before a match |
| ZPC | Zenith Pro Circuit, the tier-1 professional circuit |
| Opening, Shot 1, Shot 2 | The three regional splits of a ZPC year |
| ZPC Premiere | International event after Opening (I) and after Shot 1 (II) |
| ZPC Sovereign | The year-end world championship, the highest event |
| Circuit Points (CP) | Points earned by placement across the year; used for seeding and Sovereign slots |
