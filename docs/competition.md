# Competition Structure (v0.1)

This is the source of truth for the yearly competitive circuit. `README.md` only summarizes it. All formats, slots, weeks, and prize values belong in `data/tournaments.json`, not in code.

---

## 1. The circuit: ZPC (Zenith Pro Circuit)

**ZPC** is the in-game name of the top-tier professional circuit, and its three letters are the brand used on every event. The structure deliberately follows the shape of a modern tier-1 tactical-shooter year:

- three regional splits per year,
- an international event after each split,
- one world-championship event at the end of the year.

Every name is original.

**Scope for v0.1**
- **Tier 1 only.** There is no tier 2, no promotion, and no relegation.
- **4 regions with 12 teams each, 48 teams in total.** The regions are NR, EA, SS, and WF (see `README.md`, "The Fictional World").
- **Fixed membership.** The 12 teams of each region are fixed for the year. Changes between years are a post-v0.1 feature.

**Yearly structure**

| # | Event | Type | Who plays |
|---|---|---|---|
| 1 | ZPC Opening | Regional split | 12 teams per region |
| 2 | ZPC Premiere I | International | 8 teams (2 per region) |
| 3 | ZPC Shot 1 | Regional split | 12 teams per region |
| 4 | ZPC Premiere II | International | 12 teams (3 per region) |
| 5 | ZPC Shot 2 | Regional split | 12 teams per region |
| 6 | **ZPC Sovereign** | World championship | 16 teams (4 per region) |

**ZPC Sovereign** is the highest event of the year. Its trophy and title ("Sovereign of the Circuit") are the main career goal for the manager.

---

## 2. Calendar (52 weekly turns)

Week 1 is the first week of January. A turn is one week. A week may contain several match days, especially at international events. The manager sets the lineup, veto plan, and tactics before each match day.

| Weeks | Approx. dates | Phase | Notes |
|---|---|---|---|
| 1-2 | early Jan | Pre-season | Bootcamp, sponsor deals; **roster lock** for Opening at the end of week 2 |
| 3-7 | mid Jan - mid Feb | **ZPC Opening** | Regional double elimination |
| 8 | late Feb | Travel / bootcamp | Rest or training; travel fatigue applies |
| 9-10 | late Feb - early Mar | **ZPC Premiere I** | International, 8 teams |
| 11 | mid Mar | Mid-season window 1 | Transfers allowed; short rest |
| 12-16 | mid Mar - mid Apr | **ZPC Shot 1**: group stage | 2 groups of 6, round robin |
| 17-19 | late Apr - mid May | **ZPC Shot 1**: playoffs | 8 teams, double elimination |
| 20-21 | late May | Travel / bootcamp | |
| 22-24 | June | **ZPC Premiere II** | International, 12 teams |
| 25-26 | late Jun - early Jul | Mid-season window 2 | Transfers allowed; **roster lock** for Shot 2 and Sovereign at the end of week 26 |
| 27-31 | July - early Aug | **ZPC Shot 2**: group stage | 2 groups of 6, round robin |
| 32-34 | mid Aug - early Sep | **ZPC Shot 2**: playoffs | 8 teams, double elimination; decides Sovereign slots |
| 35-36 | mid Sep | Travel / bootcamp | |
| 37-40 | late Sep - mid Oct | **ZPC Sovereign** | World championship, 16 teams |
| 41-43 | late Oct - early Nov | Season close | Awards, contract expiries, retirements, board review |
| 44-52 | Nov - Dec | Off-season | Main transfer window, youth intake, new sponsor year |

**Why this layout**
- Competitive weeks: Opening 5, Shot 1 8, Shot 2 8, and three international events with 9 weeks in total. That leaves about 22 weeks of breaks, windows, and off-season. This rhythm (split → international → break) matches a real tier-1 year and gives the management layer room to work: transfers, training blocks, and recovering from fatigue.
- Every international event has 1 or 2 travel weeks before it. These create a clear trade-off between bootcamp training (better form) and rest (lower fatigue).
- The last roster lock (week 26) comes before Shot 2, so the team that earns a Sovereign slot is the team that plays it.

---

## 3. Formats

All matches are best of 3 unless stated otherwise. Map veto follows `docs/formulas.md` section 2.

### 3.1 ZPC Opening (regional, weeks 3-7)

- **Format:** 12-team double elimination.
- **Seeding:**
  - Year 1 seeds come from team reputation.
  - From year 2 on, the top 4 seeds (by previous-year Circuit Points) get a bye into upper-bracket round 2.
- **Match lengths:**
  - Upper final, lower final, and grand final are best of 5.
  - Lower bracket rounds 1 and 2 are best of 3. A best of 1 is a tuning option for these rounds.
- **Qualification:** the top 2 teams qualify for **ZPC Premiere I**.

### 3.2 ZPC Premiere I (international, weeks 9-10)

- **Teams:** 8, 2 per region.
- **Format:** 8-team double elimination. Regional champions are seeded in the upper bracket away from each other, and teams from the same region cannot meet in round 1.
- **Match lengths:** the grand final is best of 5.

### 3.3 ZPC Shot 1 and ZPC Shot 2 (regional)

**Group stage** (5 weeks)
- 2 groups of 6. Groups are drawn by snake seeding from Circuit Points.
- Single round robin: 5 matches per team, 1 per week.
- Standings, in order: match wins, then map difference, then round difference, then head-to-head.

**Playoffs** (3 weeks)
- The top 4 of each group (8 teams) play double elimination.
- Group winners start in the upper bracket against the other group's 4th place.
- The upper final, lower final, and grand final are best of 5.

**Qualification**
- **Shot 1:** the top 3 qualify for **ZPC Premiere II**.
- **Shot 2:** decides 2 Sovereign slots directly (see section 4).

### 3.4 ZPC Premiere II (international, weeks 22-24)

- **Teams:** 12, 3 per region.
- **Swiss stage** (week 22):
  - The 8 teams that placed 2nd and 3rd in their region play best of 3.
  - A team advances at 2 wins and is eliminated at 2 losses.
  - 4 teams advance.
- **Playoffs** (weeks 23-24):
  - The 4 regional champions are joined by the 4 Swiss qualifiers.
  - 8-team double elimination; the grand final is best of 5.

### 3.5 ZPC Sovereign (world championship, weeks 37-40)

- **Teams:** 16, 4 per region.
- **Group stage** (weeks 37-38):
  - 4 groups of 4, each played as a GSL bracket (double elimination inside the group, best of 3).
  - The top 2 of each group advance.
  - Each group has at most 1 team per region where possible.
- **Playoffs** (weeks 39-40):
  - 8-team double elimination.
  - Group winners start in the upper bracket against another group's runner-up.
  - The upper final, lower final, and grand final are best of 5.

---

## 4. Circuit Points and Sovereign qualification

Teams earn **Circuit Points (CP)** across the year. CP is used to seed later events and to award the last Sovereign slots.

| Placement | Opening | Shot 1 / Shot 2 | Premiere I / II |
|---|---|---|---|
| 1st | 3 | 4 | 4 |
| 2nd | 2 | 3 | 3 |
| 3rd | 1 | 2 | 2 |
| 4th | 1 | 1 | 1 |
| Attended (any placement) | 0 | 0 | 1 |

All values are placeholders *(tune)* in `data/tournaments.json`.

**Sovereign slots per region (4)**
1. Shot 2 champion
2. Shot 2 runner-up
3. and 4. The 2 teams with the most CP among the remaining teams in the region

**CP tie-breakers**, in order: better Shot 2 placement, better Shot 1 placement, then a seeded draw.

---

## 5. Money and management hooks

**Prize pools.** Each event pays out by placement. Values are placeholders in `data/tournaments.json`. The scale grows with the event: Opening < Shot < Premiere < Sovereign.

**League stipend.** Each tier-1 team receives a fixed yearly stipend, paid monthly, as base income.

**Travel.** Every international event adds a fatigue cost and a jet-lag form penalty for teams traveling across regions. A travel and bootcamp week can be spent on:
- **rest:** lower fatigue,
- **bootcamp:** better form and chemistry, but more fatigue and a funds cost.

**Reputation.** International results raise or lower reputation much more than regional results. Reputation affects sponsors and the players a team can recruit.

**Transfer windows**
- Off-season: weeks 44-52 and 1-2.
- Mid-season window 1: week 11.
- Mid-season window 2: weeks 25-26.
- Outside these windows, only emergency signings are allowed (rules in the GDD).

---

## 6. Implementation notes (M5)

**Stages are generators.** Every format in `tacsim.competition.formats` yields one bracket round at a time and receives that round's outcomes. A stage therefore runs across several weekly turns. An event in progress is saved as its seeding plus the outcomes played so far, and loading replays them.

**Scheduling.**
- When an event starts, each bracket estimates how many rounds it needs, by a dry run where favorites win.
- Each event week plays `ceil(remaining rounds / remaining weeks)` rounds per bracket.
- The event's last week plays everything that is left.
- Regional events run one bracket per region. International events run a single bracket.

**Double elimination.**
- The losers of each upper round drop to the lower bracket.
- The lower bracket plays "minor" rounds among itself until its size matches the number of drop-downs, then a "major" round against them, crossed over to avoid rematches.
- With the 12-team Opening and 4 byes, the result is the standard places: 1, 2, 3, 4, 5-6, 7-8, 9-12.

**Seeding.**
- Opening seeds by the previous season's Circuit Points. In year 1 everyone has 0, so seeding falls back to reputation.
- Shot 1 and Shot 2 seed by the current Circuit Points, then reputation.
- International events seed by tier (all champions, then runners-up, ...), then Circuit Points.
- An international double-elimination stage reorders its bottom half so first-round pairs come from different regions where possible.
- When a stage has fewer teams than remain in the event, the top seeds skip it. In Premiere II, the regional champions wait for the Swiss qualifiers.

**Veto and sides.** See `formulas.md` §2. The opponent of the team that picked a map chooses the starting side. AI teams start on attack when the map's `attacker_bias` is above 0.5.

**Reputation** (`tournaments.json` → `reputation`):

| Event | Change |
|---|---|
| Regional | +4 / +2 / +1 for places 1-3; -2 for the bottom 4 places |
| International | +8 / +5 / +3 / +3 for places 1-4; +1 for every other participant |

Reputation stays within 0-100.

**AI transfers.**
- At the start of each window, every AI team may buy one clear upgrade (at least +0.80 average over its weakest starter) from a rival in its own region.
- The fee is the release clause, or 24 months' wages when there is none.
- The seller keeps its two best starters.

## 7. Invariants

- Every region has exactly 12 tier-1 teams in v0.1.
- Each event's qualification slots per region match section 1. Qualifiers are resolved before the event starts.
- A player may only play an event for the team they were registered with at the last roster lock before it.
- The same team cannot take two Sovereign slots, and a region never has more than 4.
- Every bracket terminates and produces a full placement table, which is used for CP and prize money.
- The calendar is exactly 52 weeks, and no team has overlapping matches on the same match day.
