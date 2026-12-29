"""Every player-facing string of the text UI lives here (for later localization)."""

from __future__ import annotations

GAME_TITLE = "ZPC Manager"
SUBTITLE = "Esports management simulation"

# start screen
START_HEADING = "Choose a team to manage"
SEED_LABEL = "World seed"
START_BUTTON = "Start career"
LOAD_BUTTON = "Load saved game"
NO_TEAM_SELECTED = "Select a team in the table first."
NO_SAVE_FOUND = "No saved game found at {path}."
LOAD_FAILED = "Could not load {path}: {error}."
SAVE_FAILED = "Could not save to {path}: {error}."
INVALID_SEED = "Enter a non-negative integer seed."
INVALID_NUMBER = "Enter a whole number."
LOADED = "Loaded {path}."

# hub
STATUS_LINE = (
    "{team} ({tag}) | Season {season}, week {week} | Funds {funds:,} | Reputation {rep}"
    " | {event} | {window}"
)
NO_EVENT = "No event this week"
WINDOW_OPEN = "Transfer window OPEN"
WINDOW_CLOSED = "Transfer window closed"
TAB_INBOX = "Inbox"
TAB_SQUAD = "Squad"
TAB_MARKET = "Market"
TAB_CONTRACTS = "Contracts"
TAB_CIRCUIT = "Circuit"
NEXT_DAY = "Next day"
SAVE = "Save"
SAVED = "Saved to {path}."
TOGGLE_STARTER = "Start / bench"
PROMOTE = "Promote to pro"
SIGN = "Sign"
SIGN_YOUTH = "Sign to academy"
BID = "Bid"
RENEW = "Renew"
RELEASE = "Release (50%)"
WAGE_PLACEHOLDER = "Wage / month"
FEE_PLACEHOLDER = "Transfer fee"
SEASONS_LABEL = "{n} season(s)"
MARKET_FREE = "Free agents"
MARKET_PROSPECTS = "Prospects (16-17)"
MARKET_REGION = "Players in your region"
MARKET_ABROAD = "Players abroad"
NOTHING_SELECTED = "Select a row first."
DONE = "Done."

# series / match
SERIES_TITLE = "{event}: {a} vs {b} (best of {best_of})"
VETO_YOUR_TURN = "Your turn: {action} a map."
VETO_THEIR_TURN = "{team} chooses..."
VETO_CONFIRM = "Confirm"
VETO_DONE = "Maps: {maps}"
SIDE_PROMPT = "You choose the starting side on {map}."
START_MAP = "Start map {index}: {map}"
MODE_LABEL = "Control mode"
MODE_ROUND = "Per round"
MODE_HALF = "Per half"
PLAY_ROUND = "Play round"
PLAY_HALF = "Play half"
SIM_TO_END = "Simulate to the end of the map"
NEXT_MAP = "Next map"
FINISH_SERIES = "Finish series"
ROUND_PROMPT = "Round {number}: you are on {side}. Team scrip {scrip:,}."
SCORE_LINE = "{map} | {a} {a_score} - {b_score} {b} | Series {a_maps}-{b_maps}"
SERIES_WON = "Series won {score}!"
SERIES_LOST = "Series lost {score}."
STANDARD = "Standard"
BUY_LABEL = "Buy"
PLAN_LABEL = "Attack plan"
SETUP_LABEL = "Defense setup"
ULTS_LABEL = "Ultimates"
USE_ULTS = "Use when ready"
HOLD_ULTS = "Hold"
BUY_POLICY_LABEL = "Buy policy"
ULT_POLICY_LABEL = "Ultimate policy"

# opponent report
REPORT_KEY = "Opponent report"
REPORT_HEADING = "=== Analyst report: {name} ({tag}) | {region} | Reputation {rep} | CP {cp} ==="
REPORT_PLAYER = "  {handle:<14}{role:<10}avg {avg:<12}agents: {agents}"
REPORT_ATTACK = "  Attack habits: {plans}"
REPORT_DEFENSE = "  Defense habits: {setups}"
REPORT_MAPS = "  Their best maps vs you: {strong} | Your best maps vs them: {weak}"
REPORT_RESULTS = "  This season: {results}"
REPORT_NO_RESULTS = "no finished events yet"
REPORT_PLACE = "{event} {place}/{teams}"

# agent selection
LINEUP_HEADING = "Your agents on {map} (best mastery first):"
LINEUP_RESET = "Comfort picks"
LINEUP_INVALID = "Agents: {error}"
EXPECTED_COMP = "Expected {tag} agents: {agents}"
AGENT_OPTION = "{agent} ({role}) {mastery}"

# timeouts
TIMEOUT = "Timeout ({left} left)"
TIMEOUT_HINT = "Timeout now: +{bonus:.2f} form (grows with your losing streak)."

# circuit progress
EVENTS_HEADING = "Season {season} events"
EVENT_ROW_UPCOMING = "Upcoming (weeks {first}-{last})"
EVENT_ROW_RUNNING = "In progress: round {played}/{total}"
EVENT_ROW_DONE = "Finished"
STATUS_NOT_ENTERED = "Not qualified"
STATUS_ALIVE = "Still in: next {label} vs {opponent}"
STATUS_ALIVE_WAITING = "Still in (waiting for the next round)"
STATUS_OUT_BY = "Eliminated in {label} by {opponent} ({score})"
STATUS_OUT_AFTER = "Eliminated after {label}"
STATUS_PLACED = "Placed {place}/{teams}"
STATUS_CHAMPION = "Champion!"
STATUS_PENDING = "-"
BRACKET_HEADING = "{event}: {group}"
BRACKET_NONE = "No event in progress."
UPCOMING = "upcoming"

# market filters
SEARCH_PLACEHOLDER = "Search name"
ROLE_ANY = "Any role"
MAX_AGE_PLACEHOLDER = "Max age"
MIN_AVG_PLACEHOLDER = "Min avg"
MAX_WAGE_PLACEHOLDER = "Max wage"
CLEAR_FILTERS = "Clear"
MARKET_COUNT = "{shown} of {total} players (click a column header to sort)"

# navigation (side bar)
NAV_HOME = "Home"
NAV_INBOX = "Inbox"
NAV_SQUAD = "Squad"
NAV_TRANSFERS = "Transfers"
NAV_CONTRACTS = "Contracts"
NAV_COMPETITIONS = "Competitions"
CONTINUE = "Continue  >"
TOP_DATE = "{date}  |  Week {week}"
TOP_UNREAD = "  |  {count} unread"
TOP_MONEY = "Funds {funds:,}  |  Reputation {rep}"
PAGE_HOME = "Club overview"
PAGE_INBOX = "Inbox"
PAGE_SQUAD = "Squad"
PAGE_TRANSFERS = "Transfers and scouting"
PAGE_CONTRACTS = "Contracts"
PAGE_COMPETITIONS = "Competitions"
ACADEMY_TITLE = "Academy"

# home dashboard
HOME_THIS_WEEK = "This week"
HOME_EVENT = "Event: {event}"
HOME_STATUS = "Your team: {status}"
HOME_WINDOW = "{window}"
HOME_STANDING = "Circuit Points: {points} ({place} of {teams} in {region})"
HOME_FINANCES = "Finances"
HOME_FUNDS = "Funds: {funds:,}"
HOME_WAGES = "Wage bill: {wages:,} per month"
HOME_SQUAD = "Squad"
HOME_SQUAD_LINE = "Starters average {average} | {senior} senior players, {academy} in the academy"
HOME_NEWS = "Latest news"
HOME_NO_EVENT = "No event this week. Next: {event} (week {week})"

# competitions page
REGION_LABEL = "Region"
EVENTS_TITLE = "Season events"
CP_TITLE = "Circuit Points: {region}"
MATCHES_TITLE = "Matches"
STAGE_LINE = "Stage {index}/{stages}: {stage}  |  round {played}/{total}"
TEAM_IN = "In"
TEAM_OUT = "Out"
FINAL_STANDINGS = "Final"
NOT_STARTED = "Not started yet"

# player card
CARD_BIO = "Age {age} | {nation} | {region} | {roles}"
CARD_FREE = "Free agent"
CARD_CONTRACT = "{team} ({type}) | {wage:,} per month | until {end}"
CARD_ATTRIBUTES = "Attributes"
CARD_AVERAGE = "Average"
CARD_POTENTIAL = "Potential"
CARD_CONDITION = "Condition"
CARD_CONDITION_LINE = "  Form {form:+.2f} | Morale {morale} | Fatigue {fatigue}"
CARD_AGENTS = "Best agents"
CARD_EMPTY = "Select a player to see their profile."

# keyboard shortcuts
KEY_CONTINUE = "Continue day by day (press again to stop)"
KEY_TO_MATCH = "Continue to your next match"
KEY_PREVIOUS_PAGE = "Previous page"
KEY_NEXT_PAGE = "Next page"
KEY_PREVIOUS_TAB = "Previous list / region"
KEY_NEXT_TAB = "Next list / region"
KEY_BACK = "Back"
KEY_HELP = "Shortcuts"
KEY_QUIT = "Quit"
KEY_ADVANCE = "Play (round or half, by mode)"
KEY_TIMEOUT = "Tactical timeout"
KEY_TOGGLE_MODE = "Switch per round / per half"
KEY_PAGES = "Go to a page (side bar order)"
KEY_ENTER = "Press the focused button / pick the row"
KEY_FOCUS = "Move between controls"
KEY_SORT = "Sort the table (click again to reverse)"
KEY_HELP_TITLE_HUB = "Shortcuts: club"
KEY_HELP_TITLE_SERIES = "Shortcuts: match day"
KEY_HELP_CLOSE = "Esc, ? or Enter to close"
KEY_COLUMN = "Key"
KEY_ACTION_COLUMN = "Action"
STOP_HALTED = "Stopped."
STOP_MATCH = "Match played."
STOP_DAY = "A day has passed."
STOP_LIMIT = "Stopped after {days} days."
STOP_INBOX = "{count} new message(s) in your inbox: {subject}"
STOP_MATCH_DAY = "Match day: press Continue to play your match."

# finances page
NAV_FINANCES = "Finances"
PAGE_FINANCES = "Finances"
FIN_SUMMARY = (
    "Funds {funds:,}  |  Club value {value:,}  |  Fans {fans:,}  |  "
    "Monthly income {income:,} vs costs {costs:,}  |  {runway}"
)
FIN_STABLE = "Cash is not shrinking"
FIN_RUNWAY = "Cash lasts about {months} months"
FIN_RUNWAY_LONG = "Cash lasts more than 3 years"
FIN_LEDGER = "Income and expenses"
FIN_NOTES = "Finance director"
FIN_ALL_GOOD = "No concerns this month."
FIN_BUDGETS = "Budgets (wages and academy per month, transfers per season)"
FIN_AMOUNT = "Monthly amount"
FIN_AMOUNT_NEEDED = "Type a whole amount to move."
FIN_MOVE = "Move"
FIN_SPONSORS = "Sponsors ({used}/{slots} slots)"
FIN_OFFERS = "Offers waiting for you"
FIN_ACCEPT = "Accept sponsor"
FIN_DAY_SHOOT = "One-day shoot"
FIN_CAMPAIGN = "Campaign"
FIN_DECLINE = "Decline"
FIN_NOT_A_SHOOT = "Sponsor offers are accepted with 'Accept sponsor'."
FIN_SIGNED = "Signed {name}."
FIN_SHOOT_DONE = "Shoot done: {value:,} earned."
FIN_OFFER_SPONSOR = "Sponsorship"
FIN_OFFER_SHOOT = "Ad shoot"
FIN_OFFER_SPONSOR_DETAIL = "{months} months"
FIN_OFFER_SHOOT_DETAIL = (
    "{player} (fatigue {fatigue}): day +{day_fatigue} fatigue, campaign +{campaign_fatigue}"
    " fatigue and +{fans:,} fans"
)
FIN_WEEKS = "{weeks} wk"
FIN_NET = "Net"
FIN_NET_LABELS = ("this month", "last month", "this season", "last season")
FIN_CLAUSE_PLACE = "top {place} at {event}"
FIN_CLAUSE_REP = "reputation {rep}+"
FIN_LINES = {
    "subsidy": "League subsidy",
    "stipend": "Small-club support",
    "tickets": "Ticket sales (half share)",
    "streams": "Player streams",
    "staff": "Staff wages",
    "qualification": "Qualification bonuses",
    "sponsors": "Sponsors",
    "sponsor_bonus": "Sponsor bonuses",
    "shoots": "Advertising shoots",
    "merch": "Merchandise",
    "collections": "Event collections",
    "prizes": "Prize money",
    "wages": "Wages",
    "operations": "Operations",
    "travel": "Travel",
    "transfers": "Transfers and other",
}
FIN_BUDGET_NAMES = {
    "wages": "Wages (per month)",
    "transfers": "Transfers (season)",
    "academy": "Academy (per month)",
}
FIN_TAB_OVERVIEW = "Overview"
FIN_TAB_SPONSORS = "Sponsors"
FIN_TAB_BRANDS = "Brand market"
FIN_TAB_BUDGETS = "Budgets"
FIN_SPLIT = "Split the board's season pool (drag the handles)"
FIN_APPLY = "Apply split"
FIN_RESET = "Reset"
FIN_SPLIT_DONE = "Budgets updated."
FIN_ANY_TIER = "All tiers"
FIN_REQUEST = "Ask for sponsorship"
FIN_BRANDS = "Brands (requests this month: {used}/{limit})"
FIN_BRAND_ACTIVE = "Sponsoring you"
FIN_BRAND_WAIT = "Said no: {weeks} wk"
FIN_BRAND_OPEN = "Can ask"
FIN_REQUEST_YES = "{name} agreed! The sponsorship starts now."
FIN_REQUEST_NO = "{name} said no. You can ask again in {weeks} weeks."
BAR_WAGES = "Wages {amount:,}/month"
BAR_TRANSFERS = "Transfers {amount:,}"
BAR_ACADEMY = "Academy {amount:,}/month"
BAR_TOTAL = "Season pool {amount:,}"
BAR_HINT = "Drag a handle, or focus the bar: left/right moves it, up/down picks the other one."
BAR_LEFT = "Move handle left"
BAR_RIGHT = "Move handle right"
BAR_SWITCH = "Other handle"
LEAGUE_LINE = "{region} league reputation {rep} | subsidy {subsidy:,} per team (week 1)"
HOME_SPONSORS = "Sponsors: {count} | Fans: {fans:,} | Offers waiting: {offers}"

# ------------------------------------------------------------------ training page
NAV_TRAINING = "Training"
PAGE_TRAINING = "Training"
TRAIN_SQUAD = "Squad training plans"
TRAIN_STARTER = "Starter"
TRAIN_BENCH = "Bench"
TRAIN_ACADEMY = "Academy"
TRAIN_PLAN_FOR = "Plan for {name}"
TRAIN_NO_PLAYER = "Select a player"
TRAIN_FOCUS = "Attributes to work on (up to {count}; none = balanced):"
TRAIN_SPLIT = "Weekly split"
TRAIN_PRACTICE = "Practice"
TRAIN_REST = "Rest"
TRAIN_STREAM = "Stream"
TRAIN_BAR_HINT = (
    "Drag a handle, or focus the bar: left/right moves it, up/down picks the other one."
)
TRAIN_GROWTH_FOCUS = "Growth: chosen {focused}%"
TRAIN_GROWTH_OTHER = "others {other}%"
TRAIN_GROWTH_ALL = "Growth: all attributes {growth}%"
TRAIN_FATIGUE = "Fatigue: -{recovery} recovered, +{strain} from practice each week"
TRAIN_MORALE = "Morale +{bonus}/week"
TRAIN_STREAMING = "Streaming: {income:,} funds and {fans:,} fans a week"
TRAIN_PRESET_PROMPT = "Load a preset"
TRAIN_PRESETS = {
    "balanced": "Balanced",
    "mechanics": "Mechanics",
    "tactics": "Tactics",
    "teamwork": "Teamwork",
    "recovery": "Recovery",
    "content": "Content creator",
}
TRAIN_PRESET_LOADED = "Preset loaded into the editor; press Save plan to keep it."
TRAIN_APPLY = "Save plan"
TRAIN_APPLY_ALL = "Save for whole squad"
TRAIN_RESET = "Undo changes"
TRAIN_RESET_DONE = "Editor reset to the saved plan."
TRAIN_SAVED = "Training plan saved for {name}."
TRAIN_SAVED_ALL = "Training plan saved for every player."
TRAIN_TOO_MANY = "You can work on at most {count} attributes."
ATTRIBUTE_NAMES = {
    "aim": "Aim",
    "reflexes": "Reflexes",
    "game_sense": "Game sense",
    "positioning": "Positioning",
    "utility": "Utility",
    "clutch": "Clutch",
    "communication": "Communication",
    "mentality": "Mentality",
    "consistency": "Consistency",
}

# ------------------------------------------------------------------ head coach and analyst
KEY_DELEGATE = "Delegate to / take back from the head coach"
DELEGATE_OFF = "Delegate to head coach"
DELEGATE_ON = "Take back control"
DELEGATED = "You hand the match decisions to your head coach."
TAKEN_BACK = "You take the match decisions back from your head coach."
COACH_WORKING = "Your head coach is making the picks..."
COACH_IN_CHARGE = "Your head coach is calling the shots."
COACH_SUGGESTS = "Head coach suggests: {map}."
COACH_VETO = "Head coach: {action} {map}"
COACH_SIDE = "Head coach: start on {side} on {map}"
COACH_AGENTS = "Head coach picks: {agents}"
COACH_TIMEOUT = "Head coach calls a timeout after {losses} lost rounds."
VETO_STEP = "{team}: {action} {map}"
VETO_DECIDER = "Decider: {map}"
NO_ANALYST = (
    "No analyst on your staff: you know nothing about this opponent. Hire one on the Staff page."
)
REPORT_BY = "  Prepared by {analyst} (Power Analysis {power})"
REPORT_CONDITION = "  form {form:+.2f} morale {morale} fatigue {fatigue}"
REPORT_FORM = (
    "  Their recent series: {recent} | starters: form {form:+.2f}, morale {morale}, "
    "fatigue {fatigue}"
)
REPORT_OURS = "  Your starters: form {form:+.2f}, morale {morale}, fatigue {fatigue}"
EXPECTED_UNKNOWN = "No analyst: their likely agents are unknown."

# ------------------------------------------------------------------ staff page
NAV_STAFF = "Staff"
PAGE_STAFF = "Staff"
STAFF_ROLES = {
    "head_coach": "Head coach",
    "coach": "Coach",
    "analyst": "Analyst",
    "scout": "Scout",
}
STAFF_SKILL_NAMES = {
    "veto_pick": "Veto/Pick",
    "tactics": "Tactics",
    "feedback": "Feedback",
    "negotiation": "Negotiation",
    "ability_analysis": "Ability Analysis",
    "potential_analysis": "Potential Analysis",
    "power_analysis": "Power Analysis",
    "control_coaching": "Control Coaching",
    "judgment_coaching": "Judgment Coaching",
    "mental_coaching": "Mental Coaching",
}
GROUP_NAMES = {"control": "Control", "judgment": "Judgment", "mental": "Mental"}
STAFF_MINE = "Your staff (the three key skills of each role; select one for every skill)"
STAFF_MARKET = "Staff without a club"
STAFF_ANY_ROLE = "Rated for best role"
STAFF_SET_ROLE = "Change role"
STAFF_RELEASE = "Release"
STAFF_HIRE = "Hire as"
STAFF_SUMMARY = "Slots: {filled} | Staff wages {bill:,}/month | Coaching: {coaching}"
STAFF_MISSION = "Scout {scout} is watching {player}: report in {weeks} week(s)"
STAFF_NO_MISSIONS = (
    "No scouting missions. Pick a player on the Transfers page and press Send scout."
)
STAFF_HIRED = "Hired {name} as {role}."
STAFF_RELEASED = "Released {name} (paid {paid:,})."
STAFF_ROLE_SET = "{name} is now your {role}."

# ------------------------------------------------------------------ development hub
NAV_DEVELOPMENT = "Development"
PAGE_DEVELOPMENT = "Development hub"
DEV_TITLE = "Coaches' report for {label}: change since the month before"
DEV_FIRST_MONTH = "the first month (report after the first wage day)"
DEV_NO_COACHES = (
    "No coaches on your staff: nobody reports on player development. "
    "Hire coaches on the Staff page."
)
DEV_NOTES = "Coaches' notes"
DEV_WAITING = "The first report comes at the end of the month."
DEV_COACH = "{name} ({group}):"
DEV_IMPROVED = "  {player} improved {change:+.2f} (best: {attribute} {best:+.2f})"
DEV_DECLINED = "  {player} declined {change:+.2f} (worst: {attribute} {worst:+.2f})"
DEV_UP = "improving"
DEV_DOWN = "declining"
DEV_FLAT = "steady"

# ------------------------------------------------------------------ scouting in the market
SEND_SCOUT = "Send scout"
SCOUT_NEGOTIATES = "Scout negotiates"
SCOUT_SENT = "{scout} will report on {player} in {weeks} week(s)."
NO_IDLE_SCOUT = "No free scout: every scout is busy or you have none."
KNOWLEDGE_LINE = "Known: ability {ability}%, potential {potential}% (scout to narrow the ranges)"
HOME_NEXT = "Next opponent"
HOME_NO_OPPONENT = "No match scheduled yet."
HOME_OPPONENT = "{name} ({tag}) | recent: {recent} | form {form:+.2f}, fatigue {fatigue}"
TRAIN_COACHING = "Coaching bonus: control +{control}%, judgment +{judgment}%, mental +{mental}%"
STAFF_CARD_EMPTY = "Select a staff member to see every skill."
STAFF_CARD_BIO = "{role} | age {age} | wage {wage:,}/month"
STAFF_CARD_SKILLS = "Skills"
STAFF_CARD_ROLES = "Rating in each role"
STAFF_CARD_USED = "* used by the current role"

# ------------------------------------------------------------------ schedule page
NAV_SCHEDULE = "Schedule"
PAGE_SCHEDULE = "Schedule"
SCHED_PREVIOUS = "< Previous month"
SCHED_NEXT = "Next month >"
SCHED_TODAY = "This week"
SCHED_TITLE = "{month} {season}"
SCHED_WIN = "W"
SCHED_LOSS = "L"
SCHED_RESULT = "{verdict} {score} {tag}"
SCHED_MATCH = "Match vs {tag}"
SCHED_KINDS = {
    "event_start": "{event} starts",
    "event_end": "{event} ends",
    "match": "Match",
    "match_day": "Match day",
    "result": "Result",
    "window_open": "Window opens",
    "window_close": "Window closes",
    "wages": "Wage day",
    "subsidy": "League subsidy",
    "contract_notice": "Contract notices",
    "contracts": "Contract decisions",
    "season_close": "Season close",
    "intake": "Youth intake",
    "season_end": "Season ends",
}
SCHED_LEGEND_TITLE = "Legend:"
SCHED_LEGEND_TODAY = " this week "
SCHED_LEGEND_EVENT = " event days "
SCHED_LEGEND_MATCH = "matches"
SCHED_LEGEND_WINDOW = "transfer window"
SCHED_DAY_TITLE = "{day} (week {week})"
SCHED_DURING = "During {event}"
SCHED_NOTHING = "  Nothing scheduled."
SCHED_PICK_DAY = "Move over a day to see what happens on it."

# ------------------------------------------------------------------ club page
NAV_CLUB = "Club"
PAGE_CLUB = "Club"
CLUB_MINE = "My club"
CLUB_PICK = "Choose a club"
CLUB_PROFILE = "Club profile"
CLUB_ROSTER = "Squad (other clubs' ratings are what your scouts know)"
CLUB_HEADER = "{name} ({tag})"
CLUB_REGION = "{region} league | reputation {rep} | fans {fans:,}"
CLUB_STANDING = "Circuit points {points} ({place} of {teams} in {region})"
CLUB_VALUE = "Club value {value:,}"
CLUB_TROPHIES = "Trophies"
CLUB_NO_TROPHIES = "  None yet"
CLUB_SEASON = "This season"
CLUB_BEST = "Best players"
CLUB_BEST_LINE = "  {handle} ({role}, {age}) average {average}"
CLUB_STAFF = "Head coach: {coach} | Analyst: {analyst}"
CLUB_SPONSORS = "Sponsors: {names}"
CLUB_STYLE = "Playstyle"
CLUB_STYLE_LINE = "  {label:<16}{bar} {value}%"
CLUB_STYLE_NAMES = {"aggression": "Aggression", "tempo": "Tempo", "utility_reliance": "Utility use"}
CLUB_RECENT = "Recent series: {recent}"
CLUB_NONE = "none"
CLUB_OPEN_HINT = "Press Enter on a team in Competitions to open its club page."

# ------------------------------------------------------------------ home page
HOME_NEXT_MATCH = "Next match"
HOME_NEXT_LINE = "{event}: vs {name} ({tag}) on {day}"
HOME_NEXT_EVENT = "Next event: {event} starts {day}"
HOME_RECENT = "Recent results"
HOME_RESULT_LINE = "{day}  {verdict} {score} vs {tag} ({event})"
HOME_NO_RESULTS = "No matches played yet."
HOME_STANDINGS = "Standings ({region})"
HOME_TODO = "To do"
HOME_TODO_NONE = "Nothing needs your attention."
HOME_TODO_OFFERS = "{count} sponsor offer(s) waiting (Finances)"
HOME_TODO_SHOOTS = "{count} shoot request(s) waiting (Finances)"
HOME_TODO_CONTRACTS = "{count} contract(s) end this season (Contracts)"
HOME_TODO_STAFF = "No {role} on your staff (Staff)"
HOME_TODO_SCOUTS = "{count} scout(s) free for a mission (Transfers)"
HOME_TODO_TIRED = "Tired starters: {names} (Training)"
HOME_TODO_WINDOW = "Transfer window open until {day}"
HOME_CLUB = "Club"
HOME_CONDITION = "Squad condition"
HOME_CONDITION_LINE = (
    "Starters: average {average} | form {form:+.2f} | morale {morale} | fatigue {fatigue}"
)
HOME_COMING_UP = "Coming up (next 2 weeks)"
HOME_NOTHING_SOON = "Nothing in the next two weeks."
HOME_STAFF_BILL = "Staff wages: {bill:,} per month"

# ------------------------------------------------------------------ inbox
MAIL_FOLDERS = "Folders"
MAIL_ALL = "Inbox"
MAIL_UNREAD_FOLDER = "Unread"
MAIL_FOLDER_NAMES = {
    "guide": "Guide",
    "matches": "Matches",
    "competitions": "Competitions",
    "transfers": "Transfers",
    "scouting": "Scouting",
    "finances": "Finances",
    "staff": "Staff",
    "development": "Development",
    "club": "Club",
}
MAIL_LIST_TITLE = "{folder} ({count})"
MAIL_UNREAD = "Mark unread"
MAIL_DELETE = "Delete"
MAIL_ALL_READ = "Mark all read"
MAIL_EMPTY = "Select a message to read it."
MAIL_FROM = "From: {sender}"
MAIL_TO = "To: Manager, {team}"
MAIL_DATE = "Received: {date} (week {week})"
MAIL_FOLDER = "Folder: {folder}"
STAFF_TAB_MINE = "Your staff"
STAFF_TAB_MARKET = "Staff market"
COMP_TAB_CIRCUIT = "Circuit"
COMP_TAB_EVENT = "Event standings and matches"

# ------------------------------------------------------------------ board and jobs
STOP_FIRED = "You have been dismissed. Choose your next club."
JOB_TITLE = "Clubs that want you"
JOB_TEXT = (
    "Manager reputation {reputation} | clubs managed {clubs} | titles {titles}. "
    "Pick a club to continue your career there."
)
JOB_ACCEPT = "Take the job"
JOB_TAKEN = "You are the new manager of {name}."
CLUB_BOARD = "Board confidence and season goals"
CLUB_MANAGER = "Manager reputation {reputation} | titles {titles} | clubs managed {clubs}"
HOME_BOARD = "Board: {confidence} ({mood})"
HOME_TODO_BOARD = "The board is worried: {goal} (Club)"

# ------------------------------------------------------------------ guide
NAV_GUIDE = "Guide"
PAGE_GUIDE = "Guide"
GUIDE_TOPICS = "Topics"
GUIDE_KEYS = "Keyboard shortcuts"
GUIDE_FROM = "From your {sender}"
GUIDE_HINTS_ON = "Page hints: on"
GUIDE_HINTS_OFF = "Page hints: off"
HINT = "Tip: {text}"
