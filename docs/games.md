# Browser Games

Four games under `/games/`: **Wordle**, **Sudoku**, **Snake** and the logic puzzle **Zip** (route `/games/puzzles/`, game id `puzzles`). The **Pixel-Quiz** (a quiz show with lobbies) works differently and has [its own section](#pixel-quiz). Three of them have a daily puzzle that is the same for everyone; all of them have leaderboards. Guests can play without an account; accounts get streaks, statistics and the account leaderboards.

```
browser (static page) ──/api/games/…──▶ api (games.py) ──▶ SQLite: puzzles, runs, streaks
  moves only                              checks moves, keeps solutions, ends runs, ranks
```

The rule of the whole design: **the server is the referee.** The browser sends moves (a guess, a grid, a path, Snake's steering), never a score, a time or a streak. Every game played is a *run* with the server's start and end time.

## Games

| Game | Modes | What the browser sends | What the server checks |
|---|---|---|---|
| Wordle | daily | one guess at a time | word in the list, feedback (also for repeated letters), at most six tries; the answer is sent only after the game |
| Sudoku | daily, free (easy, medium, hard, expert) | the grid on "check" and at the end; entries and notes as progress | givens unchanged, the full grid equals the solution; "check" returns wrong cells and counts them as mistakes |
| Zip | daily | the path (progress, hint, end) | every cell once, neighbours only, no wall crossed, numbers in order, ends on the highest |
| Snake | endless | the steering log and the number of moves | replays the round with the run's seed: score and survival time come from the replay; a round may not be faster than the server's clock allows |

### Wordle

English, NYT rules: five letters, six tries, green/yellow/grey. The word of the day is taken from `app/api/words/answers.txt` in a secret order (HMAC of the pepper), no word repeats before the list is used up. Guesses may be any word of `app/api/words/allowed.txt` or an answer.

Word lists:

- `answers.txt` (≈ 2000 words): the five-letter words of SCOWL/ESDB size 35 (common words) that are also in ENABLE, without simple plurals and past tenses and without a few unsuitable words. Generated with <https://app.aspell.net/create> (size 35, US, no variants); the ESDB copyright and permission notice is kept at the top of the file, as its licence requires.
- `allowed.txt` (≈ 8600 words): all five-letter words of ENABLE2K (public domain) plus the answers.

No external API is used: the NYT's daily word is not an official API, its terms forbid scraping, and the answer is public every morning (a speed leaderboard would be meaningless). The api container has no internet access anyway.

### Sudoku

`app/api/sudoku.py` fills a grid by randomised backtracking and removes cells in symmetric pairs as long as the puzzle keeps exactly one solution. A solver that only uses human techniques rates it:

| Difficulty | Givens | Needs |
|---|---|---|
| easy | 36–40 | singles |
| medium | 29–34 | singles |
| hard | 24–30 | pointing, box/line, naked pairs (or hidden pairs, naked triples, X-Wing) |
| expert | 20–27 | hidden pairs, triples, X-Wing or more |

The daily Sudoku's difficulty follows the weekday: Monday easy, Tuesday/Wednesday/Sunday medium, Thursday/Friday hard, Saturday expert. Free Sudokus are taken from a pool of five ready puzzles per difficulty.

### Zip

`app/api/zipgame.py`: a random path through all cells (a serpentine shuffled with backbite moves) and numbers on some of its cells. A solver counts the paths that fit (it stops at two); while there is another one, a wall goes on one of its edges that the intended path does not use (up to a budget), then a number in the middle of where it leaves the intended path. Every puzzle therefore has exactly one solution. Size, numbers and walls change with the weekday (6 × 6 to 8 × 8). The puzzle data has a `format` field, so other daily puzzle types can be added later.

A hint draws the next piece of the path (up to the next number, at most four cells) and is counted. Since the rules can be checked completely in the browser, there are no failed attempts: the path is sent when it is complete.

### Snake

20 × 15 cells, one move per tick, 140 ms per move at the start and 4 ms less per apple (at least 60 ms). Apples are placed by a xorshift32 generator seeded per run. The engine exists twice with the same rules: `app/api/snake.py` and `app/src/lib/games/snake/engine.ts`. `app/api/fixtures/snake-vectors.json` holds recorded games that both test suites replay; **change both engines together** and regenerate the vectors.

The browser records the tick of every turn (`"<ticks since the last turn in base 36><u|d|l|r>"`, comma-separated). Guests play locally (best score in local storage), accounts start a server run and send the log at the end. nginx allows 64 KB for this one request (`/api/games/runs/<id>/end`), everything else under `/api/` stays at 8 KB.

## Daily Puzzles

- **The day** runs from midnight to midnight in Europe/Berlin (`app/api/daily.py`, `GAMES_TIMEZONE`). Everything daily uses this one boundary: puzzles, leaderboards, streaks.
- **Keys**: `wordle:2026-11-02`, `sudoku:daily:2026-11-02`, `puzzles:2026-11-02`. The server derives them; the browser never sends a day.
- **Same for everyone**: the daily puzzle is generated with `random.Random(HMAC(pepper, key))`, so nobody can compute tomorrow's, and stored in the `puzzles` table the first time it is needed. After that it is read from the database; later code changes never change a day that has already started.
- **Prepared in advance**: a background thread of the api generates today's and tomorrow's puzzles and refills the Sudoku pool every 10 minutes (`GAMES_PREPARE=0` switches it off, e.g. for tests).
- **One run per account and day**: a unique index on `(user_id, puzzle_key)`. Starting again (refresh, another device) returns the same run with its progress.
- **A run ends once**: the end is an `UPDATE … WHERE status = 'playing'` in the same transaction as the streak update. A repeated submission changes nothing.
- **Expiry**: a daily run can only be played on its day. Runs left unfinished count as `abandoned` (daily ones after their day, Snake after 2 hours, free Sudokus after 30 days).

## Streaks

`app/api/streaks.py`, per account and game, derived from solved daily puzzles only:

- solving today continues the streak if yesterday was solved too, otherwise it starts at 1
- a day without a solved puzzle breaks it; it shows as 0 from the day after the gap
- solving the same day again changes nothing; failed and abandoned games never count
- `best` and `total` are kept alongside; `derive()` computes the same from the history of solved days (the tests compare both)

## Guests

- No account, no cookie: a guest's run comes with a run token (32 random bytes). The browser keeps it in local storage (`games:runs`) and sends it as `X-Run-Token`; the database stores only its HMAC. With it a refresh continues the same run.
- A random display name per run, e.g. "Gast · 7QK2". No IP address or other data is stored.
- Guests appear only on the guest boards of the daily puzzles, never on account boards or streak boards, and have no statistics.
- Guest runs are deleted after 7 days (`boards.GUEST_DAYS`).
- Limits (memory only, at most an hour): 120 new runs per IP and hour, 4 guest runs per IP and daily puzzle and hour.

## Leaderboards

`app/api/boards.py` is a registry: every board is one `Board` entry with a filter and an order over the runs (or over the streaks). The website renders all boards from their metadata (`GET /api/games/<game>/boards`), grouped into tabs.

| Game | Board | Who | Ranked by |
|---|---|---|---|
| Wordle | Am schnellsten | accounts | time, tries (solved today) |
| Wordle | Wenigste Versuche | accounts | tries, time |
| Wordle | Alle Ergebnisse | accounts | solved first, then not solved; tries, time |
| Wordle | Gäste | guests | time, tries |
| Sudoku | Tages-Sudoku | accounts | time, mistakes |
| Sudoku | Gäste | guests | time, mistakes |
| Sudoku | Leicht, Mittel, Schwer, Experte | accounts | best time per player in free Sudokus, mistakes |
| Zip | Am schnellsten | accounts | time, hints |
| Zip | Ohne Hilfe | accounts | hints, time |
| Zip | Gäste | guests | time, hints |
| Snake | Highscore | accounts | best score per player, time |
| Snake | Am längsten | accounts | longest round per player, score |
| each daily game | Serien | accounts | current streak, best streak |

- Only validated runs count; times are server times (start to the move that solved it).
- Ties: the board's own order, then whoever finished first, then the run id. A ranking never changes between two loads.
- Daily boards are per day (`?day=`; guests at most 7 days back), so results of different days never mix.
- Accounts with "Mit meinem Namen auf Bestenlisten erscheinen" switched off are never shown (also not in the activity panel); their results still count for themselves.
- The response holds the top 50 and the viewer's own row if it is further down (accounts by session, guests by their run id).

**A new board**: add a `Board` to `BOARDS`. **A new metric**: add it to `COLUMNS` and, if needed, a column to `runs` (a new migration in `db.py`).

## Wordle Live Activity

"Spielen gerade" next to the Wordle board, like Discord's activity:

- the page asks `GET /api/games/wordle/activity?run=<id>` every 5 seconds while the tab is visible; asking with one's own run counts as a sign of life
- **active**: an unfinished run of today seen in the last 60 seconds; closed pages drop out after a minute
- **finished**: today's finished runs, with solved or not
- per player only the name, the status and the colour pattern of the rows already played (`"gybbb"`): never letters, nothing about future rows, never the answer
- only accounts with leaderboards on, never the viewer; guests only as a number
- the server caches the list for 2 seconds

Polling instead of WebSockets: the site has no real-time infrastructure, and a few small requests per player are cheap.

## API

All under `/api/games/`, JSON, errors as in [accounts.md](accounts.md#endpoints). Guest requests on a run need `X-Run-Token`.

| Method and path | Body | Result |
|---|---|---|
| `POST /{game}/start` | `mode`, `difficulty?`, `resume?: {id, token}`, `new?` | the run (new or the one going) with the puzzle, without the solution; a guest's new run includes its `token` |
| `GET /runs/{id}` | | the run |
| `POST /runs/{id}/state` | `state` (Sudoku `entries` + `notes`, Zip `path`; at most 4 KB) | progress saved |
| `POST /runs/{id}/give-up` | | not solved, solution shown (Sudoku, Zip, Wordle) |
| `POST /runs/{id}/guess` | `word` | Wordle |
| `POST /runs/{id}/check` | `entries` | Sudoku: `wrong` cells, counted as mistakes |
| `POST /runs/{id}/solve` | `entries` | Sudoku: solved, or 422 (counted as an attempt) |
| `POST /runs/{id}/path` | `path` | Zip: solved, or 422 with the reason |
| `POST /runs/{id}/hint` | `path` | Zip: `keep` (correct part) and `next` cells |
| `POST /runs/{id}/end` | `inputs`, `ticks` | Snake: replayed `result` |
| `GET /wordle/activity` | `?run=` | see above |
| `GET /{game}/stats` | | own statistics (accounts only) |
| `GET /today` | | today's day; for accounts their status and streak per daily game |
| `GET /{game}/boards` | | board metadata |
| `GET /boards/{board}` | `?day=`, `?run=` | ranking |

## Data

Tables in the accounts database (migration 2 in `app/api/db.py`, queries in `app/api/gamedb.py`):

| Table | Content |
|---|---|
| `puzzles` | `key`, `game`, `difficulty`, `data` (JSON with the solution), `taken` (0 = free Sudoku still in the pool) |
| `runs` | one row per game played: `game`, `mode`, `puzzle_key`, `day`, `user_id` or `guest_name`, `token_hash`, `status` (`playing`, `won`, `lost`, `abandoned`, `done`), start/end/last-seen times in ms, `state` (JSON), `score`, `duration_ms`, `attempts`, `mistakes`, `hints` |
| `streaks` | per account and game: `current`, `best`, `total`, `last_day` |

Runs and streaks belong to the account (`ON DELETE CASCADE`), are part of the data export (`/api/export`, `spiele`) and are deleted with it. The Datenschutzerklärung describes them.

## Frontend

| File | Content |
|---|---|
| `src/lib/games.ts` | the list of games (menus, footer, hub); `planned: true` serves a "kommt bald" page from `routes/games/[game]` |
| `src/routes/games/<id>/+page.svelte` | one page per game: `GameShell` (the game) → band "Bestenlisten" → band "Deine Statistik" |
| `src/lib/games/run.svelte.ts` | `GameRun` (start/continue, moves, retries while offline, guest tokens), `Saver` (progress), `Ticker` (timer) |
| `src/lib/games/GameNav.svelte` | the row of games (order of `GAMES`) and jumps to leaderboards and statistics, right below the site header; not sticky, keeps its place between games (`view-transition-name: game-nav`) |
| `src/lib/games/GameShell.svelte` | one-screen playing area below `GameNav`: compact header with figures, `side` and `aside` panels (below the game under 1100px); sets `--room`, the height left for the board. Behind it the day/night `Sky` of the page headers (sun and moon centred above the game), so the games follow the theme; the game parts use the theme colours (`--ink`, `--white`, `--paper`); the Snake field is light paper by day and the night screen in the dark theme (`--snake-field`, redrawn when the theme changes) |
| `src/lib/games/Leaderboard.svelte` | every board of a game from the API, tabs, day navigation |
| `src/lib/games/PlayerStats.svelte` | streak tiles, history of the last days, `extra` snippet per game |
| `src/lib/games/ResultCard.svelte`, `Stat.svelte`, `format.ts`, `types.ts` | end of a game, header figures, times and days, API types |
| `src/lib/games/{wordle,sudoku,zip,snake}/` | board components and the game's browser logic (`logic.ts` / `engine.ts` with `*.test.ts`) |

Leaderboards and statistics fade with the scroll like the rest of the site, without staggering, so the boxes of one row move together. A board shows the top 10 first; opened to all rows it stays still (`use:reveal={open}`), so a long list never fades while it is being read. Boards size themselves to the screen: on desktop the game fits one screen without scrolling (checked at 1440 × 900 and 1280 × 720), on phones the side panels move below the game. Marks never rely on colour alone (Wordle corner marks and labels, underlined Sudoku conflicts, ✓/✗ in lists), everything is playable with the keyboard, and `prefers-reduced-motion` switches animations off.

**A new game**: add it to `GAMES` with `planned: true` (the placeholder page appears), write `app/api/<game>.py` with `ID`, `MODES`, `daily_key`, `initial_state`, `view` (and `clean_state` for saved progress), register it in `games.GAMES` (and `DAILY_GAMES` for a daily puzzle), add its boards to `boards.BOARDS`, build `src/routes/games/<id>/+page.svelte` and set `planned: false`.

## Tests

```bash
cd app
npm run api:test     # Python: rules (test_rules.py), whole API (test_games.py), accounts (test_api.py)
npm run test:games   # browser logic with node --test: Wordle, Sudoku, Zip, Snake engine (same vectors as Python)
npm run check        # types
```

The API tests move the clock (`daily.offset_ms`) to test day boundaries (including the change to winter time), streaks over several days and expiry.

## Pixel-Quiz

A quiz show for a group of friends at `/games/pixel-quiz/`, after the user's Jeopardy-X-Quizduell project. One person hosts and moderates, 2–6 others play; they talk in Discord, the site shows the board, the buzzer and (optionally) their camera pictures.

```
browser (host / players) ──HTTP /api/quiz/…──▶ api (quizroutes.py)  lobbies in memory, uploads in /data/quiz-media
          │              ──WS  /api/quiz/ws/…─▶   game state, buzzer, WebRTC handshake
          └──── WebRTC, video only, browser ↔ browser (STUN stun.cloudflare.com, no relay) ────┘
```

### Flow

- **Lobbies** (`/games/pixel-quiz/`): the open ones with host, board, players and a lock for passwords. Hosting needs an account (`/games/pixel-quiz/host/`); joining works as a guest with a name (2–16 characters). One lobby per account; at most 20 at a time.
- **Game** (`/games/pixel-quiz/play/?lobby=…`): the host starts. Players pick clockwise (joining order); the host clicks the question the current player names. It opens blurred for the players (its text isn't sent yet), the host reveals it, then releases the buzzer. The first buzz that reaches the server answers; the host judges: right +value, wrong −half the value, that player is locked out and the buzzer opens for the others. If everybody was wrong or the host closes the question, nobody scores. `mix` questions show their hint pictures one by one on the host's click.
- **Rounds**: when a board is empty the host starts round 2 (values ×2) or the ranking.
- **Lobby end**: 2 minutes after the host left, after 30 minutes without action, 10 minutes after the end, or on a restart of the api. Uploaded boards and images are deleted with the lobby.
- **Seats**: creating or joining returns a seat token (local storage `quiz:seats`), sent as the first WebSocket message; with it a refresh keeps the place. Only its HMAC is kept.

### Board format

The format of the original project, plus optional rounds; imported as `.json`, or as `.zip` with the images:

```json
{
  "board_name": "Mein Quiz",
  "rounds": [
    { "categories": [
      { "name": "Weltall", "questions": [
        { "type": "text",  "value": 100, "text": "Welcher Planet hat Ringe?", "answer": "Saturn" },
        { "type": "image", "value": 200, "text": "Welcher Planet ist das?", "image_main": "mars.png", "answer": "Mars" },
        { "type": "mix",   "value": 300, "text": "Welches Tier?", "image_main": "kombi.png", "hints": ["a.png", "b.png"], "answer": "Greif" }
      ] }
    ] },
    { "categories": [ "… round 2 …" ] }
  ]
}
```

- 1–2 rounds (without `rounds`, `categories` is round 1), 2–6 categories, 3–5 questions each; text up to 300 characters, answer 200, names 40.
- `value` is the round-1 value (100 · position if missing); round 2 doubles it.
- Images are matched by file name (paths are ignored); PNG, JPEG, WebP or GIF by their first bytes, at most 2 MB each, 15 MB per board, 20 MB per upload; ZIP sizes are checked before unpacking. They get random names and are only served while the lobby exists; players learn an image URL when its question is revealed.
- Presets: `app/api/quiz-presets/*.json` (2 rounds of 6 × 4, German); a new file there is a new preset.

### Protocol

WebSocket `/api/quiz/ws/<lobby>`; the first message is `{"token": "…"}`, then JSON messages:

| From | Message | Meaning |
|---|---|---|
| host | `{"type":"action","action":"start"\|"pick"\|"reveal"\|"hint"\|"release"\|"judge"\|"close"\|"next-round"\|"end"\|"kick", …}` | `pick` with `cat`, `q`; `judge` with `correct`; `kick` with `player` |
| player | `{"type":"buzz"}`, `{"type":"leave"}` | |
| everyone | `{"type":"camera","on":true}`, `{"type":"signal","to":"<seat>","data":{…}}`, `{"type":"ping"}` | camera flag; WebRTC handshake relayed to one seat |
| server | `state` (each seat its own view: answers only for the host), `event` (for sounds: open, reveal, release, buzz, judge, close, round, end, leave, gone), `signal`, `error`, `closed`, `kicked` | |

The WebSocket refuses other origins, ignores more than 30 messages per second and messages over 32 KB. nginx upgrades `/api/quiz/ws/` (1 h timeouts) and allows 20 MB only for `/api/quiz/lobbies/<id>/board`; the quiz pages may use the camera (`Permissions-Policy: camera=(self)`), all other pages may not.

### Cameras

`src/lib/games/quiz/rtc.svelte.ts`: video only, 320 × 240 at 15 fps, every seat sends to every other (mesh, at most 7). Perfect negotiation per pair (the larger seat id is polite), so cameras can be switched on and off at any time. STUN from Cloudflare, no TURN: no ports on the router and the home IP stays hidden, but in rare networks (some mobile or company networks) a picture stays black; the game works anyway. A seat that drops gets a fresh connection when it is back.

### Files

| File | Content |
|---|---|
| `app/api/quizboard.py` | format, import (JSON/ZIP), images, presets |
| `app/api/quizgame.py` | game state and rules, views per seat |
| `app/api/quizroutes.py` | lobbies (HTTP), WebSocket, limits, janitor |
| `app/api/test_quiz.py` | import, rules, lobbies and a full game over WebSockets |
| `src/routes/games/pixel-quiz/` | lobby list, `host/`, `play/` |
| `src/lib/games/quiz/` | `connection.svelte.ts` (WebSocket), `rtc.svelte.ts` (cameras), `sounds.ts` (Web Audio), `board.ts` (check and template), `Board`, `QuestionView`, `Contestants` |

