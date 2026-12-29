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

- **Growth:** each week a player gets training points by their training plan (§5.4). Growth slows as the average core rating nears **current potential** (§5.2) and stops at it.
- **Age curve (esports):**
  - grows fastest from 16 to 20;
  - peaks from 21 to 25;
  - declines slowly from 26 (reflexes and aim first);
  - declines faster from 29.
- **Form:** after each map, `form += rate × (performance − expected)`, where `rate` is higher when `mentality` is low. Form drifts 20% toward 0 each week.
- **Rating changes:** rounded to hundredths, ties to even (formulas.md §1).

### 5.4 Training plans (owner, M6)

Every player (senior or academy) has a weekly plan, set on the Training page. Players without a plan, including every AI player, follow the default (`rules.training`: 75 practice, 25 rest, 0 stream), which gives exactly the normal growth and recovery.

- **Attributes to work on:** up to `max_focus_attributes` (3). Chosen attributes grow `focus_bonus_percent` (50%) faster; while any are chosen, the others grow at `unfocused_growth_percent` (80%). None chosen = balanced.
- **Practice, rest, stream:** three shares that always add up to 100, set by dragging two handles on a bar (or with the arrow keys, in steps of 5).
  - Practice scales all growth: practice / 75 (100 practice = 133%, 30 practice = 40%). Practice above 75 adds `practice_fatigue_per_10` fatigue per 10 points each week.
  - Rest scales weekly fatigue recovery: 10 × rest / 25 (0 rest = no recovery). Rest of `rest_morale_threshold` (50) or more adds +1 morale a week.
  - Stream pays the club (300 + 2 per 1,000 club fans) × stream% a week per player and brings stream × 2 fans a week (ledger line "Player streams").
- **Presets:** balanced, mechanics, tactics, teamwork, recovery (30/70/0), content creator (55/20/25), in `rules.training.presets`. A preset loads into the editor; *Save plan* keeps it for one player, *Save for whole squad* for everyone.
- Plans stay with the team: a player who leaves loses their plan. Saves from version 2 turn the old team-wide focus into the same plan for every player of that team.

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

## 7. Club finances (M6, owner-approved)

Inspired by the finance systems of current esports management games and adapted to the ZPC. All numbers are in `data/rules.json` (`finance`). A month is one 4-week wage period.

**Income**
- **League subsidy (week 1):** each regional league pays every one of its teams `league_subsidy_per_team` × (50 + league reputation)% at the start of the year.
- **Small-club support:** monthly, by club reputation (30 or less, 50 or less, 70 or less).
- **Ticket sales:** at every regional series the announced attendance is `attendance_base` + `attendance_per_thousand_fans` per 1,000 fans of both teams, varied by up to ±`attendance_noise_percent` (seeded) and capped at `arena_capacity`. The ticket price is (`ticket_price_base_hundredths` + average reputation of both teams × `ticket_price_per_reputation_hundredths`) / 100. The takings (attendance × price) are split equally between the two teams after the series, and the manager's inbox shows the attendance, price, and share.
- **Player streams:** from the training plans (§5.4).
- **Prize money:** every event pays at least its top five places (`prize.split_percent` in `data/tournaments.json`; shown in the Competitions final standings).
- **Qualification bonus:** reaching any international event pays `qualification_bonus` for that event at once (plus travel costs and the event collection).
- **Sponsors:** 35 brands in five tiers, D (smallest) to S (biggest), seven per tier (`data/sponsors.json`). Up to `sponsor_slots` (5) at once. A brand pays its base × `sponsor_value_percent` × (50 + club reputation)%. Placement clauses pay a bonus for finishing at or above the threshold; reputation clauses pay monthly while the club's reputation stays at the threshold.
- **Asking for a sponsorship:** the manager can ask any brand on the Finances page (Sponsors tab). The chance is `request_base_percent` + (club reputation - brand minimum) × `request_per_reputation_point` - tier steps above D × `request_tier_step_percent`, kept between 5% and 90%. A yes starts the contract at once; a no blocks that brand for `request_cooldown_weeks`. At most `requests_per_month` asks a month.
- **Sponsor offers:** brands still approach clubs with a free slot. AI clubs accept at once; the manager answers within `sponsor_offer_weeks`.
- **Advertising shoots:** each month, each sponsor may ask for a starter. A one-day shoot pays 40% of one month of that sponsor and costs 8 fatigue. A campaign pays one month, costs 20 fatigue, and brings 6,000 fans. AI clubs take the one-day shoot unless the player's fatigue is over 50.
- **Merchandise:** fans / 1,000 × `merch_per_thousand_fans` per month.
- **Event collections:** a club at an international event sells its collection for 12 months: base + fans-based royalty per month.

**League reputation:** each regional league has a reputation (start values in `league_reputation_start`). After every international event, each region scores points for its teams' places (`league_reputation_by_place`); regions above the average gain the difference and regions below lose it (kept between 10 and 100). Each new season, every league drifts 10% back toward 50. A better league pays a bigger subsidy to all of its teams.

**Expenses:** wages and stipends (as before), operations (base + per reputation point, cut to 60% while the club is in debt, plus `rich_surplus_upkeep_permille` monthly scale upkeep on cash held above 36 months of running costs), and travel to each international event.

**Fans:** start at reputation × 2,000. +500 per series won, -150 per series lost, plus placement gains (doubled at international events). 1.2% leave every month.

**Ledger:** every line is recorded per month and per season. Anything else that moves funds (transfer fees, compensation, payouts) is booked as "Transfers and other" when the month closes, so the ledger always adds up to the change in funds.

**Budgets (set by the board at season start)**
- The board gives a season pool, split into wages per month, transfers for the season, and academy per month. Wages and academy count 13 times in the pool (one per month).
- Starting split: wages = the largest of a floor, 75% of recurring income, and current pro wages + 25% headroom (no headroom while in debt); transfers = 60% of funds; academy = a fixed amount (at least the current stipends).
- The manager re-splits the pool by dragging two handles on the budget bar (or with the arrow keys). The total never changes; no budget can go below what it already pays (current wages and stipends, fees already spent).
- Signings, promotions, raises in renewals, and fees must fit the budgets. AI clubs follow the same budgets: beyond five starters, signings must fit the wage budget; renewals that break it are dropped; clubs short of money sign cheaper players first.

**Finance director notes** (Finances page and inbox): wages over 80% of recurring income, cash under 3 months of costs, or the club in debt.

**Estimates:** club value = squad value + fans × 2 + funds. Runway = funds / monthly recurring deficit; one-off items are left out.

Board confidence and dismissal: see section 11.

## 8. Staff (M6, owner request)

All numbers are in `data/rules.json` (`staff`). Every staff member has the same ten skills, from 0 to 100, and works in one role; the role decides which skills count. A member can be moved to another role at any time if that role has a free slot.

| Role | Slots | Skills used |
|---|---|---|
| Head coach | 1 | Veto/Pick, Tactics, Feedback |
| Coach | 3 | Control Coaching, Judgment Coaching, Mental Coaching |
| Analyst | 1 | Power Analysis |
| Scout | 2 | Negotiation, Ability Analysis, Potential Analysis |

**Clubs and the market.** Every club starts with a head coach, two coaches, an analyst, and a scout, better at bigger clubs (role skills around 20 + reputation / 2). 40 staff start without a club and 12 new ones arrive every season; staff retire at 65. The wage is 300 + 10 per point of role rating a month, rounded to 50 (ledger line "Staff wages"); staff wages sit outside the board's budgets, but funds must cover three months of a new wage. Releasing a member pays three months of wages. AI clubs fill empty roles (up to the starting numbers) with the best free staff they can afford at week 1.

### 8.1 Coaches and the three kinds of attribute

Player attributes are split into three groups, one per coaching skill:
- **Control:** aim, reflexes, clutch (Control Coaching)
- **Judgment:** game sense, positioning, utility (Judgment Coaching)
- **Mental:** communication, mentality, consistency (Mental Coaching)

In each group the best coach adds skill × 30 / 100 percent to weekly growth, and every other coach adds 25% of their own bonus, capped at 45%. Coaches never slow age decline. The coaches also write the **Development hub** report: at every month close (wage day) each player's change by group, average, and potential since the month before, plus each coach's notes on the players who moved most in their own group. A club with no coach gets no report.

### 8.2 Head coach: delegated match decisions

The manager can hand the match to the head coach at any point of a series (`d`). The plain AI no longer decides anything for the manager: without a head coach every choice is the manager's. The head coach's picks are shown one by one on the screen (fast-forwarded, not skipped).
- **Veto/Pick:** map veto noise is 60 + (100 - skill) × 30 added to each map preference; agent picks get up to (100 - skill) × 6 mastery points of noise.
- **Tactics:** each plan or setup is scored against the coach's belief about the opponent with the tactic matrix; weights are the team's habits × (1 + Tactics × 1000 × score / 10^6), so a coach at 0 follows the habits and a coach at 100 nearly always picks the best counter.
- **Feedback:** the belief mixes the analyst's report with what the opponent did in the last 6 rounds of the map, trusted Feedback%. A delegated coach calls a timeout after 5 - Feedback / 25 rounds lost in a row.
- **Belief before the map** comes from the analyst: the opponent's real habits with up to ±25 × (100 - Power Analysis) / 100 percent error each. Without an analyst the coach assumes every option is equally likely.

AI clubs use their own head coach and analyst the same way; a club without a head coach plays as if every skill were 0. On equal teams a head coach at 100 with a perfect analyst beats a club with no coach about 59% of the time (Bo1).

### 8.3 Analyst: the opponent report

Without an analyst the manager knows nothing about the next opponent (no report, no expected agents). With one, the report shows the opponent's starters with rating ranges at knowledge Power Analysis × 80%, their agents, their current form, morale, and fatigue (each off by up to 30 × (100 - Power) / 100), their tactical habits (with the same error the head coach gets), map edges, recent series, placements, and the manager's own starters' condition. The Home page shows the next opponent from the same report.

### 8.4 Scouts: hidden ratings, reports, negotiation

**Hidden ratings.** The manager sees their own players exactly. Every other player's attributes, average, and potential are a range 10.00 wide (±5) that always contains the true value; the true value's position inside the range is fixed per player, so looking twice does not help.

**Scouting a player** (Transfers page, *Send scout*) takes 2 weeks. The scout comes back with ability knowledge ≈ Ability Analysis and potential knowledge ≈ Potential Analysis (±10, kept at or below 99; a scout at 100 always gets the exact numbers). The range width shrinks to 10.00 × (100 - knowledge)%. Knowledge only goes up.

**Negotiation** (Transfers page, *Scout negotiates*): the club's best negotiator talks for the manager. The price is the asking wage or fee × (1 + (50 - Negotiation) × 0.3% ± 5%): a scout at 100 saves about 15%, a scout at 0 pays about 15% more. Below Negotiation 60 the talks can collapse ((60 - skill) × 0.6% chance), and the player will not talk again for 4 weeks. The deal goes through only at or below the manager's limit. Without a scout, a free agent accepts any wage at or above what they ask, but the manager only sees an estimate of that from the scouted range.

## 9. Days, Continue, and the inbox (M6, owner request)

**Days.** The career still simulates a week at a time, but the manager plays it day by day. Each week has seven days (week 1 starts on 1 January):
- **Day 1** opens the week: AI transfers and roster fills, the league subsidy in week 1, and the start of an event.
- **Day 6 (match day)** plays the week's series; the manager's open on the match screen.
- **Day 7** closes the week: training and condition, scouting reports, streams, wages and the month close every 4 weeks, contract decisions, season close, youth intake, and the move to the next week.

Playing seven days gives exactly the same world as playing the week in one go (tested).

**Continue** (Space) plays day after day and stops when a new inbox message arrives, when it is match day (before the match), after a match, or when Space is pressed again; it never plays more than 400 days at once. N plays one day; M plays until the next match. The top bar shows the date and the number of unread messages.

**Inbox.** Every piece of news is a message with a sender, subject, body, folder, and date, laid out like a desktop mail client: folders with unread counts (Inbox, Unread, Matches, Competitions, Transfers, Scouting, Finances, Staff, Development, Club), the message list (unread in bold), and a reading pane. Opening a message marks it read; messages can be marked unread or deleted. Scouting reports come from the scout, the monthly development report from a coach, match results list the maps. A result the manager just watched does not stop Continue. The inbox keeps the latest 400 messages and is saved with the career.

**Screen size.** Pages are laid out for a terminal at least 150 columns wide: no table scrolls sideways (wide tables cut their widest columns, and long pages are split into sub-pages: Finances, Staff, Competitions).

## 10. Random events (M7)

`data/events.json` lists the events; `rules.json` (`events`) holds the odds. Every club rolls `team_chance_percent` (6%) once a week, on the last day of the week. On a hit, one event is drawn by weight among those whose conditions hold right now: a player event for a qualifying senior player, or a team event for the club (team values are the starters' averages, the club's reputation, or its funds).
- **available** -1: the player is out for `duration_weeks` (injury, visa). Each week one week heals; the manager is told when they are fit. Before a match day, AI clubs rest unavailable starters and the manager's team swaps each one for the best available bench player (with a note in the inbox).
- **morale, form, fatigue:** change the player at once (all starters for team events). Morale and form drift back by themselves, so their duration only describes the event.
- **reputation:** for a player, the club gains `player_reputation_fans` (1,500) fans per point; for a team, the club's reputation changes.
- **chemistry:** every starter's morale moves by half of the change.
- **funds:** paid at once, booked as a sponsor bonus.

The manager gets a letter for each event at their club, from the medical team, the head coach, the media officer, and so on. AI clubs have events too.

## 11. The board (M7)

All numbers are in `rules.json` (`board`).

**Goals** (set at the start of each season and when the manager joins a club):
- **Regional place** by Circuit Points, from the club's reputation rank in its region: rank 1-3 must finish in the top 3, rank 4-6 the top 6, rank 7-9 the top 9, rank 10-12 the top 11.
- **Reach an international event** for clubs with reputation 70 or more.
- **No debt** at the season review.

**Confidence** (0 to 100, starts at 60) moves with:
- every finished event: one point per place above or below the expected place (the club's reputation rank in regional events, the middle of the field in international ones), capped at ±8, plus 6 for a title;
- reaching an international event: +3 (once a season);
- debt at a month close: -3.

**Season review** (week 41, after the Sovereign): every goal met gives +10, every goal missed -10. The Club page shows the goals live with ✓ / ✗, and the review arrives in the inbox. At the start of the next season confidence drifts 25% back toward 60; at 70 or more the board adds 15% to the transfer budget, at 35 or less it cuts 25%.

**Dismissal:** confidence below 20 at the review, below 5 at any time, or funds below -250,000 at a month close. The manager's reputation (starts at 40; +3 per goal met, +5 per title, -8 when dismissed) decides who calls: up to three clubs with reputation at most the manager's +15, preferring clubs low in their standings. The manager picks one and continues the same save there (confidence 55, new goals). Headless runs take the first offer.

## 12. AI clubs with money to spend (M7)

A club is **rich** when its funds exceed 36 months of running costs (wages plus operations). Rich AI clubs:
- get more wage headroom (+60% over the current bill) and 60% of the surplus added to the transfer budget;
- shop in every region, try up to eight targets, and may buy two upgrades per window (if already at the 7-player senior cap, they release their weakest bench player to make room for a clear upgrade; no seller ever drops below five senior players);
- renew their starters at a 40% premium on the market wage;
- replace a staff member when a free one is at least 15 rating points better (paying severance);
- pay a monthly scale upkeep (`rich_surplus_upkeep_permille` = 20 per thousand of surplus funds above 36 months of costs) booked under operations, preventing unbounded cash hoarding while keeping small/mid clubs unaffected.

AI head coaches also call **tactical timeouts** after a losing streak, by their Feedback, exactly like a delegated head coach.

