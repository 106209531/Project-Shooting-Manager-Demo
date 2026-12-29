# Game Design Document (v0.1)

Status: draft for milestone M0. This document answers "what is the game and why". The math lives in `docs/formulas.md`, the circuit in `docs/competition.md`, and the reasons behind decisions in `docs/decisions.md`. When a design question is not answered here, ask the owner and record the answer in `docs/decisions.md`.

---

## 1. Vision

You manage one professional team through a full year of a fictional tier-1 tactical-shooter circuit (ZPC). You never aim a gun. You win through the people you sign, the agents and maps you prepare, the tactics you choose, and the money you spend. The payoff is lifting the **ZPC Sovereign** trophy, and doing it again next year with a roster you built.

**Player fantasy:** a head of esports who reads a scouting report, spots an undervalued 19-year-old, builds a composition around them, and watches the match log prove them right.

**Design pillars** (from `README.md`):
1. Readable simulation
2. Agents matter
3. Meaningful money
4. Data-driven
5. Deterministic

---

## 2. Target experience

| Session | What the player does | Typical length |
|---|---|---|
| A management week | Set training, check morale and fatigue, scout, answer offers | 2 to 5 min |
| A match day | Veto plan, lineup and agents, tactics; watch or skip the log; read the report | 3 to 10 min |
| A full year | 52 weeks, about 30 of them competitive | 6 to 12 h |

The game should never require reading the simulation's numbers to make a good decision. It should always allow it, for players who want to dig in.

---

## 3. Core loop

```
Week start ─► Inbox (offers, news, events)
          ─► Plan the week (training plans, scouting, transfers in windows)
          ─► Match days (veto ─► agents ─► tactics ─► simulation ─► report)
          ─► Week end (money, morale, form, fatigue, rankings) ─► next week
```

**Year loop:** pre-season → Opening → Premiere I → Shot 1 → Premiere II → Shot 2 → Sovereign → off-season (`docs/competition.md`).

**Career loop:** the board sets yearly goals based on budget and reputation. Meeting them raises the budget and attracts better players. Repeatedly failing them, or going bankrupt, ends the career.

---

## 4. MVP scope (v0.1)

**In scope**
- Tier 1 only: 4 regions with 12 teams each (48 teams with 5 starters and 1 substitute, plus 12 free agents and 6 youth prospects per region: 360 players, all generated with a seed).
- 12 agents (3 per role; 2 skills + 1 ultimate each), a 7-map pool, and 18 weapons in 6 classes with original names.
- The full Valorant competitive ruleset in the match engine (`docs/formulas.md`).
- A **multi-year career**. Each ZPC year has Circuit Points and Sovereign qualification. Between years come contract expiry, retirement, and youth intake (`docs/management.md`).
- Management: roster, contracts, transfers in windows, scouting with fuzzy ranges, weekly training plans per player, morale, form, fatigue, and finance.
- AI teams that sign players, pick compositions, and set tactics.
- Text UI (Textual), save and load, and a headless balance runner.

**Out of scope for v0.1:** tier 2 and promotion (planned for a later version), academy matches, wage and financial rules, coaching staff, patches that change the meta, modding, localization, and a graphical UI. Academies exist, but academy players develop through training only.

---

## 5. Systems overview

| System | Player-facing purpose | Key rules | Spec |
|---|---|---|---|
| Match engine | Results that make sense and can be explained | Logit-space engagements, round clock, Valorant economy | `formulas.md` |
| Veto and agents | Pre-match preparation matters | 7-map pool veto; 5 unique agents per team | `formulas.md` §2, §6 |
| Tactics | Read the opponent | Plan vs setup matrix gives `execute_edge` | `formulas.md` §9 |
| Players | People, not stat sheets | 0.00 to 20.00 ratings, hidden personality, agent mastery | README "Players" |
| Training | Shape the roster over time | Weekly focus; growth capped by potential and age | §6 below |
| Form, morale, fatigue | Week-to-week management | Form moves with results; fatigue from matches and travel | §6 below |
| Scouting | Imperfect information | Ranges narrow with scouting time | README |
| Transfers and contracts | Building the team | Windows, wages, release clauses, AI competition | README, `competition.md` §5 |
| Finance | Trade-offs | Stipend, prizes, sponsors vs wages, travel, bootcamps | README |
| Competition | Goals and drama | ZPC circuit, Circuit Points | `competition.md` |
| Events | Surprises | Weighted events with conditions | README |

---

## 6. Rules still to design (owner decisions needed)

These are referenced by other documents and must be settled before the milestone that needs them:

| Topic | Needed by | Current proposal |
|---|---|---|
| Form update between matches | M4 | **Agreed**, see `management.md` §5.1 |
| Attribute growth and decline | M4 | **Agreed**, with dynamic potential (`management.md` §5) |
| Emergency signings outside windows | M4 | **Agreed** (`management.md` §3.3) |
| Contracts, transfers, retirement, youth intake | M4 | **Agreed** (`management.md` §1-4) |
| Buy policy (AI and auto-buy) | M2 | **Adopted** (formulas.md §12): thresholds on team average scrip; pistol rounds buy a light shield |
| Ultimate use policy | M2 | **Adopted**: use on full buys, in overtime, or when 2 or more rounds behind |
| Board goals and firing | M5 | Goals from reputation tier; fired after 2 failed years or 3 months of deficit |
| Sponsors | M7 | Base payment plus clauses on placement and reputation |

---

## 7. UX principles (text UI)

- Every screen answers one question: "Who should play?", "What do we do this week?", or "Why did we lose?"
- The match log reads like commentary first. Every line can expand into the check breakdown (formulas.md §7 order).
- Numbers show as ratings (14.35), percentages, or Scrip, never as raw logits.
- Keyboard first. Every action is reachable without a mouse.
- All player-facing strings live in one module so the game can be localized later.

---

## 8. Success criteria for v0.1

- A new player understands why they won or lost a match from the report alone.
- In a fixed-seed season, the balance targets in `CLAUDE.md` section 11 are met.
- A full year runs headless in a few minutes, and the same seed gives an identical result.
- Playtesters want to start a second year.
