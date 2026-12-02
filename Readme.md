# Valosim (working title)

A **text-based esports management simulation**. You are the manager of a professional team in a fictional 5v5 tactical shooter scene: scout and sign players, balance the books, pick agents and tactics, enter regional circuits and a world championship, and build a dynasty.

Inspired by the management genre (Football Manager, Esport Manager, Teamfight Manager) with one distinctive twist: a **hero-agent system** where every agent has a unique kit that changes how rounds play out.

> **Disclaimer.** This is an independent fan-inspired project. It is not affiliated with, endorsed by, or sponsored by Riot Games or any other company. All players, teams, agents, abilities, maps, regions, and lore in this game are original fictional creations. See [IP and Legal](#ip-and-legal).

> **Naming note.** "Valosim" is a placeholder. It echoes a trademarked name, so rename the project before any public release.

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
9. [Data Schemas](#data-schemas)
10. [Sample Match Log](#sample-match-log)
11. [Roadmap](#roadmap)
12. [IP and Legal](#ip-and-legal)
13. [Contributing](#contributing)
14. [License](#license)
15. [Glossary](#glossary)

---

## Overview

| Item | Detail |
|---|---|
| Genre | Management simulation, text-based |
| Perspective | Team manager (no direct control in matches) |
| Players per team | 5 starters plus bench |
| Match format | First to 13 rounds, side swap after round 12, overtime on 12-12 |
| Scope of v0.1 (MVP) | 1 region, 8 to 12 teams, about 10 agents, 3 to 4 maps, 1 full season |
| Language (v0.1) | English only |
| Status | Design and prototype phase |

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
- Manage training focus per week
- Handle player morale, form, and personalities

**Players and agents**
- Detailed player attributes (aim, game sense, positioning, utility usage, clutch, communication, mentality, and more)
- Player potential, age curves, traits, and role preferences
- Agent pools per player with mastery levels
- Agents with 3 basic abilities and 1 ultimate, grouped into 4 roles

**Matches**
- Round-by-round simulation with economy, buy decisions, tactics, and engagement resolution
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
- Regional circuit with league stage and playoffs
- Qualifiers and a world championship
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

**Loadout tiers** (used by the economy model): `eco`, `half`, `force`, `full`.

**Objective**: attackers carry a **Beacon** and activate it at a site; defenders try to disrupt it. A round ends by elimination or by Beacon resolution.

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

**Time model.** The game advances in **weekly turns**. A season is a fixed number of weeks.

| Phase | Weeks (example) | What happens |
|---|---|---|
| Pre-season | 1 to 4 | Transfer window open, training, sponsor deals |
| Regional league | 5 to 16 | Weekly matches, mid-season transfer window |
| Regional playoffs | 17 to 19 | Single or double elimination |
| Qualifiers | 20 to 22 | Top teams earn world slots |
| World championship | 23 to 26 | Group stage and playoffs |
| Off-season | 27 to 30 | Contracts expire, retirements, youth intake, awards |

Week counts are tunable in `data/tournaments.json`.

---

## Game Systems

### Players

Each player has:

| Group | Fields |
|---|---|
| Identity | id, handle, real name, age, nationality, region |
| Role | primary role, secondary role, role flexibility |
| Core attributes (1 to 100) | aim, reflexes, game_sense, positioning, utility, clutch, communication, mentality, consistency |
| Hidden | potential, injury_proneness, professionalism, ambition, loyalty |
| Dynamic | form (short term), morale, fatigue, confidence |
| Agent pool | list of `{agent_id, mastery}` with mastery 1 to 100 |
| Contract | wage, start, end, release clause, bonuses, squad status |
| Traits | tags such as `entry_fragger`, `clutch_master`, `tilt_prone`, `leader` |

**Development.** Attributes grow with age and training until a peak window (about 22 to 26) and decline slowly after. Potential caps long-term growth. Mentality and consistency affect how much form fluctuates.

### Agents and Abilities

Agents are grouped into four **roles**. These names are original; the functions are common genre archetypes.

| Role | Purpose | Typical strengths |
|---|---|---|
| Vanguard | Create space and take first contact | Entry success, trade potential |
| Warden | Control areas and deny vision | Site take, post-plant control |
| Seeker | Gather information and enable teammates | Info advantage, retake support |
| Anchor | Hold sites and punish pushes | Defense hold, late-round clutch |

**Ability structure.** Every agent has 3 basic abilities and 1 ultimate. Abilities are modeled as **modifiers** applied to the simulation, not spatial effects.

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
| Pathfinder | Seeker | Teammate buff after a successful scan |
| Bastion | Anchor | Strengthens a single site hold |
| Warden's Eye | Anchor | Early warning that blunts rushes |
| Redoubt | Anchor | Delays enemy Beacon activation |

**Counters and synergies.** A matrix in `data/agent_matchups.json` gives pairwise modifiers (for example, an agent that punishes area denial) and composition synergies (for example, two Wardens on one site).

### Maps

Each map has:

| Field | Description |
|---|---|
| id, name | Original fictional name |
| sites | Number of Beacon sites (2 or 3) |
| attacker_bias | Baseline attacker win share (about 0.47 to 0.53) |
| role_affinity | Per-role modifier on this map |
| agent_affinity | Per-agent modifier on this map |
| site_profiles | Per-site attributes: openness, chokes, retake difficulty |
| tags | `tight`, `open`, `vertical`, `long_range` |

Players can have **map mastery** that adds a bonus on maps they have practiced.

### Match Simulation

**Match flow**

1. **Pre-match**: scouting report, veto (ban, pick, side choice), agent selection.
2. **Rounds**: each round runs the state machine below.
3. **Half-time**: side swap, tactical adjustments.
4. **Overtime**: starts on 12-12, play in pairs of rounds until one side leads by 2.
5. **Post-match**: result, player ratings, report, morale and finance updates.

**Round state machine**

```
BUY_PHASE -> TACTIC_SELECT -> OPENING_CONTACT -> MID_ROUND -> OBJECTIVE -> RESOLUTION
```

- **BUY_PHASE**: each team decides a loadout tier from scrip and the round situation.
- **TACTIC_SELECT**: attackers choose a plan (`rush`, `default`, `split`, `slow`, `fake`); defenders choose a setup (`stack`, `balanced`, `aggressive`, `retake`).
- **OPENING_CONTACT**: first engagement sets numerical advantage.
- **MID_ROUND**: a series of engagements until the Beacon is activated or one side is eliminated.
- **OBJECTIVE**: activation, post-plant, retake.
- **RESOLUTION**: winner, kills, economy update, ultimate points update.

**Engagement resolution (sketch)**

For two players A and B in an engagement:

```
score(P) = w_aim * aim + w_react * reflexes + w_pos * positioning
         + w_sense * game_sense + w_agent * agent_effect
         + w_loadout * loadout_value + w_form * form
         + map_modifier + matchup_modifier

P(A wins) = 1 / (1 + exp(-k * (score(A) - score(B))))
```

All weights (`w_*`) and `k` are tunable constants in `data/tuning.json`. Randomness comes from a seeded RNG passed into the simulation.

**Economy model (tunable placeholders)**

| Event | Scrip |
|---|---|
| Round win | 3000 |
| Round loss | 1900, plus loss bonus up to +1500 for consecutive losses |
| Kill | 200 |
| Beacon activation (attacker) | 300 |

Loadout tiers have costs and strength values in `data/loadouts.json`.

**Outputs of a match**: final score, per-round log, per-player stats (kills, deaths, assists, impact), rating, MVP, and a short narrative summary.

### Team Finance

**Income**: league payouts, prize money, sponsors (base plus performance clauses), merchandise, transfer fees.
**Expenses**: player wages, staff wages, facilities, travel, transfer fees, buyouts.

Rules:
- Budget is reviewed monthly; running a deficit lowers board confidence.
- Sponsors have conditions (reputation threshold, results targets) and can be lost.
- Sustained bankruptcy ends the career.

### Scouting and Transfers

- **Scouting** reveals attributes as ranges that narrow with more scouting time. Hidden attributes (potential, personality) take longer to uncover.
- **Transfer market**: free agents, listed players, and contract buyouts. Offers consider wage, role in the team, team reputation, and player ambition.
- **Contracts**: wage, length, bonuses, release clause, playing-time promises.
- **Windows**: open in pre-season and mid-season, plus a limited emergency window.

### Training, Form, and Morale

- **Training focus** (weekly): mechanics, tactics, agent mastery, map practice, teamwork, rest.
- **Form** moves with recent results and individual performance.
- **Morale** responds to playing time, wages, team results, and team chemistry.
- **Chemistry** grows with time together and shared practice, and affects communication-based bonuses.
- **Fatigue** builds with heavy training and congested schedules; high fatigue increases injury risk and reduces performance.

### Tournaments

| Tournament | Format (default) |
|---|---|
| Regional League | Round-robin, best of 1 or 3 |
| Regional Playoffs | Double elimination, best of 3, final best of 5 |
| Qualifiers | Seeded bracket by league standing |
| World Championship | Group stage, then single elimination playoffs |

Entry requirements, prize pools, ranking points, and schedules are data-driven. Registration is a manager action with a deadline and an entry fee.

### AI Teams

AI-managed teams:
- Hold budgets and make signing and selling decisions by simple utility scoring
- Choose tactics and agent compositions by role balance and map affinity
- React to the meta: if an agent is dominant, AI teams adopt it with some delay
- Are difficulty-scaled (more accurate scouting and better negotiation on higher difficulties)

### Random Events

Examples: injuries, visa delays, burnout, locker-room conflict, sponsor offers, viral clips, rival poaching attempts. Events are defined in `data/events.json` with conditions, weights, and effects.

---

## Tech Stack

**Not finalized.** Pick one option below and record the decision in `CLAUDE.md`.

| Option | Pros | Cons |
|---|---|---|
| Python + Rich/Textual | Fast prototyping, great data tooling for balance analysis | Distribution requires packaging |
| TypeScript + Node (CLI) or React (web) | Easy sharing via browser, strong typing | More setup |
| Rust | Fast mass simulation, strong typing | Slower to prototype |
| Godot (GDScript/C#) | Easy path to a graphical UI later | Overkill for pure text |

Common to all options:
- Data in JSON (CSV for bulk tables)
- Git for version control
- A spreadsheet for balance analysis
- Seeded RNG and a test framework from day one

---

## Project Structure

```
valosim/
├── README.md
├── CLAUDE.md
├── LICENSE
├── data/
│   ├── agents.json
│   ├── agent_matchups.json
│   ├── maps.json
│   ├── loadouts.json
│   ├── players.json
│   ├── teams.json
│   ├── tournaments.json
│   ├── events.json
│   ├── sponsors.json
│   ├── names/               # name pools for generation
│   └── tuning.json          # all balance constants
├── src/
│   ├── core/                # seeded RNG, config, IDs, time/calendar
│   ├── models/              # Player, Team, Agent, Map, Contract, Tournament
│   ├── sim/                 # round, engagement, economy, match, veto
│   ├── management/          # finance, transfers, scouting, training, morale
│   ├── competition/         # leagues, brackets, rankings
│   ├── ai/                  # AI team decisions
│   ├── events/              # random event engine
│   ├── ui/                  # text interface, menus, tables, commentary
│   └── save/                # serialization, versioning, migrations
├── tests/
│   ├── unit/
│   ├── integration/
│   └── regression/          # seed-based golden outputs
├── tools/
│   ├── generate_players.*   # fake player generator
│   ├── balance_sim.*        # headless mass match simulation
│   └── validate_data.*      # schema validation for data/
└── docs/
    ├── GDD.md               # game design document
    ├── formulas.md          # math behind simulation
    └── decisions.md         # decision log
```

---

## Getting Started

> Fill this section in once the tech stack is chosen.

```bash
git clone <repo-url>
cd valosim

# install dependencies
# <TBD>

# run the game
# <TBD>

# run tests
# <TBD>

# run a headless balance simulation (10,000 matches)
# <TBD>

# validate data files
# <TBD>
```

**First milestone for a new contributor:** run the balance simulation and confirm that win rates across agents and maps fall in the target bands described in `CLAUDE.md`.

---

## Data Schemas

Field names are `snake_case`. IDs are prefixed strings.

### Player (`data/players.json`)

```json
{
  "id": "p_0001",
  "handle": "Kael",
  "name": "Kael Vanterra",
  "age": 21,
  "nationality": "VN",
  "region": "EA",
  "primary_role": "vanguard",
  "secondary_role": "seeker",
  "attributes": {
    "aim": 78,
    "reflexes": 80,
    "game_sense": 71,
    "positioning": 69,
    "utility": 64,
    "clutch": 75,
    "communication": 66,
    "mentality": 70,
    "consistency": 62
  },
  "hidden": {
    "potential": 85,
    "injury_proneness": 30,
    "professionalism": 72,
    "ambition": 80,
    "loyalty": 45
  },
  "agent_pool": [
    { "agent_id": "a_ember", "mastery": 82 },
    { "agent_id": "a_kestrel", "mastery": 68 }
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
      "id": "flare_dash",
      "type": "basic",
      "phase": "engagement",
      "target": "self",
      "effects": [{ "stat": "first_contact_win", "op": "add", "value": 0.06 }],
      "cost": 200,
      "charges": 1
    },
    {
      "id": "scorch_wall",
      "type": "basic",
      "phase": "execute",
      "target": "enemy",
      "effects": [{ "stat": "enemy_info", "op": "add", "value": -0.04 }],
      "cost": 200,
      "charges": 1
    },
    {
      "id": "heat_surge",
      "type": "basic",
      "phase": "engagement",
      "target": "team",
      "effects": [{ "stat": "trade_win", "op": "add", "value": 0.03 }],
      "cost": 100,
      "charges": 2
    },
    {
      "id": "inferno_rush",
      "type": "ultimate",
      "phase": "execute",
      "target": "team",
      "effects": [{ "stat": "round_win", "op": "add", "value": 0.10 }],
      "ult_points": 7
    }
  ]
}
```

### Map (`data/maps.json`)

```json
{
  "id": "m_glasshaven",
  "name": "Glasshaven",
  "sites": 2,
  "attacker_bias": 0.49,
  "tags": ["open", "long_range"],
  "role_affinity": { "vanguard": 0.01, "warden": 0.02, "seeker": 0.00, "anchor": -0.01 },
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
  "version": 1,
  "seed": 123456789,
  "week": 7,
  "player_team_id": "t_0003",
  "world": { "teams": [], "players": [], "tournaments": [] },
  "history": { "matches": [], "transfers": [], "finance": [] }
}
```

Every schema change bumps the save `version` and adds a migration.

---

## Sample Match Log

```
=== Nightfall Collective vs Ironwood Syndicate | Map: Glasshaven ===
Round 1 | NFC attack | Loadouts: eco vs eco
  0:12  Kael (Ember) wins the opening duel against Brann (Bastion). 5v4.
  0:31  NFC execute on A with Tallow smoke cover.
  0:44  Beacon activated. Post-play: 4v3.
  1:18  Ironwood retake fails. NFC win.            Score: 1-0
Round 2 | NFC attack | Loadouts: full vs eco
  ...
Half-time: NFC 7 - 5 IWS. Sides swap.
...
Final: NFC 13 - 10 IWS
MVP: Kael (Ember) | 22 kills, 15 deaths, 9 assists | Rating 1.34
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
| M5 Season | Full season | Regional league, playoffs, standings, save/load, AI teams |
| M6 UI polish | Playable MVP | Menus, tables, commentary, reports, tutorial |
| M7 Expansion | Global scope | Qualifiers, world championship, sponsors, events, staff |
| M8 Release prep | Shareable build | Rename, playtests, packaging, legal review |

**Post-MVP ideas**: coaching staff, academy/youth team, meta-game patch system, modding support, localization, graphical UI.

---

## IP and Legal

- No names, logos, characters, agents, abilities, maps, weapons, locations, or story content from Valorant or any Riot Games product are used.
- All names are original. Do not create names by lightly altering existing ones.
- Ability effects are original and expressed as abstract modifiers.
- General genre conventions (5v5 teams, round-based economy, hero-style agents with abilities) are not owned by any single title, but copying specific designs is avoided.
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

Not yet chosen. Suggested: MIT for code and CC BY 4.0 for data content. Update when decided.

---

## Glossary

| Term | Meaning |
|---|---|
| Agent | A playable character with a unique ability kit |
| Beacon | The attacker objective that is activated on a site (placeholder for the genre's bomb-style objective) |
| Engagement | A single duel or fight inside a round |
| Execute | The attackers' coordinated push onto a site |
| Form | A short-term performance modifier |
| Loadout tier | The quality of equipment bought in a round: eco, half, force, full |
| Retake | Defenders' attempt to recover a site after the Beacon is activated |
| Scrip | In-round currency |
| Veto | The pick/ban phase before a match |
