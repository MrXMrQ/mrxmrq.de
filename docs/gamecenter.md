# Gamecenter: Coins, Quests, Badges, Slot Machine, Players

Accounts earn **coins** for every game, complete **daily quests** and permanent **quests with badges**, spend coins at the **slot machine** and show their progress on a public **profile**. Notifications arrive as toasts in the corner, like Steam's achievements, and are kept in the notification center (the coins in the header).

```
game ends ──▶ games.finish() / chessdb, paschdb, shipsdb.finish() / finish_tournament()
                   │  same transaction, in a savepoint (never spoils the result)
                   ▼
              gamify.py ── rewards.py (how many coins)
                   │      ── wallet.py  (balance + one booking per change)
                   │      ── quests.py  (definitions) + metrics() from the stored results
                   ▼
   wallets, coin_tx, quests_done, badges, active_days, notifications, slot_spins
                   ▲
browser ──/api/gc/…── gcroutes.py (catalog, quests, me, history, slots, players)
```

**The server decides everything.** The browser never sends coins, a score or progress: rewards are computed from runs and matches the game servers already validated, quest progress is counted from the stored results, and the slot machine draws its symbols with `SystemRandom` on the server.

**Names on the pages** (since 14 Nov 2026): the slot machine is **Pixel-Bandit** (`slots.py`, `/gamecenter/automat/`), the Giga-Slots are **Giga Pixel-Bandit** (`giga.py`, `/gamecenter/giga/`), Blackjack is **Pixel-Jack** (`blackjack.py`, `/gamecenter/blackjack/`), and roulette is **Pixellette** (`roulette.py`, `/gamecenter/roulette/`). The code, the booking kinds and this file keep the technical names; the addresses stayed, so old links work.

## Coins (`rewards.py`, `wallet.py`)

Every change of a balance is a row in `coin_tx` (amount, balance after it, kind, ref, detail, time) written in the same transaction as the balance. A booking with a `ref` exists once per account and kind (unique index `coin_tx_once`), so a run, match or quest can never pay twice, whatever is sent how often. `balance` has `CHECK (balance >= 0)`; taking more raises 409 and changes nothing.

Kinds (besides `rl-bet` and `rl-win` of Pixellette, ref = round row): `play:<game>` (a run or match, ref = its id), `stake`, `pot`, `stake-back` (ref = `<game>:<id>`), `quest` (ref = quest id, daily ones `<id>:<day>`), `tournament` (`<game>:<id>`), `slot-bet` and `slot-win` (ref = spin id), `bj-bet` and `bj-win` (ref = hand id, extra stakes `<id>:<n>`). `earned` sums what games, quests and tournaments brought, plus the profit of each slot win over its bet (stakes and pots never count); it gives the **level**: level L at 25 × (L − 1)² coins earned.

### Rewards per game

One table, `RUNS` / `MATCHES` in `rewards.py`; the catalog the pages show (`GET /api/gc/catalog`) is computed from it, so the chip in every game always tells the truth. On 2026-11-14 every running income (games, matches, tournaments, Pixel-Pasch rolls, daily quests, Daily Coins) was tripled, so a game is worth about one slot spin; the permanent quests, the casino and the level curve stayed.

| Game | Mode | Base | Extras | Range |
|---|---|---|---|---|
| Wordle | daily | 36 | +9 per guess left | 36–81 |
| Sudoku | daily | 45 × level (1 / 1.5 / 2.2 / 3) | speed up to +50 %, clean (no mistake, no check) +25 % | 45–237 |
| Sudoku | free | 24 × level (also Malte × 4) | same | 24–168 |
| Zip | daily | 36 | speed up to +50 %, no hint +25 % | 36–63 |
| Pixelsweeper | daily | 36 × level (1 / 1.5 / 2.5) | speed up to +50 % | 36–135 |
| Pixelsweeper | free | 15 × level | speed up to +50 % | 15–57 |
| Snake | round | 3 per 2 points, at most 120 | new personal best +30 (from 10 points) | 0–150 |
| Schach, Pixel-Pasch, Pixel-Ships | match | 18 for playing | win +36 (chess draw +18), ranked or tournament × 1.5 | 18–81 |
| Tournament (chess, Pixel-Pasch) | | 1st 180, 2nd 75 | | |

- **Speed**: linear between a fast and a slow time per level (`pace`), e.g. Sudoku medium 5 to 25 minutes, Pixelsweeper hard 7 to 30 minutes. Wordle has none (the first word starts the clock).
- **Lost daily puzzles** played to the end (at least a minute, Wordle always) give 9; free losses and abandoned games give nothing.
- **Daily limit**: free play, Snake and matches pay in full for 10 rewarded games per game and day, then a fifth (`FULL_PER_DAY`, `LATE_RATE`). A daily puzzle is once a day anyway.
- **Pixel-Pasch rolled**: every roll of five of a kind by an account pays `PASCH_COINS` (1,500) at once, kind `pasch-roll`, ref `<game>:<version>` (once per roll); the daily limit applies (10 in full, then 300). `paschroutes` calls `gamify.pasch_rolled()` after a roll; the player gets a toast right after the party (the page asks `gc:refresh`). Counts as earned.

### Daily Coins

Once a day an account claims Daily Coins (`POST /api/gc/daily`, `gamify.claim_daily`): the first day 150, every day in a row 30 more (`rewards.daily_coins`: `DAILY_START` 150, `DAILY_STEP` 30, at most `DAILY_MAX` 20,000); a day without claiming starts again at 150. `wallets.daily_day` and `daily_streak` (migration 12) hold the last claim; the booking is kind `daily`, ref the day (so never twice), and counts as earned. `/api/gc/me` carries `daily` (claimed, streak, amount, next, nextAt). The claim button (`DailyCoins.svelte`) is in the coins' panel in the header (the coin pill shows a gold dot while they wait) and in the wallet box on `/gamecenter/`.
- **Matches count only when played**: chess from 10 half-moves, Pixel-Pasch from 6 filled boxes of that seat, Pixel-Ships from 10 actions; a side that left (abandoned, no-show, left, removed, timeout) gets nothing. Guests get nothing; their seats don't matter.

The values were set from the real data (2026-11-11: Snake best 58, average 19; Sudoku easy best 1 min, typical 6; Pixelsweeper medium best 98 s). Change them in `rewards.py` only.

## Quests and badges (`quests.py`, `gamify.py`)

- **Daily quests**: three a day, one from each of three groups (daily puzzle; practice; harder), drawn with the day's secret seed (`daily.rng("quests:<day>")`): the same for everyone, unknown before midnight (Europe/Berlin). 75–135 coins each, more than the game itself brings. All three: the **daily bonus** (150).
- **Permanent quests**: 45, each with a badge in one of four rarities: common 50, rare 150, epic 400, legendary 1000 coins. `after` chains them (Sudoku 10 after the first Sudoku); a quest whose predecessor is open is shown locked, its progress still counts.
- **Progress is never counted along.** `gamify.metrics(user, day)` reads it from `runs`, `streaks`, `chess_games`, `pasch_players`, `ships_players`, the tournament entrants, `quests_done`, `badges`, `wallets` and `slot_spins`, for all time and for the day. `evaluate()` completes what is reached (pays, gives the badge, notifies) and runs again while completions unlock more (badges, coins, daily count). It runs after every game end and on `GET /api/gc/me` and `/quests`.
- **Catch-up**: the first evaluation of an account (`wallets.ready = 0`) completes everything played before silently and leaves one "welcome" notification with the sum; `housekeeping()` does it hourly for every account not seen yet, so the player list shows everyone's badges after the deploy.
- **Days in a row**: `active_days` gets the day of every finished run or match (and the old ones at catch-up).

**A new quest**: add it to `PERMANENT` (or a `DAILY_GROUPS` list) with a metric; if the metric is new, count it in `metrics()`. Ids must stay stable (they are refs of bookings and badges).

**A new game**: add its rule to `RUNS` (solo, ended through `games.finish`) or `MATCHES` plus a `match_finished` call in its store's `finish()`, and its group/icon to the quests if it gets some.

## Slot machine (`slots.py`)

Three reels with the same weighted strip (skull 5, heart 8, bell 6, star 4, emerald 3, diamond 2), one line. Three of a kind: diamond 150× (the jackpot, 1 in 2744), emerald 40×, star 20×, bell 12×, heart 8×, three skulls nothing ("Du bist gestorben"). A pair on the first two reels: 8/5/3/2/2×; a diamond on the first reel alone 2×. Bets 5, 10, 25, 50, 100.

`rtp()` computes the exact expected payout over all 216 combinations: **93 %** of the bet, 23 % of spins win something; the tests keep it between 85 and 97 %. A spin is one transaction: balance check, draw, `slot_spins` row, `slot-bet` and `slot-win` bookings; at most one spin per 900 ms per account (checked against the last spin in the database). The jackpot completes the legendary quest "Jackpot!". The browser animates the reels only after the answer and stops them on the drawn symbols.

Coins are play money: they can't be bought, sold or paid out, so the slot machine is no gambling in the legal sense (no stake of money value). Keep it that way.

The machine plays pixel sounds made with Web Audio (`games/beep.ts`, no files): lever and coin, a tick for each passing symbol, a thud per reel, a jingle per win, a fanfare for the jackpot and a falling tone for three skulls; the switch beside the title mutes them (`slots:muted` in local storage). **Autospin**: 10, 25, 50 or 100 spins in a row with the chosen bet, each one an ordinary request (the server doesn't know the difference). It stops when the count is done, on the stop button or Space, when the bet is more than the balance, on any error, when the tab goes to the background, when the page is left, and (switchable, on by default) on a win of 20× or more or the jackpot. Between spins it waits 350 ms (900 ms after a win) and never less than the server's gap; an hour of autospin stays below the per-account limit (3000 spins an hour). Space spins while the machine is on screen (not when a field, link or another button has the focus); the spin button stays focusable while the reels turn (`aria-disabled`), so Space never scrolls the page. The result line and the list of the last 8 spins keep their height, so nothing below moves.

## Giga-Slots (`giga.py`, `/gamecenter/giga/`)

The big machine, built for the swing: most spins lose, some pay back part of the bet, and very rarely a spin pays thousands of times the bet. Bets 10, 50, 100, 250, 500, 1k, 2.5k, 5k, 10k, 20k.

- **Reels**: ten reels of ten cells, each cell drawn on its own from `WEIGHTS` (skull 380, heart 160, bell 140, star 115, emerald 85, diamond 55, totem 8, crown 5, orb 3).
- **Lines**: 4 or more equal symbols in a row, a column or a diagonal (46 lines, `LINES`) pay by length (`LENGTHS` × `PAYS`, from 0.3× for four hearts to 650× for ten diamonds). The totem is a joker in any line (also in two at once); skulls pay nothing.
- **Patterns** multiply a line and stack: Kreuz (it shares a cell with another winning line) ×2, Stern (three or more lines through one cell) ×4 instead, Volle Linie (all 10) ×5.
- **Tumble**: winning lines vanish, the rest falls, new cells drop in from the top, until nothing wins (at most 40 steps).
- **Orbs** (×2 … ×100) left on the grid add up and multiply the spin's win, if it won anything.
- **Free spins**: 4/5/6+ crowns start 10/12/15 free spins with `FREE_WEIGHTS` (fewer skulls, more jokers and orbs). There every orb adds to a multiplier that stays for the rest of the round; 3 crowns in a free spin give 5 more (at most 50).
- **Cap**: one spin pays at most 5,000× the bet (free spins stop once it is reached).
- **Figures** (`scripts/giga-sim.py`, 7.2 million spins): payout 93.4 %, 33 % of spins win something (21 % less than the bet), free spins 1 in 470, 20× or more 1 in 191, 500× or more 1 in 7,950. They are in `giga.FIGURES` and on the page; run the script again after changing any number (two runs of 3.6 million differ by about one percent, so short runs say nothing).

The first version (13 Nov 2026, morning) paid clusters of touching symbols with the patterns Linie, Block and Volle Linie; old spins in the list still name those.

A spin is one request and one transaction (`POST /api/gc/giga/spin`): the server draws the whole spin with its tumble and free spins, books `giga-bet` and `giga-win` (ref = spin id) and stores a `giga_spins` row; the answer carries every grid, step, line, pattern and orb, and the browser only plays it back (`GigaMachine.svelte`). The win counts as earned with its profit over the bet, like the small machine. At most one spin per 1.2 s and 2000 an hour per account. Completed quests: "Kronjuwelen" (free spins, rare) and "Giga-Gewinn" (500× or more, legendary).

**Double or nothing** (`POST /api/gc/giga/gamble`, `{spin, pick: diamond|skull}`): after a win the player may bet the whole win on a fair coin, up to 5 times, within 10 minutes and only until the next spin (`giga_spins.open`). Each round books `giga-risk` (−stake) and on a hit `giga-double` (+2 × stake), ref `<spin>:<round>`. Neither counts as earned: a fair coin would otherwise raise the level at no cost.

The page: ten reels spin and stop one after the other from the left (a ding for every crown, higher with each); the winning lines of a step are drawn one by one across the grid with their amount and a jingle a step higher each time, patterns get a banner, the lines pop, the rest falls and the win counts up with coin blips; orbs light up one by one and multiply; free spins get an intro, a counter and the running multiplier on the display; 20×/100×/500× wins get "Großer/Mega/Giga-Gewinn" with coin rain (Giga flashes and shakes, never turns); a lost bet of 1,000 or more (or a quarter of the balance) gets "Giga-Verlust" with a skull rain. Space or a click on the grid fast-forwards, Turbo plays everything faster, autospin 10/25/50/100/250 stops like the small machine's (and at 100× when switched on). While a spin plays, the store holds back its polls (`holdNews`), so neither the header nor a toast gives the result away. Sounds are muted with `giga:muted`.

## Blackjack (`blackjack.py`, `/gamecenter/blackjack/`)

One player against the house, one hand at a time.

- **Rules**: six decks, shuffled fresh with `SystemRandom` before every hand (nothing to count). The dealer stands on every 17 (also soft) and peeks under an ace or a ten: a dealer blackjack ends the hand at once. Blackjack pays 3:2, a win 1:1, a tie (push) gives the bet back. Double on any first two cards (also after a split) for exactly one card. Split two cards of the same value (10, J, Q, K count alike) up to `MAX_HANDS` (4); split aces get one card each and can't be split or doubled again; 21 on a split hand is no blackjack. Insurance (half the bet, pays 2:1) is offered when the dealer shows an ace; with a blackjack it amounts to even money.
- **Bets**: 10 to 20,000 in steps of 10 (`MIN_BET`, `MAX_BET`, `BETS_STEP`), put together from the chips 10, 20, 50, 100, 150, 200, 500, 1000, 1500 (`CHIPS`). Multiples of 10 keep 3:2 and the half for insurance whole.
- **Figures** (`scripts/blackjack-sim.py`, basic strategy, 1.8 million hands): the house keeps 0.43 % per hand (`EDGE`, on the page), the player wins 43 % of hands (4.5 % blackjacks), 9 % are pushes.
- **A hand on the server**: `POST /api/gc/blackjack/deal` (`{bet}`) books `bj-bet` (ref = hand id), deals and stores a `bj_hands` row whose `state` holds the shoe and every card; `POST /api/gc/blackjack/act` (`{hand, action}`: hit, stand, double, split, insure, no-insure) checks the move against `actions()` and the balance, books the extra stake as `bj-bet` (ref `<id>:<n>`), applies it and, when the player is done, plays the dealer and settles. The payout is one `bj-win` booking (ref = hand id); its profit over everything staked counts as earned, like a slot win. At most one open hand per account (unique index); it stays open over a reload and `GET /api/gc/blackjack` brings it back. The browser never sees the shoe, and the hole card only once the hand is over. All requests share one limit (6000 an hour).
- **Quests**: "Natürlich!" (a blackjack, common) and "Kartenhai" (50 hands won, epic, after the first).
- **The page** (`Blackjack.svelte`, `PlayingCard.svelte`, `Chip.svelte`, `ChipStack.svelte`): the table is the page and comes first; below it "So geht Blackjack" explains the game for someone who never played, in five parts (goal and card values, how a hand goes, the moves with icons, special rules with the 3:2 against 1:1 payout, the table's figures), then the last hands. The table is green felt in a wooden rail: the dealer and the shoe at the top, the insurance arc and the result in the middle (a blackjack gets its own gold banner with crowns and "zahlt 3:2", a win says "zahlt 1:1"), the player's hands, and the bet field below them. The bet shows one stack per chip value seen from above, its chips pushed together so the height shows, the count below it; a click on a stack takes a chip back. The rail's slot holds the chip tray while betting and the moves during a hand: each move has an icon, its name and one line on what it does or why it can't be done now ("nur bei zwei gleichen Werten"). The bar below has balance, bet, Undo/Clear/Deal and the sound switch; the keys are listed on their own below it (not on touch screens). Chips are round pixel chips on a 16 × 16 grid (`Chip.svelte`, 64 px in the tray, 48 px in the bet, 32 px on phones). The class is `.poker-chip`: `.chip` is a global class of layout.css (a white box). Chips stay on the bet after a hand, so "Deal" plays the same bet again. The cards of an answer fly one after the other out of the shoe (the start offset is measured per card), the hidden card is turned over by a squeeze (nothing rotates). Sounds are muted with `blackjack:muted`; while cards are dealt the store holds back its polls (`holdNews`).

## Pixellette (`roulette.py`, `rouletteroutes.py`, `/gamecenter/roulette/`)

European roulette (one zero) at tables: alone against the bank, or with whoever sits down. Accounts only (the chips are coins).

- **Bets** (`roulette.SPOTS`): a single number `n0`…`n36` pays 35:1; `red`, `black`, `odd`, `even`, `low` (1–18), `high` (19–36) pay 1:1; the dozens `d1`–`d3` and the columns `c1`–`c3` pay 2:1. Zero makes every outside bet lose (no "la partage"). Every spot pays back 36/37 on average: the house keeps 2.7 % (`table().edge`). Up to 20,000 a round per player (`MAX_TOTAL`), in steps of 10, from the chips 10 … 1500. Splits, streets and corners are left for later.
- **Tables** live in memory (`tables`), like a Stadt, Land, Fluss room: an account opens one (`POST /api/roulette/tables`, `public` puts it in the list), others sit down with the code or link (`POST tables/{id}/join`, up to `MAX_SEATS` 6). One table per account: sitting down elsewhere leaves the old one. The host can switch the list on and off, take players off the table and close it; when the host leaves, the next seat becomes host, the last one out closes the table. A seat disconnected for 2 minutes is freed, a table without a spin for 30 minutes closes. A restart of the api closes all tables (nothing is lost: every played round is booked).
- **A round**: in `betting` each seat sends its whole set of bets after every change (`bets`, with the round; checked against the balance and the limit, not booked yet). Alone, `ready` ("Drehen") spins at once. With others the first chip starts a countdown (`BET_MS` 25 s); it spins when it runs out or when every connected seat said `ready` ("Fertig") and somebody has chips. A seat without chips may watch. **The spin** (`_spin`): the number comes from `SystemRandom`; for every seat with chips, in one transaction, a `rl_rounds` row, the bet (`rl-bet`, −staked, ref = row id) and the win (`rl-win`, everything that comes back, ref = row id, its profit over the bet counts as earned like the other casino games); a seat that can no longer pay is skipped. Then `spin` for `SPIN_MS` + `RESULT_MS` (the browsers roll the ball and show the result), then the next round.
- **Table standing**: each seat's profit since it sat down (`net`), rounds and best win; shown sorted on the page. Everybody plays against the bank; nobody pays anybody.
- **Quests**: "Volltreffer" (a win on a single number, rare) and "Tischgesellschaft" (a round with others at the table, common).
- **WebSocket** `/api/roulette/ws/{id}` (no hello: the session says who it is). From the browser: `bets` (`round`, `bets`), `ready` (`round`, `ready`), `leave`, host: `public`, `kick` (`name`), `close`. From the server: `state` (each seat its own view: phase, countdown, number, history, all seats with their chips, ready, standing and last round, the own balance and last bets), `error`, `closed`, `kicked`. HTTP: `GET table` (rules), `GET tables`, `GET tables/{id}`, `POST tables`, `POST tables/{id}/join`, `GET me` (own table, rounds, profit, best, single numbers hit).
- **The page**: the hub (`/gamecenter/roulette/`: open a table, join by code, open tables, own figures, rules for beginners) and the table (`tisch/?t=CODE`, prerendered; coming there sits down). `RouletteTable.svelte` puts the wheel and the board on the felt, the chip tray (pick the chip) in the rail, the bar (Undo, Clear, Repeat, ×2, "Drehen" or "Fertig", the countdown) below and the standing under it. `RouletteWheel.svelte` stands still; only the ball runs round the rim, slows down and drops into the pocket (worked out per frame, upright numbers, nothing turns). `RouletteBoard.svelte` is wide on desktops and upright on phones (`spots.ts` has both grids); a click lays the chosen chip, a right click takes one back, hovering an outside bet lights its numbers, the others' chips show as marks in their seat colours, after the ball the number flashes and paying spots show their win. While the ball rolls the store holds back its polls (`holdNews`) and the balance and standing wait. Sounds are muted with `roulette:muted`.

## Stakes in multiplayer lobbies

The host of a chess, Pixel-Pasch or Pixel-Ships lobby picks a stake per seat (`gamify.STAKES`: none, 10, 25, 50, 100, 250, 500, or `CUSTOM`; `StakePicker.svelte`). **Custom pot** (`CUSTOM` = -1): every player with an account enters their own amount in the lobby (message `pledge` with `amount`, 0 to `PLEDGE_MAX` 1,000,000, `gamify.check_pledge`; the lobby keeps `pledges` by account and shows each seat's amount); a change makes the others confirm again. At the start each pays their own amount (`take_stakes(..., pledges)`, bookings marked `custom`), the game's `pot` is the sum and is shown as "Pot"; settling is the same as always: the winner takes all, a shared first place shares, a draw or abort gives each their own amount back. `staked()` returns `CUSTOM` for such a game, `pledges_of()` reads the amounts back after a restart (chess rematch, the rematch lobbies of Pixel-Pasch and Pixel-Ships start with the old amounts). With a stake only accounts can join (the join refuses guests, the host can't pick one while a guest sits there); changing it makes the others confirm again.

- **Start**: `insert_game()` of the game's store calls `gamify.take_stakes()` in its transaction: every seat pays (`stake` booking, ref `<game>:<id>`) or nobody does and the game isn't stored; the message names who has too few coins. Pixel-Pasch needs two players for a stake.
- **End**: `finish()` calls `gamify.settle_stakes()` for finished and aborted games: the pot (the sum of the stakes really booked) goes to the winner (`pot`), a shared first place shares it (odd coins to the first), a draw or an aborted game gives every stake back (`stake-back`). A seat that left has lost: the other one wins the pot.
- **Restarts**: the stake of a running game is read back from its bookings (`gamify.staked`); settling works from the bookings too, so it pays once whatever happens in between. Rematches keep the stake.
- Stakes and pots are transfers between players: they never count as earned (no levels from them). The usual coins for playing a match come on top.

## Notifications

`notifications` rows: `quest` (a completed quest, with its texts), `reward` (coins for a match or tournament: the solo games show them on their result card instead) and `welcome` (the catch-up). The newest 200 per account are kept.

The browser (`src/lib/gamecenter/store.svelte.ts`) asks `GET /api/gc/me?after=<last id>` every 30 s while the tab is visible (2 min when hidden) and at once on the window event `gc:refresh`, which `GameRun` sends when a run of an account ends and `GameSocket` when a message says a match is finished. New notifications become toasts (`Toasts.svelte`): bottom right, on phones at the top, at most two at once (the others wait), 6.5 s each (paused under the pointer), never focused, so they take no keys or clicks from the game. Their ids go into `sessionStorage` (`gc:toasted`) so a reload doesn't show them twice; at page load only unseen ones younger than 3 minutes are shown. Opening the notification center marks everything seen.

## Players and profiles

`GET /api/gc/players?q=` lists accounts with "Mit meinem Namen auf Bestenlisten erscheinen" on, by coins earned, with level, badges, quests and their three rarest badges. `GET /api/gc/players/<name>` is the profile: level, coins earned, badges with dates, every permanent quest with progress, matches, days in a row, figures per game. Accounts with leaderboards off have no public profile (404), only their own. The balance is only in one's own profile. Avatars are drawn in the browser from the name (`Avatar.svelte`, a mirrored 5 × 5 pattern), nothing is uploaded.

## API

All under `/api/gc/`, JSON, errors as in [accounts.md](accounts.md#endpoints).

| Method and path | Who | Result |
|---|---|---|
| `GET /catalog` | everyone | rewards per game and mode, permanent and daily quests, rarities, the slot table |
| `GET /quests` | everyone (progress with an account) | today's three quests, the bonus, every permanent quest, `nextAt` |
| `GET /me?after=` | account | balance, earned, level, unseen count, notifications |
| `POST /notifications/seen` | account | `{upTo}`: marks them seen |
| `GET /history?before=` | account | own bookings, 30 at a time |
| `GET /slots` | everyone (spins with an account) | table, balance, the last 12 spins |
| `POST /slots/spin` | account | `{bet}`: the spin, `times`, new balance, quests completed |
| `GET /giga` | everyone (spins with an account) | Giga-Slots table, balance, the last 12 spins |
| `POST /giga/spin` | account | `{bet}`: the whole spin (rounds, steps, orbs, free spins), new balance, quests completed |
| `POST /giga/gamble` | account | `{spin, pick}`: double or nothing on the newest spin's win |
| `GET /blackjack` | everyone (hands with an account) | the table, balance, the open hand, the last 12 hands |
| `POST /blackjack/deal` | account | `{bet}`: a new hand (may be over at once) |
| `POST /blackjack/act` | account | `{hand, action}`: one move; the hand, new balance, quests completed |
| `GET /players?q=` | everyone | the player list |
| `GET /players/{name}` | everyone | a profile |

Stakes have no routes of their own: the lobbies take `stake` (create body, the host's `stake` message in Pixel-Pasch and Pixel-Ships, `settings` in chess), and lobby and game views carry it.

Finished runs of accounts carry `reward` (`{coins, lines, balance}`) in `/api/games/…`; `lines` are ids (`base`, `speed`, `clean`, `tries`, `score`, `best`, `played`, `limit`, `match`, `win`, `draw`) the browser names.

## Data

Migration 14 adds `rl_rounds` (one row per player and round: table code, number, staked, payout, bets, single number hit, players). Migration 13 adds `bj_hands` (bet, staked, payout, label, the state with shoe and cards, start and end). Migration 11 adds `giga_spins` (bet, win, payout after double or nothing, times in hundredths, label, best pattern, free spins played, gamble rounds, open). Migration 9 in `db.py`: `wallets`, `coin_tx`, `quests_done`, `badges`, `active_days`, `notifications`, `slot_spins`, all `ON DELETE CASCADE` with the account and part of the data export (`gamecenter`). The Datenschutzerklärung describes them (section "Gamecenter").

## Frontend

| File | Content |
|---|---|
| `src/lib/gamecenter/store.svelte.ts` | `gc` state (balance, level, notifications, toasts), polling, `loadCatalog()` |
| `CoinPill.svelte` | the coins in the header and the notification center; the number is always five characters wide at most (`coinsShort`: 9.999, 16,1k, 125k, 1,2M; the full one in the title), so a growing balance never moves the tabs; signed in it takes the room of the account name, below 1350px only the coin, and the tabs get their own row from 1295px (`.bar:has(.pill)` in Header.svelte, `--header-h` in layout.css) |
| `Toasts.svelte` | the toasts, mounted in `+layout.svelte` |
| `RewardHint.svelte` | the coin chip beside every game's title (GameShell) with the rules |
| `CoinReward.svelte` | coins on the result card (ResultCard's `reward`) |
| `Badge.svelte`, `Avatar.svelte`, `QuestCard.svelte`, `SlotMachine.svelte` | the parts of the pages |
| `GigaMachine.svelte` | the Giga-Slots with their playback, double or nothing and autospin |
| `Blackjack.svelte`, `PlayingCard.svelte`, `Chip.svelte`, `ChipStack.svelte` | the Blackjack table, its cards, chips and chip stacks |
| `roulette/` | `RouletteTable`, `RouletteWheel`, `RouletteBoard`, `spots.ts`, `connection.svelte.ts` |
| `routes/gamecenter/` | `/gamecenter/` (balance, the machines and Blackjack as tiles, today, rewards, bookings), `automat/` (Pixel-Bandit), `giga/` (Giga Pixel-Bandit), `blackjack/` (Pixel-Jack), `roulette/` and `roulette/tisch/` (Pixellette), `quests/`, `spieler/`, `profil/?name=` |

The Gamecenter has no tab (the header is full); it is reached from the coins in the header, the Games menu, its card among the games on `/games/` and the footer ("Mehr"). `GamecenterCards.svelte` draws its cards like the games' (Gamecenter, slot machine, Giga-Slots, quests, players, each with a live line for accounts; `cards` picks them, `inline` joins the surrounding grid): the Gamecenter card on `/games/`, the two machines as tiles on `/gamecenter/`, each leading to its own page.

## Tests

`app/api/test_gamecenter.py`: reward rules, levels, slot odds and payout, the whole way of a solved Wordle (reward, no double pay, quests, notifications), daily quests and bonus, the daily limit, the silent catch-up, matches through the real stores, a failing hook, the slot machine (balance, gap, jackpot), privacy of profiles, export and deletion.

`app/api/test_roulette.py`: spots, payouts and the 2.7 % edge, checked bets, a table alone (bets, refusals, the spin with its bookings and quest, the next round), with others (the countdown, "Fertig", a seat with too few coins, both paid), all ready spins at once, the host leaving, one table per account, full tables, export and deletion.

`app/api/test_blackjack.py`: totals, the dealer (soft 17, peeking), every payout, doubles, splits (aces, tens, four hands), insurance, 3,000 random hands within the rules, the routes with their bookings, an open hand over a reload, the quests, export and deletion.

Limits of this first version: the Pixel-Quiz and Stadt, Land, Fluss keep nothing on the server, so they bring no coins or quests; "every game" means the eight with stored results.
