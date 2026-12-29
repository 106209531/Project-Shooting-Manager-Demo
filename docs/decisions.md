# Decision Log

Newest first. Each entry: date, decision, reason, and what it affects.

---

## 2026-12-23: Rich-club money sink, UI/market bug fixes, schema & doc sync

1. **Rich-club money sink** (`data/rules.json`, `management/finance.py`, `ai/roster_ai.py`):
   - Added `rich_surplus_upkeep_permille` (20 per thousand per month on cash held above `rich_reserve_months` = 36 months of running costs), booked under `Category.OPERATIONS` in `close_month`. Clubs below the 36-month reserve pay 0.
   - Allowed rich AI clubs already at the 7-player `senior_max` cap to release their weakest bench player (`contracts.terminate` with normal payout) when signing a clear starter upgrade (`average >= weakest + 80`), after validating movement and funds.
   - **12-season AI check (seed 2):** max club funds dropped from 9.56M to 3.62M (top 5: 2.65M–3.62M; median 1.54M vs 2.70M before; min -16,409, well above the -250k bankruptcy limit).
2. **UI, transfer market, and save/load fixes:**
   - Fixed `HubScreen._market_players` (`MARKET_ABROAD`) excluding the manager's own players (`p.contract.team_id != team.id`) and filtering regional vs abroad players by their current club's region; guarded `manager.bid_for_player` / `bid_via_scout` against bidding on your own player.
   - Fixed `toggle_starter` to prefer healthy/available bench players (`available_to_play`) ahead of unavailable ones.
   - Wrapped `load_career` (`StartScreen`) and `save_career` (`HubScreen.action_save`) error handling so corrupt/incompatible saves or I/O errors show a message instead of crashing; rejected invalid non-numeric seed/wage/fee inputs explicitly.
3. **Schema & doc sync:**
   - Added `RulesSchema` (`docs/schemas/rules.schema.json`) to `tools/export_schemas.py`.
   - Updated `README.md`, `CLAUDE.md`, `docs/GDD.md`, and `docs/management.md` to match the v0.1.0 codebase (13 hub pages, shortcuts, save version 4, dependency rules, 360 initial players, implemented vs post-MVP features).

---

## 2026-12-03: M8 release preparation (owner's choices)

1. **Name: ZPC Manager** (the name already in the game). The package stays `tacsim`; a `zpc-manager` command is added. Version 0.1.0.
2. **Packaging: PyInstaller one-folder builds, zipped per platform** (Windows, Linux, macOS) by `.github/workflows/release.yml` when a `v*` tag is pushed, attached to a GitHub Release with CHANGELOG.md as notes. `tools/build_release.py` builds, runs the program's `--check` self-test (data, a career, two weeks, save and load, and every page drawn off screen), and zips with README, LICENSE, and THIRD_PARTY_NOTICES. Textual widgets load lazily, so the build collects all Textual submodules. Windows build: 38 MB folder, 22 MB zip.
3. **Data and saves outside the repo** (`tacsim.ui.paths`): data from `ZPC_DATA_DIR`, the PyInstaller bundle, `tacsim/_data` in wheels (force-included), or `data/` in a checkout; saves in the user's folder (`ZPC_SAVE_DIR` overrides; an old checkout save is still found).
4. **Guide: letters, a Guide page, and first-visit tips** (owner's choice). New careers get six letters from the assistant manager (Guide folder, they do not stop Continue). The Guide page lists the topics and the shortcuts and switches tips off.
5. **Legal review** (docs/legal.md): `tools/ip_check.py` compares data names with a hashed list of names from well-known shooter and hero games (no match); THIRD_PARTY_NOTICES.md lists the 12 shipped libraries (all MIT, BSD-2-Clause, or PSF-2.0). A test sample name that is also a hero name was replaced. Not legal advice; a trademark search is still open.
6. **Playtests:** `tools/playtest.py` (scripted manager with the player's actions, weekly invariant checks, season save and reload) found no problems in 2-3 seasons for a small, a middle, and the biggest club; a human checklist is in docs/playtest.md.

---

## 2026-12-03: M7 board, random events, AI spending and timeouts (owner approved the plan)

1. **Board** (management.md §11): season goals from the club's reputation rank (regional place, international event for clubs with reputation 70+, no debt), confidence moved by events, qualification, debt, and the season review in week 41; budget bonus or cut at season start. Dismissal below 20 at the review, below 5 at any time, or funds below -250,000. **Dismissed managers get up to three job offers** (owner's recommended option) and continue the same save at the club they pick; headless runs take the first offer. Manager reputation decides who calls.
   - Tuning probe (seeds 3 and 4, six seasons, the manager's series played by the head coach): the biggest club was dismissed once in each seed after two poor seasons; mid and small clubs were never dismissed; confidence varies from about 30 to 100. Small clubs that beat their expectation still reach 100 quickly.
2. **Random events** (management.md §10) from the existing data/events.json; 6% per club per week. New player field `unavailable_weeks` (saved, defaults to 0 for old saves). Morale and form effects apply at once and drift back naturally, so their durations are descriptive.
3. **AI spending:** clubs with funds above 36 months of costs shop in every region (up to 8 targets, 2 buys a window), get wage headroom and part of the surplus as transfer budget, renew starters at +40%, and upgrade staff. Sellers never drop below five senior players (a crash in the first version of this change, found by career_sim).
4. **AI timeouts:** head coaches of AI clubs call timeouts after a losing streak set by Feedback (in headless series and against the manager).

**Results** (seed 2, 12 seasons, AI only): transfers 42 to 63 a season (as before); the median club ends season 12 with 2.70M (2.82M before); the richest still reaches 9.6M because the champion has nothing better to buy, so a further money sink stays open. Four seasons ended with one or two clubs slightly in debt (at most -52k). career_sim 20 seasons: PASS on seeds 1 and 2. 310 tests pass.

---

## 2026-12-03: Day-by-day play, mail-client inbox, no sideways scrolling (owner's request)

- **Days:** the week is split into three parts played on its first day, its match day (day 6), and its last day; the simulation itself is unchanged and seven days give the same world as one week. Continue stops for new mail, match day, after a match, or on request. (Assumption: the AI's weekly work happens on the first and last days, not spread over the week.)
- **Inbox:** news lines became messages with folder, sender, subject, body, date, read flag, and whether they stop Continue. The folder and sender come from the line's wording unless the career passes them (match results, scouting reports, development reports pass richer bodies). Save format: new career fields `day`, `inbox`, `next_message_id` (old saves load with an empty inbox at day 1 of the week).
- **Layout:** target 150 columns. Tables fit their width by cutting their widest columns; Finances now has Overview, Budgets, Sponsors, and Brand market tabs; Staff has Your staff and Staff market tabs with the card below; Competitions has Circuit and Event tabs (Enter on an event opens its tab). Columns the player card already shows were dropped from the Squad (Aim, Reflexes, Game sense), Transfers (Region), Training (Age; practice, rest, and stream merged into "Week split"), and Development (Squad, Age) tables.

---

## 2026-12-03: Schedule, Club, and Home pages (owner's request)

- **Schedule:** a month calendar with every day. A season is a calendar year and week 1 starts on 1 January, so each career week is seven real days (31 December belongs to week 52). Days list event starts and ends, match days (the sixth day of the career week) and results, transfer windows opening and closing, wage days, the league subsidy, contract notices and decisions, season close, youth intake, and season end. Event days are shaded and the current week is highlighted. Results come from a new match log of the manager's series (saved with the career).
- **Club:** a profile page for any club: standing, value, trophies (from season summaries), this season's placements, recent series, best players, head coach and analyst, top sponsors, playstyle bars, and the squad (other clubs' ratings are what the manager's scouts know). Opened from its selector or with Enter on a team in Competitions.
- **Home:** rebuilt as eight panels: next match (with the analyst's line), recent results, regional standings, a to-do list (offers, expiring contracts, missing staff, idle scouts, tired starters, window closing, finance notes), club money, squad condition, the next two weeks, and news.
- The calendar grid is not sortable (sorting weekdays has no meaning); every other table is.

---

## 2026-12-03: Every table sorts; staff tables show three key skills (owner's request)

- Every table in the game (hub, Training, Development, Staff, Finances, Competitions, team selection, shortcut list) sorts by clicking a header: ascending first, descending on the next click, marked ▲ / ▼. The order survives refreshes, and selection follows the row (row keys), not its position. Numbers sort as numbers, rating ranges by their midpoint.
- Staff tables show only the three key skills of each member's role ("Veto/Pick 57"); selecting a member shows all ten skills and a rating for each role on a card. The analyst's three are Power Analysis, Ability Analysis, and Tactics (only Power Analysis is used by the game).
- Column headers and skill names are written in full (Average, Potential, Asking wage, Circuit points, Minimum reputation...). The ledger's net line moved under the table so it is not sorted with the other lines.

---

## 2026-12-03: Staff, delegation, hidden ratings, Development hub (owner's request)

1. **Staff:** head coach, coaches (3 slots), analyst, scouts (2 slots). Every member has the owner's ten skills from 0 to 100 (Veto/Pick, Tactics, Feedback, Negotiation, Ability Analysis, Potential Analysis, Power Analysis, Control / Judgment / Mental Coaching); the role decides which count and can be changed. "Ban/Pick" from the owner's card is called **Veto/Pick** here, because this game vetoes maps. New Staff page with a staff market. IDs `st_`.
2. **Delegation replaces the AI for the manager:** the "let the AI choose" options are gone. The manager decides everything, or presses *Delegate to head coach* (D); the coach's veto, side, and agent picks are fast-forwarded on screen, then the coach runs tactics and timeouts. Decision quality follows the coach's skills; their belief about the opponent comes from the analyst. Buys and ultimates left on "Standard" follow the standard economy rules (the old "Auto").
3. **Analyst:** the opponent report now needs an analyst; its accuracy follows Power Analysis. It also shows current form, morale, fatigue, recent series, and our own condition. Without one there is no information about the next opponent.
4. **Coaches:** attributes are split into Control (aim, reflexes, clutch), Judgment (game sense, positioning, utility), and Mental (communication, mentality, consistency); each coaching skill speeds growth in its group (best coach skill × 30%, others 25% of that, cap 45%).
5. **Scouts and hidden ratings:** other clubs' players and free agents are shown as ±5.00 ranges until scouted. A scout's report (2 weeks) narrows them by Ability / Potential Analysis; 100 gives the exact numbers. Scouts can negotiate signings and bids: good negotiators get up to about 15% off, weak ones pay up to 15% more or the talks collapse (blocked 4 weeks). Without a scout a free agent turns down offers below the hidden asking wage.
6. **Development hub:** the coaches' report at every month close: change by group, average, and potential since the month before, with notes per coach. No coaches, no report.
7. **Engine change (needed for the head coach to matter):** tactics only moved the activation chance, so a perfect coach barely beat no coach (about 51%). The tactic matrix now also applies, centred on its mean and × `tactic_duel_weight` 2.0, to the attackers' duel edge before activation. Now a coach at 100 with a perfect analyst beats no coach about 59% of the time on equal teams. Balance sim seeds 1 to 3: all checks pass after a small Redoubt buff (Earthwork duel edge 0.20 → 0.22; seed 1 was 46.9%). Golden matches updated (the overtime one moved to seed 2).
8. **Economy:** staff wages are 300 + 10 per role-rating point a month (median club about 52k a season), outside the board's budgets; to absorb them the league subsidy rises from 90,000 to 105,000 per team at reputation 50. Seed 2, 12 seasons, AI only: one club dipped to -7k for one season and recovered; median club +30k to +155k a season.

**Assumptions (the owner did not answer these, so the recommended options were used):** without a head coach the manager decides everything; the manager's own players are always known exactly; AI clubs have staff under the same rules (their scouts do not negotiate: AI transfers use the true values as before).

---

## 2026-12-03: Training plans and shared ticket takings (owner's request)

1. **Ticket takings are shared:** at every regional series the crowd is announced (1,000 + 6 per 1,000 fans of both teams, ±10% seeded, at most 12,000) and the price is 0.80 + 0.01 × the two teams' average reputation. Attendance × price is split equally between both teams after the series. This replaces "the higher seed hosts and keeps the tickets".
2. **Training plans per player** replace the team-wide training focus. Each player has up to 3 attributes to work on (+50% growth; the others 80%) and a practice / rest / stream split that adds up to 100, set by dragging two handles on a bar on the new Training page (presets for the whole squad). Practice scales growth (÷ 75) and adds fatigue above 75; rest scales recovery (÷ 25) and gives +1 morale a week at 50 or more; stream earns (300 + 2 per 1,000 fans) × stream% a week per player and 2 fans per point. Numbers in `rules.training` (docs/management.md §5.4).
3. **The default plan (75 / 25 / 0, no attributes) gives exactly the old balanced growth and recovery**, so AI teams (which have no plans) and golden tests are unchanged. Save version 3 turns an old team focus into the same plan for each of that team's players.

**Balance after the change** (seed 2, 12 seasons, AI only): no club ends a season in debt; median ticket income per club rises from about 27k to 51k a season (the smallest from 5k to 34k, because away teams now earn too); median club gains +55k to +190k a season.

**Assumptions (not specified by the owner):** tickets are still sold only in regional events; AI teams keep the default plan and do not stream; dragging snaps to steps of 5.

---

## 2026-12-03: Finance round 2 (owner's list)

1. **Sponsor tiers D to S, seven brands each** (35 in `data/sponsors.json`). The 20 existing brands keep their ids and names and get a tier; 15 new brands are added. The tier enum `local/regional/global` is replaced by `D/C/B/A/S`.
2. **Asking for a sponsorship:** the Finances page has a Sponsors tab listing every brand with its tier, minimum reputation, monthly value for your club, chance of a yes, and status. Up to 3 asks a month; a refusal blocks that brand for 8 weeks.
3. **Budget bar:** the board's season pool (wages × 13 + transfers + academy × 13) is fixed; the manager drags two handles (or uses the arrow keys) to re-split it. No budget can drop below what it already pays.
4. **League subsidy (week 1):** replaces the monthly ZPC partner stipend. Each regional league pays its teams `90,000 × (50 + league reputation)%` at the start of the year. Small-club support stays monthly.
5. **League reputation:** per region, starting EA 55, NR 55, SS 45, WF 60. After each international event, regions whose teams place above the average gain reputation and the others lose it; every new season it drifts 10% back toward 50. Shown on Home and Competitions.
6. **Prizes and bonuses:**
   - Home ticket sales go to the higher seed of every series in regional events.
   - Prize money for the top five places already existed in every event. Prize amounts now show in the Competitions final standings.
   - A qualification bonus is paid when a team reaches an international event: 20k for Premiere I, 25k for Premiere II, 40k for Sovereign.
7. **Balance changes:**
   - Sponsor value 15% → 9%.
   - Operations 6,000 + 80 per reputation point → 3,000 + 60 per point. Operations are cut to 60% while a club is in debt, because weak clubs with minimum wages could not break even.

**Balance after the changes** (seed 2, 12 seasons, AI only):
- No club ends a season in debt; the poorest club holds 37k to 550k.
- The median club gains about +45k to +150k a season (median funds 1.08M to 2.45M).
- The richest club reaches about 8.5M.
- Transfers stay at 41 to 55 a season (74 in the first).

**Assumptions (not specified by the owner):** the subsidy is split equally per team inside a region; the higher seed is the home team; tickets are sold only in regional events.

---

## 2026-12-03: Shortcuts and club finances (owner approved the plan)

**Shortcuts** (taking the "one key to keep going" idea from Teamfight Manager 2; its full key list is not published, so the rest is our own):
- Hub: Space continue, M continue until your next match, Q/E previous/next page, 1-7 pages, [ / ] previous/next list or region, Esc back, Ctrl+S save, ? shortcut list, Ctrl+Q quit. `q` no longer quits.
- Match day: Space plays the next step (round or half by mode; also confirms the veto, starts a map, goes to the next map), H half, End/X simulate the map, T timeout, O opponent report, A AI veto, M switch per round/per half.
- One table per screen (`ui/keys.py`) drives both the bindings and the `?` overlay.

**Finances:** see docs/management.md section 7. It combines:
- From Teamfight Manager 2 (0.4.13 to 0.8.0 beta): support for small clubs, sponsor offers by level and results, advertising shoots (one-day or campaign, fatigue cost, fans), club value, and a runway estimate that ignores one-off costs.
- From Esports Manager 2026 (1.1.4): separate budgets with a finance manager to move money, a separate academy budget, a cap on sponsors (5 here), sponsor objectives, and an international event collection paid monthly for 12 months.

**Balance** (seed 2, 12 seasons, AI only): the median club loses about 50k in season 1 and then gains about +60k to +120k a season. No club ends a season in debt; the poorest club's funds stay between about 7k and 540k. Transfers stay at 40-50 a season (72 in the first). The richest clubs keep growing (about 12 million after 12 seasons) because AI clubs do not spend surplus cash. Board goals and spending pressure are left for M7.

**Saves:** version 2. Version 1 saves load with finances started fresh.

---

## 2026-12-03: Hub redesign and every region on the Competitions page (owner's request)

**Layout (in the style of PC football-management games, with our own look):**
- A top bar with the club, the page title, the date, funds and reputation, and a **Continue** button (same as `n`).
- A side bar to switch pages (keys 1-6): Home, Inbox, Squad, Transfers, Contracts, Competitions.
- A dark navy and violet theme with a gold accent (`ui/app.py`, theme `zpc`).
- **Home** dashboard: this week's event and your status, the transfer window, your Circuit Points rank, finances and wage bill, squad summary, latest news.
- A **player card** beside the Squad, Transfers and Contracts tables: bio, contract, scouted attributes coloured by value, condition, and best agents.

**Competitions page**
- A region selector shows any region's regional events, not only yours. International events always show the international bracket.
- For the selected event and region: the current stage ("Stage 2/2: Playoffs, round 3/8"), a W-L table per pool (group or stage) with who is still in, and every series played plus the upcoming ones. A finished event shows its final placements and how each team went out.
- Circuit Points standings follow the selected region.
- Pool and stage come from the pairing labels (`competition.progress.pool_of`, `stage_of`, `standings`).

---

## 2026-12-03: M6 follow-ups (owner's list)

**Event progress (Circuit tab)**
- A table of the season's events: weeks, progress (round played / estimated), and the manager's status.
- Status: still in (next round and opponent), eliminated (in which round, by whom, score), placed N of M, champion, or not qualified.
- Selecting an event shows its bracket: every series played so far plus the upcoming round, or the final placements with how each team went out.
- Pairing labels now carry the stage name when an event has more than one stage ("Playoffs: Upper").
- "Still in" is decided by replaying the bracket and projecting the rest with the team losing every series: a team that is still in always plays again.
- Each team's last series of a finished event is saved in `SeasonCircuit.exits`. Old saves load without it (no version bump).

**Market search and sorting**
- Filters: name search, role, maximum age, minimum average (on the scouted range's top), maximum wage ask. A "Clear" button resets them.
- Clicking a column header sorts the Squad, Academy, Market, Contracts, and Standings tables; clicking it again reverses the order. Scouted ranges sort by their midpoint, so sorting never reveals hidden ratings.
- The market now shows up to 200 players (was 60) and says how many match the filters.

**Agent selection:** before each map the manager picks an agent per starter (best mastery first, the AI's lineup pre-selected), with the opponent's expected agents shown. `SeriesRunner.start_map(side, agents)` validates the picks (five distinct known agents).

**Tactical timeouts:** see `docs/formulas.md` section 2. Tuning in `data/tuning.json` (`match`). AI teams do not call timeouts yet.

**Opponent report:** shown at the start of each series (and with `o`): starters with scouted averages and best agents, attack and defense habits as percentages (the AI's own weights), the maps where each side has the edge, and this season's placements.

**Tests:** 221 pass.

---

## 2026-12-03: M6 playable UI (owner: two match-control modes)

**Owner decision:** in a match the manager can control **per round** or **per half** (plan set at the start of a half), switching between the two before any round.

**Engine**
- `MatchRunner` plays a map round by round: `prepare()` gives a preview of the next round, and `play_round()` plays it.
- `simulate_match` is now a loop over it. The random stream is unchanged, so the golden matches are identical.

**Control**
- `ManualController` takes per-round `RoundOrders` and a `HalfPlan` (buy policy, ultimate policy), and falls back to the AI for anything left on Auto.
- It always draws the AI's plan from the RNG, so the random stream does not depend on what the human chose.

**Series:** `SeriesRunner` handles veto turns (with AI suggestions), side choice, and maps step by step. `play_series` uses it, so AI-only series are unchanged.

**Career**
- `Career(manager_team_id=...)` excludes the manager's team from AI roster decisions (signings, renewals, fee bids as buyer and as seller).
- `week_steps()` is a generator that yields each of the manager's series for the UI to play. `advance_week()` still plays them with the AI.
- News: results, event placements, contract notices at week 30, retirements, and emergency signings.

**UI (Textual)**
- A start screen (choose a team or load a save) and a hub with tabs: Inbox, Squad, Market, Contracts, Circuit.
- A series screen.
- All player-facing strings are in `ui/strings.py`.
- UI screen files use pyright *basic* mode, because Textual's widget generics only add noise in strict mode.
- The command palette is disabled.

**Tests:** 209 pass, including two headless pilot tests:
- start a career and advance a week;
- play a full series with per-round play, a switch to per-half, and simulate-to-end.

**Not yet:** agent picks, timeouts, and the opponent preview were added the same day (see the entry above).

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
