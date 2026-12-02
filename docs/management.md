# Management Rules (v0.1, agreed for M4)

Status: **agreed** on 2026-12-02. Every number is *(tune)* and will live in `data/rules.json`, not in code.

**Scope.** v0.1 is a **multi-year career**. Contract expiry, retirement, youth intake, and development only make sense across seasons. There is no tier 2 yet (planned for a later version), so academy players develop through training and senior call-ups only.

**Sources.** The contract model takes the parts of the English Premier League and FIFA player rules that fit esports:
- the academy scholarship and first professional contract,
- pre-contract agreements in the final months of a contract,
- compensation for young players who leave,
- solidarity payments,
- squad registration with an exemption for young players.

Everything is adjusted for esports careers: they are shorter, contracts are shorter, and there is no reserve league.

---

## 1. Contract types

### 1.1 Youth contract (academy)

| Rule | Value | Football origin and adjustment |
|---|---|---|
| Age at signing | 16 or 17 | The academy scholarship starts at 16 |
| Length | 1 or 2 seasons, renewable until the season the player turns 18 | Players must turn pro at 18 to play (§1.2) |
| Wage | Fixed stipend scale by year: 1,000 / 1,300 / 1,600 funds per month | Scholarships pay a fixed allowance, not a negotiated wage |
| Bonuses and release clause | None | |
| Match eligibility | **None.** Youth players cannot play tier-1 matches | The minimum professional age is 18 (owner) |
| First professional contract right | In the last season of a youth contract, the team may offer the player's first pro contract before any other team | The academy club's right to offer the first pro deal |
| Leaving without a pro contract | The new team pays **training compensation** (§3.4) | Development compensation |
| Transfer during the contract | Allowed only by mutual agreement, for a fee of training compensation plus the remaining stipend | |

### 1.2 Professional contract

| Rule | Value | Football origin and adjustment |
|---|---|---|
| Minimum age | **18** (owner). Only pro players may play tier-1 matches | Football allows 17 |
| Length | 1 to 3 seasons | Football allows 5; esports deals are short |
| End date | Every contract ends at season close (week 41) | |
| Terms | Monthly wage, signing bonus, optional release clause, performance bonuses (title, Sovereign qualification), squad status promise (starter, rotation, backup) | |
| Pre-contract | From **week 15 of the final season** (about 6 months before expiry), any team may agree a free move that starts next season | Bosman pre-contract in the final 6 months |
| Termination | By mutual agreement only. The team pays the remaining wages, or a negotiated share of at least 50% | |
| Broken promise | If a squad status promise is not met for 8 weeks, morale drops and the player may ask to leave | |
| Wage limits | None in v0.1 (owner). Financial rules come in a later version | |

### 1.3 Free agents and prospects

- **Free agent:** a player of 18 or older with no contract.
- **Prospect:** a player of 16 or 17 with no contract.
- **When they can sign:** in a transfer window, or as an emergency signing (§3.3; free agents only).
- **Unsigned prospects:** a prospect who stays unsigned through a full off-season window gets a higher retirement chance at the next season close (§4.1).

---

## 2. Roster and registration

| Rule | Value | Origin |
|---|---|---|
| Senior roster | 5 starters plus up to 2 substitutes, all on pro contracts (7 maximum) | Squad list limit |
| Academy | Up to 6 youth contracts, **not** counted in the senior roster. The cap also stops any team from hoarding every prospect | Young players exempt from the squad limit |
| Registration | Rosters lock at the roster-lock weeks (2 and 26, see `competition.md`) | Registration deadlines |
| Import limit | **None** (owner). Esports teams pick players from any country | Football has home-grown quotas |

---

## 3. Transfers

### 3.1 Windows

- Off-season: weeks 44-52 and 1-2.
- Mid-season window 1: week 11.
- Mid-season window 2: weeks 25-26.

### 3.2 Movement limits

- **One move per window (owner).** After a player joins a team during a transfer window, they cannot join another team until that window has closed.
  - A move is any change of team: a transfer, a free signing, a pre-contract taking effect, a youth signing, or an emergency signing.
  - The off-season window counts as one window even though it spans two calendar years.
- **At most 2 teams per season.** A player can be registered for at most two teams in the same season, so a player cannot move in every window.

### 3.3 Emergency signings

- **When:** outside transfer windows, and only while the team has fewer than 5 eligible senior players (injury, visa delay).
- **Who:** free agents only.
- **Limits:** an emergency signing counts as the player's move for the next window. It also counts toward the 2-teams-per-season limit.

### 3.4 Fees and compensation

| Case | Fee |
|---|---|
| Player under contract | Negotiated fee, or the release clause if one exists and is met |
| Out-of-contract player **aged 22 or younger** moving to a new team | **Training compensation** = 20,000 × seasons spent in an academy or on a first pro contract at the former team (cap 100,000) |
| Any fee-paying transfer | **Solidarity:** 5% of the fee is shared among former teams that held the player between ages 16 and 21, in proportion to seasons held |

The football age limit for compensation is 24. Here it is 22, because esports careers peak earlier.

---

## 4. Retirement and youth intake

### 4.1 Retirement

The check runs once a year at season close (week 41), after contract expiry.

```
base chance by age:   age <= 26: 0%  | 27-28: 3%  | 29-30: 10% | 31-32: 30% | 33+: 60%
modifiers (added):    free agent at season close        +15%
                      unsigned prospect (section 1.3)    +25%
                      average core rating below 8.00     +10%
                      ambition 15.00 or higher           -5%
```

- **Contract protection:** a player under contract for the next season never retires.
- **Order:** players are checked in sorted ID order, using the stream `derive(seed, "retire", year)`.

### 4.2 Youth intake

**Count (owner):** each off-season (week 44), the game generates

```
intake = retirements_this_year + d,   d drawn uniformly from {-2, -1, 0, +1, +2}
```

**Drift guard:** if the total pool falls below 90% of its starting size, `d` is drawn from {0, +1, +2}. If it rises above 110%, `d` is drawn from {-2, -1, 0}.

**Regions:** intake is split across regions in proportion to each region's retirements (largest-remainder rounding). `d` goes to regions in a seeded random order. Each region keeps at least 12 × 6 = 72 players, the size of a full league.

**Profile:**

| Field | Value |
|---|---|
| Age | 16 or 17 (prospects) |
| Current core ratings | Average about 8.00 (pros are about 10-16) |
| Starting potential | Normal around **12.2** (spread 1.5), capped at 20. Tuned so the long-run starter level matches the initial world (13.5 inflated it by about 1.2 over 20 seasons) |
| Wonderkids | About 5% get potential 17 or higher |

Potential then changes over time (§5.2).

**Status:** new players enter as **unsigned prospects** in their region. Any team may sign them to a youth contract in the off-season window. Scouting reveals their ratings as ranges.

**Determinism:** the stream is `derive(seed, "youth", year)`, using the integer-only generator from M1.

**Initial world:** the generator must respect the minimum age.
- Contracted and free-agent players are 18 or older.
- Each region also starts with prospects aged 16-17.
- Generator changes: the age floor becomes 18, and prospects are added.

---

## 5. Development

### 5.1 Growth, decline, form

- **Growth:** each week a player gets training points by the team's focus. Growth slows as the average core rating nears **current potential** (§5.2) and stops at it.
- **Age curve (esports):**
  - grows fastest from 16 to 20;
  - peaks from 21 to 25;
  - declines slowly from 26 (reflexes and aim first);
  - declines faster from 29.
- **Form:** after each map, `form += rate × (performance − expected)`, where `rate` is higher when `mentality` is low. Form drifts 20% toward 0 each week.
- **Rating changes:** rounded to hundredths, ties to even (formulas.md §1).

### 5.2 Dynamic potential (owner)

Like recent EA FC games, a player's potential is **not fixed**. It moves up or down with how well they actually perform. Performance is judged against **their own region**, so a player who outperforms their level in a weaker region still grows, and a big name who underperforms in a strong region loses ceiling.

**When:** at the end of each event the player took part in (Opening, Shot 1, Shot 2, Premiere I/II, Sovereign), and once at season close for players who played no event that season.

**Performance gap**, for a player with at least 6 maps in the period:

```
P = mean match rating over the period's maps            (formulas.md §12 rating)
E = 1.00 + 0.25 * (ability - regional_mean) / 100      (expected rating)
ability       = player's average core rating (hundredths)
regional_mean = average core rating of all senior starters in the player's region
delta = P - E
```

**Potential change** (in hundredths):

```
change = clamp(round(gain(age) * delta * 100), -60, +60)

gain(age):  16-20: 4.0 | 21-23: 2.5 | 24-26: 1.2 | 27+: 0
```

**Fewer than 6 maps (or a youth player):** a small drift by training instead. The change is `(professionalism - 1000) // 100`, between -10 and +10 per period. Youth players can only gain potential this way until they turn pro.

**Limits:**
- Potential is never below the current average core rating, and never above 20.00.
- Potential moves at most ±1.50 per season.
- Potential never moves more than ±3.00 away from the player's starting potential.
- From age 27, potential equals the current ability ceiling and only declines with age.

**Why it stays stable:** expected performance is measured against the regional mean, so gains and losses roughly cancel inside each region. This, together with the age curve, keeps the league's overall rating level steady over many seasons.

**Required test:** a 20-season headless career run (`tools/career_sim.py`). Pass conditions:
- the **global** average starter rating (mean of the four regions) stays within ±0.50 of the start every season, so there is no long-run inflation or deflation;
- each region's **3-season rolling** average stays within ±0.75 of its start. Regions may have stronger and weaker eras, but not extreme swings;
- the total player pool stays within 90-110% of its starting size;
- no region drops below 72 players.

The first version required every region to stay within ±0.50 every season. That failed on natural generational waves: a 12-team region can dip about 0.9 for a few years while a retiring generation is replaced. The criteria were revised on 2026-12-03 to separate long-run drift (global) from regional cycles (rolling average).

**Visibility:** potential is hidden. Scouts show it as a range that narrows with scouting time. Potential changes appear in the news feed ("Rising star", "Stalled development").

---

## 6. Owner decisions recorded

| Date | Decision |
|---|---|
| 2026-12-02 | A player cannot move to another team after already moving to a team in the same transfer window |
| 2026-12-02 | Two contract types: youth and professional, adapted from Premier League and FIFA rules for esports |
| 2026-12-02 | Yearly youth intake = retirements in that year ± up to 2, chosen at random, with a drift guard |
| 2026-12-02 | v0.1 becomes a multi-year career |
| 2026-12-02 | No tier 2 in v0.1 (later version). Academy players develop through training only |
| 2026-12-02 | Dynamic potential, judged against regional performance |
| 2026-12-02 | No import limit |
| 2026-12-02 | Minimum professional age is 18 |
| 2026-12-02 | At most 2 teams per season per player |
| 2026-12-02 | No wage or financial rules in v0.1 |
| 2026-12-02 | M4 builds the mutable world state; writing save files stays in M5 |
| 2026-12-02 | The academy cap of 6 also prevents AI or player hoarding of prospects |
