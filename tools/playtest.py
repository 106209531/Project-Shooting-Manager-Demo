"""Automated playtest: a scripted manager plays whole seasons day by day through the same
actions a player has, and the game's invariants are checked along the way.

    uv run python tools/playtest.py --seasons 3 --seed 1 --team t_0012

Every week the bot answers sponsor and shoot offers, rests tired players, fills empty
staff roles, sends idle scouts, signs a free agent when the squad is short, and renews
expiring starters. The head coach plays the matches. After every week it checks the
ledger, rosters, ratings, inbox, and board; at every season end it saves and reloads.
Exit code 1 if any check failed or anything raised.
"""

from __future__ import annotations

import argparse
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tacsim.career import manager  # noqa: E402 - after the path fix
from tacsim.career.persistence import career_from_data, career_to_data  # noqa: E402
from tacsim.career.season import Career  # noqa: E402
from tacsim.management.contracts import RuleViolationError  # noqa: E402
from tacsim.models.finance import ShootKind  # noqa: E402
from tacsim.models.staff import StaffRole  # noqa: E402
from tacsim.schema.loader import DataSet, validate_data_dir  # noqa: E402

RATING_MAX = 2000
TIRED = 60


class Playtest:
    def __init__(self, data: DataSet, seed: int, team_id: str) -> None:
        self.data = data
        self.career = Career(data, seed, manager_team_id=team_id)
        self.problems: list[str] = []
        self.actions: dict[str, int] = {}

    def note(self, action: str) -> None:
        self.actions[action] = self.actions.get(action, 0) + 1

    def problem(self, text: str) -> None:
        career = self.career
        self.problems.append(f"{career.world.season} W{career.world.week:02d}: {text}")

    # ------------------------------------------------------------ the manager's week

    def manage(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        while career.finance.sponsor_offers:
            try:
                manager.accept_sponsor(career, 0)
                self.note("sponsor accepted")
            except RuleViolationError:
                manager.decline_sponsor(career, 0)
                self.note("sponsor declined")
        while career.finance.shoot_offers:
            offer = career.finance.shoot_offers[0]
            tired = world.players[offer.player_id].fatigue > TIRED
            manager.answer_shoot(career, 0, None if tired else ShootKind.DAY)
            self.note("shoot answered")
        tired = [p for p in team.senior if world.players[p].fatigue > TIRED]
        rested = [p for p in team.senior if world.players[p].fatigue <= TIRED // 2]
        if tired:
            manager.apply_training_preset(career, tired, "recovery")
            self.note("rest ordered")
        if rested:
            manager.apply_training_preset(career, rested, "balanced")
        for role in StaffRole:
            if not career.staff.in_role(team.id, role):
                free = sorted(career.staff.free_agents(), key=lambda m, r=role: -m.rating(r))
                for member in free[:3]:
                    try:
                        manager.hire_staff(career, member.id, role)
                        self.note("staff hired")
                        break
                    except RuleViolationError:
                        continue
        scout = manager.idle_scout(career)
        if scout is not None:
            targets = sorted(
                (p for p in world.active_players() if p.team_id not in (None, team.id)),
                key=lambda p: (manager.knowledge(career, p).ability, p.id),
            )
            if targets:
                try:
                    manager.send_scout(career, scout.id, targets[0].id)
                    self.note("scout sent")
                except RuleViolationError:
                    pass
        if len(team.senior) < career.rules.roster.starters + 1:
            self.sign_cover()
        if world.week >= 30:
            for player_id in list(team.roster):
                player = world.players[player_id]
                if player.contract and player.contract.end_season == world.season:
                    try:
                        manager.renew_player(
                            career, player_id, wage=manager.asking_wage(player), seasons=2
                        )
                        self.note("renewed")
                    except RuleViolationError:
                        pass

    def sign_cover(self) -> None:
        career = self.career
        free = sorted(
            (
                p
                for p in career.world.active_players()
                if p.contract is None and p.age >= career.rules.ages.pro_min
            ),
            key=lambda p: (-p.average, p.id),
        )
        for player in free[:5]:
            try:
                manager.sign_free_agent(
                    career, player.id, wage=manager.asking_wage(player), seasons=1
                )
                self.note("free agent signed")
                return
            except RuleViolationError:
                continue

    # ------------------------------------------------------------ checks

    def check(self) -> None:
        career = self.career
        world = career.world
        team = manager.my_team(career)
        finance = career.finance.teams[team.id]
        if len(team.roster) != career.rules.roster.starters:
            self.problem(f"{team.tag} has {len(team.roster)} starters")
        for player_id in team.senior:
            player = world.players[player_id]
            if any(not 0 <= value <= RATING_MAX for value in player.ratings.values()):
                self.problem(f"{player.handle} has a rating out of range")
            if not 0 <= player.fatigue <= 100 or not 0 <= player.morale <= 100:
                self.problem(f"{player.handle} has fatigue or morale out of range")
        owners = [p.team_id for p in world.active_players() if p.team_id]
        for team_id in world.teams:
            members = {*world.teams[team_id].senior, *world.teams[team_id].academy}
            if len(members) != owners.count(team_id):
                self.problem(f"{team_id} roster and contracts disagree")
        ids = [m.id for m in career.inbox]
        if len(ids) != len(set(ids)):
            self.problem("inbox message ids repeat")
        if not 0 <= career.board.confidence <= 100:
            self.problem("board confidence out of range")
        if finance.wage_budget < 0 or finance.transfer_budget < 0:
            self.problem("a negative budget")

    def save_and_reload(self) -> None:
        saved = career_to_data(self.career)
        loaded = career_from_data(self.data, saved)
        if career_to_data(loaded) != saved:
            self.problem("a save does not load back identically")

    # ------------------------------------------------------------ run

    def run(self, seasons: int) -> None:
        career = self.career
        target = career.world.season + seasons
        while career.world.season < target:
            season = career.world.season
            if career.day == 0:
                self.manage()
            career.advance_day()
            if career.day == 0:
                self.check()
            if career.world.season != season:
                self.save_and_reload()

    def report(self) -> str:
        career = self.career
        board = career.board
        lines = [
            f"Seasons played to {career.world.season}, managing {manager.my_team(career).name}",
            f"Clubs managed: {', '.join(career.world.teams[t].tag for t in board.clubs)}",
            f"Titles {board.titles}, board confidence {board.confidence}, "
            f"manager reputation {board.manager_reputation}",
            f"Series played {len(career.match_log)}, won "
            f"{sum(1 for m in career.match_log if m.won)}",
            f"Inbox messages {len(career.inbox)}",
            "Actions: " + ", ".join(f"{k} {v}" for k, v in sorted(self.actions.items())),
        ]
        for review in board.reviews:
            goals = ", ".join(
                f"{g.kind.value} {'met' if g.met else 'missed'}" for g in review.goals
            )
            lines.append(
                f"  Review {review.season} ({review.team_id}): {goals}; confidence "
                f"{review.confidence_after}{' - dismissed' if review.fired else ''}"
            )
        lines.append(f"Problems: {len(self.problems)}")
        lines += [f"  {p}" for p in self.problems[:20]]
        return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Automated playtest of ZPC Manager.")
    parser.add_argument("--seasons", type=int, default=2)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument("--team", default="t_0012")
    args = parser.parse_args()
    report = validate_data_dir(ROOT / "data")
    if not report.ok:
        raise SystemExit("\n".join(report.errors))
    test = Playtest(report.data, args.seed, args.team)
    try:
        test.run(args.seasons)
    except Exception:
        test.problems.append("crash:\n" + traceback.format_exc())
    print(test.report())
    sys.exit(1 if test.problems else 0)


if __name__ == "__main__":
    main()
