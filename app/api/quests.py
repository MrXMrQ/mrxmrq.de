"""The quests: daily quests (three a day, the same for everyone) and permanent ones with a badge.

Only definitions live here. A quest names a metric and a goal; gamify.metrics() counts the metric
from what the server stored (runs, matches, tournaments, bookings), so progress can't be faked
and also counts games played before the quest existed. A permanent quest pays the coins of its
rarity and gives its badge; `after` names the quest that has to be done first (until then it is
shown locked, its progress still counts).

Texts are given in both languages: [German, English].
"""

from dataclasses import dataclass

import daily

RARITY_COINS = {"common": 50, "rare": 150, "epic": 400, "legendary": 1000}
RARITIES = tuple(RARITY_COINS)


@dataclass(frozen=True)
class Quest:
    id: str
    group: str  # a game id, "multiplayer" or "general"
    icon: str  # PixelIcon name of the badge
    metric: str
    goal: int
    name: tuple[str, str]
    desc: tuple[str, str]
    rarity: str | None = None  # permanent quests
    reward: int = 0  # daily quests; permanent ones pay RARITY_COINS
    after: str | None = None

    @property
    def coins(self) -> int:
        return RARITY_COINS[self.rarity] if self.rarity else self.reward

    def public(self) -> dict:
        out = {
            "id": self.id, "group": self.group, "icon": self.icon, "goal": self.goal, "coins": self.coins,
            "name": list(self.name), "desc": list(self.desc),
        }
        if self.rarity:
            out["rarity"] = self.rarity
        if self.after:
            out["after"] = self.after
        return out


def _q(id, group, icon, rarity, metric, goal, name, desc, after=None) -> Quest:
    return Quest(id, group, icon, metric, goal, name, desc, rarity=rarity, after=after)


PERMANENT: list[Quest] = [
    # Sudoku
    _q("sudoku-first", "sudoku", "grid", "common", "won.sudoku", 1,
       ("Neun mal neun", "Nine by nine"), ("Löse dein erstes Sudoku.", "Solve your first Sudoku.")),
    _q("sudoku-10", "sudoku", "grid", "rare", "won.sudoku", 10,
       ("Zahlenroutine", "Number routine"), ("Löse 10 Sudokus.", "Solve 10 Sudokus."), "sudoku-first"),
    _q("sudoku-50", "sudoku", "grid", "epic", "won.sudoku", 50,
       ("Sudoku-Meister", "Sudoku master"), ("Löse 50 Sudokus.", "Solve 50 Sudokus."), "sudoku-10"),
    _q("sudoku-hard", "sudoku", "shield", "rare", "won.sudoku.hard", 1,
       ("Harte Nuss", "Tough nut"), ("Löse ein schweres, Experten- oder Malte-Sudoku.", "Solve a hard, expert or Malte Sudoku."), "sudoku-first"),
    _q("sudoku-expert", "sudoku", "shield", "epic", "won.sudoku.expert", 1,
       ("Expertenwissen", "Expert knowledge"), ("Löse ein Experten-Sudoku.", "Solve an expert Sudoku."), "sudoku-hard"),
    _q("sudoku-malte", "sudoku", "grid", "epic", "won.sudoku.malte", 1,
       ("Malte bezwungen", "Malte conquered"), ("Löse ein Malte-Sudoku, 16 × 16 mit Buchstaben.", "Solve a Malte Sudoku, 16 × 16 with letters."), "sudoku-hard"),
    _q("sudoku-fast", "sudoku", "clock", "rare", "sudoku.under5", 1,
       ("Blitzdenker", "Quick thinker"), ("Löse ein Sudoku in unter 5 Minuten.", "Solve a Sudoku in under 5 minutes."), "sudoku-first"),
    _q("sudoku-clean", "sudoku", "check", "epic", "sudoku.clean", 10,
       ("Ohne Radiergummi", "No eraser"),
       ("Löse 10 Sudokus ohne Fehler und ohne „Prüfen“.", "Solve 10 Sudokus without mistakes and without “Check”."), "sudoku-first"),
    # Wordle
    _q("wordle-first", "wordle", "tiles", "common", "won.wordle", 1,
       ("Fünf Buchstaben", "Five letters"), ("Löse dein erstes Wordle.", "Solve your first Wordle.")),
    _q("wordle-30", "wordle", "book", "rare", "won.wordle", 30,
       ("Wortschatz", "Vocabulary"), ("Löse 30 Wordles.", "Solve 30 Wordles."), "wordle-first"),
    _q("wordle-two", "wordle", "eye", "epic", "wordle.two", 1,
       ("Hellseher", "Mind reader"), ("Löse ein Wordle in höchstens zwei Versuchen.", "Solve a Wordle in two guesses or fewer."), "wordle-first"),
    # Zip
    _q("zip-first", "puzzles", "puzzle", "common", "won.puzzles", 1,
       ("Ein Weg", "One path"), ("Löse dein erstes Zip.", "Solve your first Zip.")),
    _q("zip-clean", "puzzles", "check", "rare", "puzzles.clean", 10,
       ("Ohne Spickzettel", "No cheat sheet"), ("Löse 10 Zips ohne Hinweis.", "Solve 10 Zips without a hint."), "zip-first"),
    # Pixelsweeper
    _q("sweeper-first", "pixelsweeper", "mine", "common", "won.pixelsweeper", 1,
       ("Minenräumer", "Mine clearer"), ("Gewinne dein erstes Pixelsweeper.", "Win your first Pixelsweeper.")),
    _q("sweeper-easy", "pixelsweeper", "clock", "common", "sweeper.easy60", 1,
       ("Schnelle Finger", "Quick fingers"), ("Gewinne Leicht in unter 60 Sekunden.", "Win easy in under 60 seconds."), "sweeper-first"),
    _q("sweeper-medium", "pixelsweeper", "clock", "rare", "sweeper.medium120", 1,
       ("Kühler Kopf", "Cool head"), ("Gewinne Mittel in unter 2 Minuten.", "Win medium in under 2 minutes."), "sweeper-easy"),
    _q("sweeper-hard", "pixelsweeper", "flag", "rare", "won.pixelsweeper.hard", 1,
       ("Minenfeld", "Minefield"), ("Gewinne ein schweres Pixelsweeper.", "Win a hard Pixelsweeper."), "sweeper-first"),
    _q("sweeper-hard-fast", "pixelsweeper", "clock", "epic", "sweeper.hard480", 1,
       ("Sprengmeister", "Demolition expert"), ("Gewinne Schwer in unter 8 Minuten.", "Win hard in under 8 minutes."), "sweeper-hard"),
    _q("sweeper-25", "pixelsweeper", "mine", "rare", "won.pixelsweeper", 25,
       ("Räumkommando", "Bomb squad"), ("Gewinne 25 Mal Pixelsweeper.", "Win Pixelsweeper 25 times."), "sweeper-first"),
    # Snake
    _q("snake-25", "snake", "snake", "common", "snake.best", 25,
       ("Hungrig", "Hungry"), ("Schaffe 25 Punkte in Snake.", "Score 25 points in Snake.")),
    _q("snake-50", "snake", "snake", "rare", "snake.best", 50,
       ("Nimmersatt", "Insatiable"), ("Schaffe 50 Punkte in Snake.", "Score 50 points in Snake."), "snake-25"),
    _q("snake-75", "snake", "snake", "epic", "snake.best", 75,
       ("Riesenschlange", "Giant snake"), ("Schaffe 75 Punkte in Snake.", "Score 75 points in Snake."), "snake-50"),
    _q("snake-100", "snake", "crown", "legendary", "snake.best", 100,
       ("Snake-Legende", "Snake legend"), ("Schaffe 100 Punkte in Snake.", "Score 100 points in Snake."), "snake-75"),
    _q("snake-gold", "snake", "emerald", "rare", "snake.supers", 3,
       ("Goldrausch", "Gold rush"), ("Iss 3 Superäpfel in einer Runde.", "Eat 3 super apples in one round."), "snake-25"),
    _q("snake-50-rounds", "snake", "playtime", "rare", "snake.rounds", 50,
       ("Ausdauer", "Stamina"), ("Spiele 50 Runden Snake.", "Play 50 rounds of Snake.")),
    # Multiplayer
    _q("mp-first", "multiplayer", "controller", "common", "mp.played", 1,
       ("Mitspieler", "Team player"),
       ("Spiele ein Match in Schach, Pixel-Pasch oder Pixel-Ships zu Ende.", "Finish a match of chess, Pixel-Pasch or Pixel-Ships.")),
    _q("mp-10", "multiplayer", "controller", "common", "mp.played", 10,
       ("Stammgast", "Regular"), ("Spiele 10 Matches zu Ende.", "Finish 10 matches."), "mp-first"),
    _q("mp-50", "multiplayer", "controller", "epic", "mp.played", 50,
       ("Spieleabend-Profi", "Game night pro"), ("Spiele 50 Matches zu Ende.", "Finish 50 matches."), "mp-10"),
    _q("mp-win-10", "multiplayer", "sword", "rare", "mp.won", 10,
       ("Siegesserie", "Winning ways"), ("Gewinne 10 Matches.", "Win 10 matches."), "mp-first"),
    _q("mp-rivals", "multiplayer", "user", "rare", "mp.rivals", 5,
       ("Gesellig", "Sociable"), ("Spiele gegen 5 verschiedene Konten.", "Play against 5 different accounts."), "mp-first"),
    _q("tournament-win", "multiplayer", "trophy", "epic", "mp.tournaments", 1,
       ("Turniersieger", "Tournament winner"), ("Gewinne ein Turnier in Schach oder Pixel-Pasch.", "Win a chess or Pixel-Pasch tournament.")),
    _q("chess-win", "chess", "knight", "common", "won.chess", 1,
       ("Schachmatt", "Checkmate"), ("Gewinne eine Partie Schach.", "Win a game of chess.")),
    _q("pasch-five", "pixel-pasch", "dice", "rare", "pasch.five", 1,
       ("Pixel-Pasch!", "Pixel-Pasch!"), ("Würfle einen Pixel-Pasch (fünf gleiche).", "Roll a Pixel-Pasch (five of a kind).")),
    _q("ships-win", "pixel-ships", "boat", "common", "won.pixel-ships", 1,
       ("Kapitän", "Captain"), ("Gewinne eine Seeschlacht.", "Win a naval battle.")),
    _q("ships-sharp", "pixel-ships", "eye", "epic", "ships.sharp", 1,
       ("Adlerauge", "Eagle eye"),
       ("Gewinne Pixel-Ships mit mindestens 60 % Treffern.", "Win Pixel-Ships with at least 60 % hits."), "ships-win"),
    # General
    _q("all-games", "general", "star", "epic", "games.played", 8,
       ("Allrounder", "All-rounder"),
       ("Spiele jedes Spiel mit Ergebnis einmal: Wordle, Sudoku, Zip, Pixelsweeper, Snake, Schach, Pixel-Pasch, Pixel-Ships.",
        "Play every game with results once: Wordle, Sudoku, Zip, Pixelsweeper, Snake, chess, Pixel-Pasch, Pixel-Ships.")),
    _q("daily-10", "general", "check", "rare", "quests.daily", 10,
       ("Pflichtbewusst", "Dutiful"), ("Schließe 10 Tages-Quests ab.", "Complete 10 daily quests.")),
    _q("daily-50", "general", "check", "epic", "quests.daily", 50,
       ("Questmaschine", "Quest machine"), ("Schließe 50 Tages-Quests ab.", "Complete 50 daily quests."), "daily-10"),
    _q("active-7", "general", "clock", "rare", "active.best", 7,
       ("Eine Woche dabei", "A week in"), ("Spiele an 7 Tagen hintereinander.", "Play on 7 days in a row.")),
    _q("active-30", "general", "heart", "legendary", "active.best", 30,
       ("Unermüdlich", "Tireless"), ("Spiele an 30 Tagen hintereinander.", "Play on 30 days in a row."), "active-7"),
    _q("streak-7", "general", "rocket", "rare", "streak.best", 7,
       ("Am Ball", "On the ball"), ("Löse ein Tagesrätsel 7 Tage in Folge.", "Solve a daily puzzle 7 days in a row.")),
    _q("streak-30", "general", "rocket", "legendary", "streak.best", 30,
       ("Eiserne Serie", "Iron streak"), ("Löse ein Tagesrätsel 30 Tage in Folge.", "Solve a daily puzzle 30 days in a row."), "streak-7"),
    _q("badges-10", "general", "shield", "epic", "badges", 10,
       ("Sammler", "Collector"), ("Sammle 10 Abzeichen.", "Collect 10 badges.")),
    _q("coins-1000", "general", "coin", "rare", "coins.earned", 1000,
       ("Sparschwein", "Piggy bank"), ("Verdiene insgesamt 1.000 Coins.", "Earn 1,000 coins in total.")),
    _q("coins-10000", "general", "coin", "legendary", "coins.earned", 10000,
       ("Goldener Drache", "Golden dragon"), ("Verdiene insgesamt 10.000 Coins.", "Earn 10,000 coins in total."), "coins-1000"),
    _q("jackpot", "general", "diamond", "legendary", "slots.jackpots", 1,
       ("Jackpot!", "Jackpot!"), ("Triff am Pixel-Bandit drei Diamanten.", "Hit three diamonds on the Pixel-Bandit.")),
    _q("giga-free", "general", "crown", "rare", "giga.free", 1,
       ("Kronjuwelen", "Crown jewels"), ("Hol dir am Giga Pixel-Bandit die Freispiele.", "Win the free spins at the Giga Pixel-Bandit.")),
    _q("giga-win", "general", "diamond", "legendary", "giga.giga", 1,
       ("Giga-Gewinn", "Giga win"), ("Gewinn am Giga Pixel-Bandit 500-mal deinen Einsatz.", "Win 500 times your bet at the Giga Pixel-Bandit.")),
    _q("bj-natural", "general", "spade", "common", "bj.naturals", 1,
       ("Natürlich!", "A natural!"), ("Bekomm bei Pixel-Jack mit den ersten zwei Karten 21.", "Get 21 with your first two cards at Pixel-Jack.")),
    _q("rl-number", "general", "roulette", "rare", "rl.straight", 1,
       ("Volltreffer", "Bullseye"), ("Gewinn bei Pixel-Roulette mit einer einzelnen Zahl.", "Win with a single number at Pixel-Roulette.")),
    _q("rl-table", "general", "roulette", "common", "rl.shared", 1,
       ("Tischgesellschaft", "Table company"), ("Spiel eine Runde Pixel-Roulette mit anderen am Tisch.", "Play a round of Pixel-Roulette with others at the table.")),
    _q("bj-wins-50", "general", "spade", "epic", "bj.wins", 50,
       ("Kartenhai", "Card shark"), ("Gewinn 50 Hände bei Pixel-Jack.", "Win 50 hands at Pixel-Jack."), "bj-natural"),
]
BY_ID = {q.id: q for q in PERMANENT}


def _d(id, group, icon, reward, metric, goal, name, desc) -> Quest:
    return Quest(id, group, icon, metric, goal, name, desc, reward=reward)


# three groups; every day one quest of each (the third group is the hardest)
DAILY_GROUPS: list[list[Quest]] = [
    [
        _d("d-wordle", "wordle", "tiles", 30, "today.daily.wordle", 1, ("Wort des Tages", "Word of the day"), ("Löse das heutige Wordle.", "Solve today’s Wordle.")),
        _d("d-sudoku", "sudoku", "grid", 40, "today.daily.sudoku", 1, ("Tages-Sudoku", "Daily Sudoku"), ("Löse das heutige Sudoku.", "Solve today’s Sudoku.")),
        _d("d-zip", "puzzles", "puzzle", 30, "today.daily.puzzles", 1, ("Tages-Zip", "Daily Zip"), ("Löse das heutige Zip.", "Solve today’s Zip.")),
        _d("d-sweeper", "pixelsweeper", "mine", 40, "today.daily.pixelsweeper", 1, ("Tagesminen", "Daily mines"), ("Gewinne das heutige Pixelsweeper.", "Win today’s Pixelsweeper.")),
    ],
    [
        _d("d-snake-3", "snake", "snake", 25, "today.snake.rounds", 3, ("Aufwärmen", "Warm-up"), ("Spiele 3 Runden Snake.", "Play 3 rounds of Snake.")),
        _d("d-snake-20", "snake", "snake", 35, "today.snake.best", 20, ("Appetit", "Appetite"), ("Schaffe 20 Punkte in einer Runde Snake.", "Score 20 points in one round of Snake.")),
        _d("d-free-sudoku", "sudoku", "grid", 30, "today.free.sudoku", 1, ("Freies Sudoku", "Free Sudoku"), ("Löse ein freies Sudoku.", "Solve a free Sudoku.")),
        _d("d-free-sweeper", "pixelsweeper", "mine", 30, "today.free.pixelsweeper", 2, ("Minensuche", "Mine hunt"), ("Gewinne 2 freie Pixelsweeper.", "Win 2 free Pixelsweeper games.")),
    ],
    [
        _d("d-two-dailies", "general", "star", 45, "today.dailies", 2, ("Doppelt hält besser", "Double up"), ("Löse 2 verschiedene Tagesrätsel.", "Solve 2 different daily puzzles.")),
        _d("d-clean", "sudoku", "check", 40, "today.sudoku.clean", 1, ("Sauber gelöst", "Clean solve"), ("Löse ein Sudoku ohne Fehler und ohne „Prüfen“.", "Solve a Sudoku without mistakes and without “Check”.")),
        _d("d-match", "multiplayer", "controller", 40, "today.mp.played", 1, ("Spieleabend", "Game night"), ("Spiele ein Match in Schach, Pixel-Pasch oder Pixel-Ships zu Ende.", "Finish a match of chess, Pixel-Pasch or Pixel-Ships.")),
        _d("d-snake-play", "snake", "snake", 40, "today.snake.rounds", 6, ("Dauerläufer", "Long runner"), ("Spiele 6 Runden Snake.", "Play 6 rounds of Snake.")),
    ],
]
DAILY_ALL = _d("d-all", "general", "coin", 50, "today.quests", 3, ("Tagesbonus", "Daily bonus"), ("Schließe alle drei Tages-Quests ab.", "Complete all three daily quests."))
DAILY_BY_ID = {q.id: q for group in DAILY_GROUPS for q in group} | {DAILY_ALL.id: DAILY_ALL}


def daily_quests(day: str) -> list[Quest]:
    """The day's three quests: one of each group, drawn with the day's secret seed (the same for
    everyone, unknown before the day)."""
    rng = daily.rng(f"quests:{day}")
    return [rng.choice(group) for group in DAILY_GROUPS]
