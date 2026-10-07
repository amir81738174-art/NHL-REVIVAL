"""Economy constants in one place, so balance changes do not touch game logic.

Balance target (economy v2, see docs/ECONOMY.md and scripts/economy_sim.py): a player who plays
1.5 hours a day (~33 matches) reaches a line of six 70+ cards at +2/+3 right at the end of the
14-day event. Coins are always slightly short; card XP sets the pace of upgrades.
"""

from __future__ import annotations

STARTING_COINS = 300
STARTER_MAX_OVR = 67  # starter line: one card per position, base OVR <= this value

# Match rewards (coins)
COINS_WIN = 28
COINS_OT_LOSS = 18
COINS_LOSS = 15
COINS_PER_GOAL = 2
COINS_GOALS_CAP = 3
FRIENDLY_MULTIPLIER = 0.5

# Daily bonus: the first N rewarded matches of a day give x2 coins and x2 card XP.
# The day starts at midnight Moscow time. There is no hard daily cap on rewards.
DAILY_BONUS_MATCHES = 15
DAILY_BONUS_MULTIPLIER = 2
DAILY_RESET_UTC_OFFSET_HOURS = 3

# Card XP: every card in the line gets XP for a rewarded match.
XP_PER_MATCH = 1
XP_PER_WIN = 1

# Event "First Line: NHL vs KHL" points per match
EVENT_POINTS_WIN = 10
EVENT_POINTS_OT_LOSS = 5
EVENT_POINTS_LOSS = 3

# Rating
ELO_K = 32
START_RATING = 1000

# Packs
PACK_SIZES = {"standard": 3, "single": 1, "cap_hit": 5, "steampunk": 1, "haunted": 3}
STANDARD_PACK_SIZE = PACK_SIZES["standard"]
STANDARD_PACK_PRICE = 1000
SINGLE_PACK_PRICE = 380
FREE_PACK_AFTER_MATCHES = 3
# (min_ovr, max_ovr, weight) for picking cards in a pack
STANDARD_PACK_ODDS: tuple[tuple[int, int, int], ...] = (
    (0, 67, 60),
    (68, 70, 30),
    (71, 72, 8),
    (73, 99, 2),
)
# Chance for each card of a coin pack (single / standard / free) to be a Team of the Week card.
# The guaranteed card is never replaced. Cap Hit packs use CAP_HIT_PACK_ODDS instead.
TOTW_PACK_CHANCE = 0.01
# Every N-th card from packs is a guaranteed card of GUARANTEE_MIN_OVR+ for the weakest slot.
GUARANTEE_EVERY_CARDS = 9
GUARANTEE_MIN_OVR = 70

# Card upgrades: index = current level. Both coins and accumulated card XP are required.
UPGRADE_COSTS = (400, 700, 1100, 1700, 2500)
UPGRADE_XP = (130, 380, 860, 1500, 2600)
MAX_LEVEL = 5


def quick_sell_price(base_ovr: int, level: int) -> int:
    return max(25, 25 + (base_ovr - 65) * 10) + level * 40


# Daily trophies (like Starr Drops): each of the first TROPHIES_PER_DAY rewarded wins of the
# day gives one. (code, title, weight per mille, reward kind, reward value)
TROPHIES_PER_DAY = 6
TROPHY_TABLE: tuple[tuple[str, str, int, str, object], ...] = (
    ("rare", "Редкий", 600, "coins", (60, 100)),
    ("super_rare", "Сверхредкий", 280, "pack", "single"),
    ("epic", "Эпический", 90, "pack", "standard"),
    ("mythic", "Мифический", 25, "card", "first_line"),
    ("legendary", "Легендарный", 5, "card", "totw"),
    ("cap_hit", "Золотой контракт", 3, "card", "cap_hit"),
)

# Team of the Week: the top players by ranked wins of the past week (Mon 00:00 MSK) get a card.
TOTW_TOP_PLAYERS = 3
TOTW_MIN_WINS = 10

# Prediction Pass: free predictions on real NHL/KHL games (winner incl. OT/shootout).
PREDICTION_CORRECT = 2
PREDICTION_WRONG = -3
PREDICTION_WINDOW_HOURS = 36
# A Prediction Pass season lasts two FACEOFF Pass seasons (56 days). (code, start, end) in UTC.
PREDICTION_SEASONS: tuple[tuple[str, str, str], ...] = (
    ("pp1", "2026-10-03T21:00:00+00:00", "2026-11-28T21:00:00+00:00"),
)
PREDICTION_SEASON_DAYS = 56
# (points needed, reward kind, value). Reached levels are kept even if points drop later.
# ~11 real games a day: at 65 % accuracy a player who predicts most games gets ~150 points.
PASS_LEVELS: tuple[tuple[int, str, object], ...] = (  # a Prediction Pass card every 2 levels
    (20, "coins", 200),
    (40, "card", "prediction_pass"),
    (60, "pack", "single"),
    (80, "card", "prediction_pass"),
    (100, "coins", 400),
    (120, "card", "prediction_pass"),
    (140, "pack", "standard"),
    (160, "card", "prediction_pass"),
    (180, "coins", 500),
    (200, "card", "prediction_pass"),
)


# --- FACEOFF Pass (free track) and FACEOFF Pass+ (track of FACEOFF+ members) ---
# (code, title, start, end) in UTC. Season 1 «Первый лёд»: 05.10 00:00 MSK - 02.11 00:00 MSK.
NHL_PASS_SEASONS: tuple[tuple[str, str, str, str], ...] = (
    ("s1", "Первый лёд", "2026-10-04T21:00:00+00:00", "2026-11-01T21:00:00+00:00"),
)
SEASON_COLLECTION = {"s1": "first_ice"}
PASS_LEVEL_XP = 1400  # quests give most pass XP, matches the rest
PASS_MAX_LEVEL = 30
PASS_XP_MATCH = 10
PASS_XP_WIN = 10
PASS_XP_TROPHY = 15
PASS_XP_PREDICTION = 5  # per correct prediction


def pass_reward(track: str, level: int) -> tuple[str, object]:
    """Reward of a pass level: free track is modest, Pass+ gives more, never stronger cards."""
    if track == "free":
        if level == PASS_MAX_LEVEL:
            return "card", "season"
        if level % 5 == 0:
            return "pack", "single"
        return "coins", 80
    if level in (10, 20, 30):
        return "card", "season"
    if level % 5 == 0:
        return "pack", "standard"
    if level % 2 == 0:
        return "lineup_xp", 100
    return "coins", 250


# --- FACEOFF+ subscription (like GTA+): every part of the game a little better -----------------
PLUS_PRICE_RUB = 1000

# Public launch: before it everyone except admins sees a countdown (5 October 00:00 MSK).
LAUNCH_AT = "2026-10-04T21:00:00+00:00"

# --- Trophies (like Brawl Stars): earned by every card of the line separately -----------------
# Only rewarded ranked matches change trophies. The higher a card is, the less a win gives and
# the more a loss takes. (from trophies, win, loss); an OT/shootout loss takes half.
TROPHY_MAX = 1000
TROPHY_BANDS: tuple[tuple[int, int, int], ...] = (
    (0, 10, 0),
    (50, 10, 1),
    (100, 9, 2),
    (200, 9, 3),
    (300, 8, 4),
    (400, 8, 5),
    (500, 7, 6),
    (600, 6, 7),
    (700, 5, 8),
    (800, 4, 9),
    (900, 3, 10),
)
# After every FACEOFF Pass season each card loses 20 % of its trophies, paid out as coins.
TROPHY_RESET_SHARE = 0.2
TROPHY_RESET_COINS_PER_TROPHY = 1


def trophy_band(trophies: int) -> tuple[int, int]:
    """(win gain, loss) for a card with this many trophies."""
    win, loss = TROPHY_BANDS[0][1:]
    for start, band_win, band_loss in TROPHY_BANDS:
        if trophies >= start:
            win, loss = band_win, band_loss
    return win, loss


def trophy_delta(trophies: int, won: bool, overtime: bool = False) -> int:
    win, loss = trophy_band(trophies)
    if won:
        return min(win, TROPHY_MAX - trophies)
    lost = loss // 2 if overtime else loss
    return -min(lost, trophies)


# --- Card trades (several for several, to a Telegram ID) ------------------------------------
# A card can be traded after its owner has played TRADE_MIN_MATCHES matches since getting it;
# the new owner waits again. Card points reset to 0 on a trade, level and XP stay.
TRADE_MIN_MATCHES = 30
TRADE_MAX_CARDS = 5  # per side: e.g. five mid cards for one top card
TRADE_OFFER_HOURS = 24
TRADE_LOCKED_COLLECTIONS = (
    "nhl_make",
    "steampunk_craft",
    "newsmaker",
    "career",
    "achievements",
)  # personal rewards: referral pass, contributors
# Event collections that cannot be traded while their event runs (UTC end; tradable after it).
HALLOWEEN_EVENT_END = "2026-11-01T21:00:00+00:00"  # 02.11 00:00 MSK
TRADE_LOCKED_UNTIL: dict[str, str] = {
    "haunted_ice": HALLOWEEN_EVENT_END,
    "haunted_ice_legend": HALLOWEEN_EVENT_END,
}
# Card rewards from these collections never repeat a card the player already has.
NO_DUPLICATE_COLLECTIONS = ("haunted_ice",)

# --- Referral pass: rewards for friends who joined by your link and played ------------------
# A friend counts after REFERRAL_QUALIFY_MATCHES rewarded ranked matches (friendlies do not
# count, so alt accounts playing each other are not enough); the friend then gets a pack too.
REFERRAL_QUALIFY_MATCHES = 5
REFERRAL_FRIEND_REWARD: tuple[str, object] = ("pack", "standard")
REFERRAL_JOIN_WINDOW_HOURS = 24  # only a fresh account can be attached to an inviter
MCKENNA = "nhl_make:NHL_TORONTO_92_MCKENNA"
MAGGIO = "nhl_make:NHL_NY_ISLANDERS_71_MAGGIO"
AHO = "nhl_make:NHL_CAROLINA_20_AHO"
# Cards for helping develop the bot: Telegram id of the giver -> the card he hands out
# (level 0, once per recipient). Nobody else can obtain these cards.
CONTRIBUTOR_CARD_GIVERS: dict[int, str] = {8621326081: AHO}
# FACEOFF Make cards by EPSTEIN for joining our Telegram channel / chat (once per player).
GEEKIE = "nhl_make:NHL_BOSTON_39_GEEKIE"
MOROZOV = "nhl_make:KHL_SPARTAK_0_MOROZOV"
# kind -> (title, @username or -100id, card). Empty chat = this reward is hidden.
# The bot must be an admin of the channel and a member of the chat to check membership.
SOCIAL_CARDS: dict[str, tuple[str, str, str]] = {
    "channel": ("Канал FACEOFF", "@nexcoreteam", GEEKIE),
    "chat": ("Чат FACEOFF", "@nhl_card", MOROZOV),
}
SOCIAL_PING_DAYS = 5
# --- Community event: the whole chat writes 100 000 messages in 14 days, every player of the
# bot gets each reached step (also players who join later). 02.11 00:00 - 16.11 00:00 MSK.
COMMUNITY_START = "2026-11-01T21:00:00+00:00"
COMMUNITY_END = "2026-11-15T21:00:00+00:00"
COMMUNITY_GRACE_DAYS = 7  # new players still get the reached steps for a week after the end
COMMUNITY_GAP_SECONDS = 3
COMMUNITY_CARD: str | None = None  # exclusive card of the last step (set once designed)
# (messages, rewards)
COMMUNITY_STEPS: tuple[tuple[int, tuple[tuple[str, object], ...]], ...] = (
    (10_000, (("coins", 1000),)),
    (25_000, (("pack", "standard"),)),
    (50_000, (("card", "first_line"), ("coins", 1000))),
    (75_000, (("card", "totw"), ("pack", "standard"))),
    (100_000, (("community_card", None), ("coins", 2000), ("plus", 7))),
)
# Daily top-3 of our chat by messages (Moscow day). A message counts if it has 3+ characters
# (or media) and comes CHAT_TOP_GAP_SECONDS after the author's previous counted one.
CHAT_TOP_MIN_MESSAGES = 10
CHAT_TOP_GAP_SECONDS = 15
# place -> rewards (loot kinds)
CHAT_TOP_REWARDS: dict[int, tuple[tuple[str, object], ...]] = {
    1: (("pack", "standard"), ("coins", 300)),
    2: (("pack", "single"), ("coins", 200)),
    3: (("pack", "single"), ("coins", 100)),
}  # reminder to players without both cards: first one to everyone
# (friends, rewards). kinds: coins, pack, card (collection), template ((id, level)), plus (days)
REFERRAL_LEVELS: tuple[tuple[int, tuple[tuple[str, object], ...]], ...] = (
    (1, (("coins", 500),)),
    (2, (("pack", "standard"),)),
    (3, (("card", "first_line"),)),
    (5, (("card", "totw"), ("coins", 1000))),
    (7, (("plus", 7),)),
    (10, (("template", (MCKENNA, 2)),)),
    (13, (("card", "cap_hit"),)),
    (15, (("plus", 30),)),
    (18, (("pack", "cap_hit"),)),
    (21, (("card", "totw"), ("coins", 3000))),
    (25, (("pack", "cap_hit"), ("card", "cap_hit"))),
    (30, (("template", (MAGGIO, 5)), ("plus", 30), ("coins", 5000))),
)

# Paid Cap Hit pack: goes on sale in the middle of FACEOFF Pass season 1 and stays until its end.
# 5 cards: the first is always Cap Hit, each of the other 4 rolls (collection, weight) below,
# so more than one Cap Hit card is possible. Payments are not connected yet («Доступно позже»).
CAP_HIT_PACK_PRICE_RUB = 250
CAP_HIT_PACK_SALE = ("2026-10-18T21:00:00+00:00", "2026-11-01T21:00:00+00:00")  # 19.10–02.11 MSK
CAP_HIT_PACK_ODDS: tuple[tuple[str, int], ...] = (("cap_hit", 10), ("totw", 25), ("default", 65))
PLUS_DAYS = 30
PLUS_MONTHLY_COINS = 2500
PLUS_COINS_MULTIPLIER = 1.25  # match coins
PLUS_CARD_XP_MULTIPLIER = 1.25
PLUS_PASS_XP_MULTIPLIER = 1.2
PLUS_DAILY_BONUS_MATCHES = 20  # instead of DAILY_BONUS_MATCHES
PLUS_TROPHIES_PER_DAY = 8  # instead of TROPHIES_PER_DAY
PLUS_RARE_TROPHY_MULTIPLIER = 1.5  # weight of epic and better trophies
PLUS_SHOP_DISCOUNT = 0.15
PLUS_PREDICTION_SHIELDS_PER_DAY = 1  # first wrong pick of a day costs 0 points


# --- Event «NHL vs KHL»: personal milestones and the side result ---------------------------
# (personal event points, reward kind, value). ~220 points a day at 1.5 hours of play.
EVENT_MILESTONES: tuple[tuple[int, str, object], ...] = (
    (200, "coins", 150),
    (600, "pack", "single"),
    (1200, "coins", 300),
    (2000, "pack", "standard"),
    (3000, "card", "first_line"),
)
EVENT_MIN_POINTS_FOR_SIDE_REWARD = 100
# Cards come one by one: each is its own «Одна карточка» pack (counts toward the 70+ guarantee).
EVENT_WIN_SIDE_CARDS = 10
EVENT_LOSE_SIDE_CARDS = 5
EVENT_WIN_SIDE_REWARD = (("pack", "single"),) * EVENT_WIN_SIDE_CARDS + (("coins", 1000),)
EVENT_LOSE_SIDE_REWARD = (("pack", "single"),) * EVENT_LOSE_SIDE_CARDS + (("coins", 500),)
# Active players (EVENT_ACTIVE_POINTS+ personal points) get a bonus on top of the side reward.
EVENT_ACTIVE_POINTS = 1000
EVENT_WIN_ACTIVE_BONUS = (("card", "first_line"), ("coins", 1000))
EVENT_LOSE_ACTIVE_BONUS = (("pack", "single"), ("coins", 500))
EVENT_TOP_PER_SIDE = 3  # best contributors of each side also get a TOTW card and coins
EVENT_TOP_REWARD = (("card", "totw"), ("coins", 1000))

# --- Quests (like Brawl Stars): random daily and weekly, fixed mega quests per season --------
# (code, title, metric, target, pass XP, coins)
DAILY_QUESTS: tuple[tuple[str, str, str, int, int, int], ...] = (
    ("d_play", "Сыграй {n} матчей", "matches", 5, 120, 40),
    ("d_win", "Одержи {n} победы", "wins", 3, 150, 50),
    ("d_goals", "Забей {n} голов", "goals", 8, 120, 40),
    ("d_shutout", "Выиграй всухую", "shutouts", 1, 200, 60),
    ("d_big", "Выиграй с разницей 3+", "big_wins", 1, 150, 50),
    ("d_ot", "Выиграй в ОТ или по буллитам", "ot_wins", 1, 180, 60),
    ("d_rival", "Победи {n} соперников из другой лиги", "rival_wins", 2, 150, 50),
    ("d_pick", "Сделай {n} прогноза на реальные матчи", "predictions", 3, 100, 30),
    ("d_correct", "Угадай {n} исхода реальных матчей", "correct_predictions", 2, 150, 50),
    ("d_trophy", "Получи {n} трофея дня", "trophies", 3, 120, 40),
    ("d_friendly", "Сыграй товарищеский матч с другом", "friendly_matches", 1, 150, 50),
    ("d_with", "Сыграй {n} матча с {player} в звене", "play_with", 3, 150, 50),
    ("d_scorer", "Забей {n} гола игроком {player}", "goals_by", 2, 180, 60),
)
WEEKLY_QUESTS: tuple[tuple[str, str, str, int, int, int], ...] = (
    ("w_play", "Сыграй {n} матчей", "matches", 40, 500, 150),
    ("w_win", "Одержи {n} побед", "wins", 20, 600, 200),
    ("w_goals", "Забей {n} голов", "goals", 60, 500, 150),
    ("w_shutout", "Выиграй {n} матча всухую", "shutouts", 3, 600, 200),
    ("w_rival", "Победи {n} соперников из другой лиги", "rival_wins", 10, 500, 150),
    ("w_correct", "Угадай {n} исходов реальных матчей", "correct_predictions", 10, 500, 150),
    ("w_upgrade", "Улучши карточки {n} раза", "upgrades", 3, 400, 100),
    ("w_packs", "Открой {n} пака или карточки", "packs", 3, 400, 100),
    ("w_trophy", "Получи {n} трофеев дня", "trophies", 20, 500, 150),
    ("w_ot", "Выиграй {n} матча в ОТ или по буллитам", "ot_wins", 3, 500, 150),
    ("w_friendly", "Выиграй {n} товарищеских матча", "friendly_wins", 3, 500, 150),
    ("w_with", "Одержи {n} побед с {player} в звене", "wins_with", 10, 600, 200),
    ("w_scorer", "Забей {n} голов игроком {player}", "goals_by", 8, 600, 200),
)
# Metrics bound to one player (a card template the user owns).
PLAYER_QUEST_METRICS = ("play_with", "wins_with", "goals_by")
# Mega quests: the whole FACEOFF Pass season.
# (code, title, metric, target, pass XP, reward kind, value)
MEGA_QUESTS: tuple[tuple[str, str, str, int, int, str, object], ...] = (
    ("m_wins", "Одержи {n} побед за сезон", "wins", 150, 2000, "card", "totw"),
    (
        "m_correct",
        "Угадай {n} исходов за сезон",
        "correct_predictions",
        60,
        1500,
        "pack",
        "standard",
    ),
    ("m_goals", "Забей {n} голов за сезон", "goals", 400, 1500, "card", "first_line"),
)
DAILY_QUEST_COUNT = 3
WEEKLY_QUEST_COUNT = 5
PLUS_DAILY_QUEST_COUNT = 4  # FACEOFF+: one more daily quest


# --- partner event FACEOFF x ICE Cards -----------------------------------------------------------
# Started by an admin with /ice_on (off by default). Progress is exchanged by Telegram ID.
PARTNER_EVENT_CODE = "faceoff-ice-1"
PARTNER_EVENT_TITLE = "FACEOFF & ICE Cards"
PARTNER_EVENT_START = "2026-10-05T14:00:00+00:00"  # 05.10 17:00 MSK
PARTNER_EVENT_END = "2026-10-26T21:00:00+00:00"  # 27.10 00:00 MSK
PARTNER_EVENT_MATCHES = 10  # in each bot
PARTNER_EVENT_CARD = "newsmaker:NHL_BOSTON_91_ZADOROV"
PARTNER_EVENT_PARTNER_CARD = "Никита Задоров · 95 · ICE Cards"


# --- Halloween event «Haunted Ice: Туман над ареной» (18.10–02.11) --------------------------------
# The whole server fights one boss per act: every goal deals 1 damage, a win over the boss team 5.
HW_CODE = "haunted_ice_2026"
HW_TITLE = "Haunted Ice: Туман над ареной"
HW_START = "2026-10-18T00:00:00+00:00"  # 18.10 03:00 MSK, right after NHL vs KHL
# (act, name, boss, ends at UTC, boss team OVR)
HW_ACTS: tuple[tuple[int, str, str, str, int], ...] = (
    (1, "Туман", "Призрачный вратарь", "2026-10-23T00:00:00+00:00", 72),
    (2, "Ведьмин лёд", "Ведьмина тройка", "2026-10-28T00:00:00+00:00", 75),
    (3, "Всадник", "Всадник без шлема", HALLOWEEN_EVENT_END, 78),
)
# Final night 31.10 (MSK): the Fog King, double candles, damage leaderboard.
HW_FINAL = ("2026-10-30T21:00:00+00:00", "2026-10-31T21:00:00+00:00")
HW_FINAL_BOSS, HW_FINAL_OVR = "Король Тумана", 80
HW_BOSS_ART = {1: "ghost", 2: "witches", 3: "horseman", 4: "king"}
HW_BOSS_FIGHTS_PER_DAY = 10
HW_HP_PER_PLAYER = 350  # boss HP = this × players active in the 3 days before the act
HW_HP_MIN = 3000
HW_DAMAGE_WIN = 5  # extra damage for beating the boss team
HW_MIN_DAMAGE = 30  # to share the act reward
HW_BOSS_MULT = 2  # candles in boss fights
HW_FINAL_MULT = 2  # candles on the final night
HW_RAGE_MULT = 1.5  # candles after the act boss is down, until the act ends
# single cards for the act: (boss killed, boss escaped); cards come one by one
HW_ACT_CARDS = {1: (3, 1), 2: (5, 2), 3: (8, 4)}
# personal track by candles earned (not spent)
HW_TRACK: tuple[tuple[int, str, object], ...] = (
    (150, "coins", 150),
    (400, "pack", "single"),
    (700, "coins", 300),
    (1000, "card", "haunted_ice"),
    (1400, "coins", 400),
    (1800, "pack", "standard"),
    (2300, "coins", 500),
    (2800, "card", "haunted_ice"),
    (3400, "pack", "standard"),
    (4200, "card", "haunted_ice"),
)
# daily free chest «Кошелёк или жизнь»: (weight, kind, value)
HW_CHEST: tuple[tuple[int, str, object], ...] = (
    (70, "coins", (80, 150)),
    (20, "candles", 30),
    (8, "pack", "single"),
    (2, "card", "haunted_ice"),
)
HW_FINAL_TOP_LEGEND = 10  # Hellebuyck 79
HW_FINAL_TOP_CARD = 100  # places 11–100: a Haunted Ice card
HW_FINAL_WIN_COINS = 300  # everyone who beat the Fog King at least once
HW_LEGEND_TEMPLATE = "haunted_ice_legend:NHL_WINNIPEG_37_HELLEBUYCK"
# Halloween early access: 3 different Haunted Ice cards + 2 Fog packs, on sale a week early.
# The Fog pack exists only in this bundle: 3 cards (each Haunted Ice / TOTW / usual, no guarantee)
# and candles; it opens when the event starts.
HW_BUNDLE_PRICE_RUB = 800
HW_BUNDLE_SALE = ("2026-10-10T21:00:00+00:00", HALLOWEEN_EVENT_END)  # 11.10 00:00 MSK – 02.11
HW_BUNDLE_CARDS = 3
HW_BUNDLE_PACKS = 2
HW_PACK_ODDS: tuple[tuple[str, int], ...] = (("haunted_ice", 20), ("totw", 3), ("default", 77))
HW_PACK_CANDLES = 150


# --- «Путь в Зал славы»: career points = every card point ever won (never lost) --------------
# Hidden until the release (06.10 14:30 МСК); points keep counting before it, rewards wait.
CAREER_START = "2026-10-06T11:30:00+00:00"
CAREER_RANKS: tuple[tuple[int, str], ...] = (
    (0, "Дворовый лёд"),
    (2_000, "Юниор"),
    (5_000, "Фарм-клуб"),
    (15_000, "Основа"),
    (30_000, "Капитан"),
    (50_000, "Звезда"),
    (80_000, "Легенда"),
    (100_000, "Зал славы"),
)
# (career points, kind, value): coins | singles (cards one by one) | pack (3-card packs) |
# totw | exclusive (career card template id, untradable)
CAREER_STEPS: tuple[tuple[int, str, object], ...] = (
    (500, "coins", 100),
    (1_000, "singles", 1),
    (1_500, "coins", 150),
    (2_000, "singles", 1),
    (3_000, "coins", 200),
    (4_000, "pack", 1),
    (5_000, "exclusive", "career:KHL_METALLURG_22_ISKHAKOV"),
    (6_000, "coins", 250),
    (7_500, "singles", 2),
    (9_000, "coins", 300),
    (10_000, "pack", 1),
    (12_500, "totw", 1),
    (15_000, "exclusive", "career:NHL_TAMPA_BAY_38_HAGEL"),
    (17_500, "coins", 400),
    (20_000, "singles", 3),
    (22_500, "coins", 500),
    (25_000, "pack", 1),
    (30_000, "exclusive", "career:KHL_CSKA_89_NESTEROV"),
    (35_000, "coins", 600),
    (40_000, "totw", 1),
    (45_000, "pack", 1),
    (50_000, "exclusive", "career:NHL_COLUMBUS_43_NICHUSHKIN"),
    (57_500, "coins", 800),
    (65_000, "singles", 5),
    (72_500, "pack", 2),
    (80_000, "exclusive", "career:KHL_SKA_1_IVANOV"),
    (87_500, "coins", 1000),
    (95_000, "totw", 1),
    (100_000, "exclusive", "career:NHL_WASHINGTON_8_OVECHKIN"),
)


# --- Event «Steampunk» 16.11–30.11: gears, blueprints, equipment, craft --------------------------
SP_START = "2026-11-15T21:00:00+00:00"  # 16.11 00:00 MSK
SP_END = "2026-11-30T21:00:00+00:00"  # 01.12 00:00 MSK: gears, blueprints and equipment burn
SP_GEARS_WIN, SP_GEARS_LOSS = 5, 2
SP_GEAR_MATCHES_PER_DAY = 25  # only the first 25 rewarded matches of a Moscow day give gears
SP_PACK_PRICE = 25  # gears
SP_PACK_BLUEPRINT_CHANCE = 0.60  # slot 1: blueprint, else a piece of equipment
SP_PACK_CARD_ODDS: tuple[tuple[str, int], ...] = (("steampunk", 20), ("totw", 3), ("default", 77))
SP_GEAR_TIER_ODDS: tuple[tuple[int, int], ...] = ((1, 80), (2, 17), (3, 3))  # dropped tier
SP_UPGRADE_COST = {1: 40, 2: 80}  # gears: steel → brass → gold
SP_DUPLICATE_GEARS = 10  # a duplicate piece (same or lower tier) becomes gears
SP_GEAR_SLOTS = 2  # pieces worn at once, each on its own card of the line
SP_MYTHIC_BLUEPRINTS = 1  # extra blueprint with a mythic daily trophy during the event
SP_TIER_NAMES = {1: "Сталь", 2: "Латунь", 3: "Золото"}
# code: (name, effect text, values per tier)
SP_GEAR: dict[str, tuple[str, str, tuple[float, float, float]]] = {
    "steam_shot": ("Паровой бросок", "гол в большинстве +{}%", (3, 5, 7)),
    "brass_pads": ("Латунные щитки", "пропущенные в меньшинстве −{}%", (3, 5, 7)),
    "pressure_valve": ("Клапан давления", "усталость при прессинге −{}%", (15, 25, 35)),
    "clockwork": ("Часовой механизм", "катание +{} в 3 и 4 отрезке", (2, 3, 4)),
    "boiler_mask": ("Маска-котёл", "вратарь +{} в овертайме и буллитах", (2, 3, 4)),
    "lucky_gear": ("Шестерня удачи", "шестерёнки за матч +{}%", (10, 15, 25)),
}
SP_CRAFT: tuple[tuple[str, int, int, str], ...] = (  # template, blueprints, gears, name
    ("steampunk_craft:NHL_BOSTON_73_MCAVOY", 5, 100, "Чарли Макэвой · 77"),
    ("steampunk_craft:KHL_CSKA_34_GURYANOV", 7, 160, "Денис Гурьянов · 78"),
    ("steampunk_craft:NHL_FLORIDA_19_TKACHUK", 10, 250, "Мэттью Ткачук · 80"),
)
# «Ранний доступ»: 3 different Steampunk pack cards + 2 Steampunk packs (no guaranteed card).
SP_BUNDLE_PRICE_RUB = 800
SP_BUNDLE_SALE = ("2026-11-08T21:00:00+00:00", SP_END)  # 09.11 00:00 MSK (a week early) – end
SP_BUNDLE_CARDS = 3
SP_BUNDLE_PACKS = 2
