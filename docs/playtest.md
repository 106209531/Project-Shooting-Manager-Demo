# Playtesting (M8)

## Automated

`uv run python tools/playtest.py --seasons 3 --seed 1 --team t_0012`

A scripted manager plays day by day with the player's own actions (answer sponsor and
shoot offers, rest tired players, hire staff for empty roles, send scouts, sign a free
agent when short, renew expiring starters); the head coach plays the matches. Every week
it checks rosters against contracts, rating and condition ranges, budgets, the inbox, and
board confidence; every season it saves and reloads and compares. A short run is part of
the test suite.

Results before 0.1.0 (no problems found):

| Team | Seasons | Seed | Outcome |
|---|---|---|---|
| t_0012 (small) | 2 | 1 | place goal missed twice, board confidence 66 then 73 |
| t_0001 (biggest) | 3 | 3 | 4 titles, 58 of 93 series won; goals met, met, then place missed; confidence 83 |
| t_0030 (middle) | 3 | 3 | 2 titles, 41 of 67 series won; confidence 61, 100, 80 |

## By hand

Play at least one full season on a terminal 150 columns wide or more, then note anything
confusing, slow, or wrong. Checklist:

1. **Start:** pick a team, read the assistant's letters, open every page once (each shows
   a tip the first time).
2. **Week one:** set training plans, check staff, ask a brand for a sponsorship, look at
   the Schedule.
3. **Transfers:** scout a player, sign one with Scout negotiates on, and one without.
4. **Match day:** play one series yourself round by round, and one delegated to the head
   coach. Call a timeout. Read the analyst's report first.
5. **Inbox:** open, mark unread, and delete messages; switch folders.
6. **Money:** move the budget bar, accept a shoot, watch the ledger at a month end.
7. **Season end:** read the board's review and the new goals; renew contracts before
   week 41.
8. **Save and load** mid-week and after a match; continue and check nothing changed.
9. **Packaged build:** unzip a release on a clean machine and run `zpc-manager --check`,
   then play a week.

Report problems as GitHub issues with the seed, team, date in the game, and what you did.
