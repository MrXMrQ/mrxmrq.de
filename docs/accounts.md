# Accounts

Accounts exist for the browser games: results, best values and streaks per player, and leaderboards. An account is a **username and a password, nothing else**: no e-mail address, no real name, no birthday (data minimisation, Art. 5 DSGVO).

## Overview

```
browser ──▶ cloudflared ──▶ web (nginx) ──/api/──▶ api (Python, FastAPI) ──▶ SQLite (volume accounts-data)
                              sets X-Client-IP      internal network api-net, no internet
```

- **Website**: static as before. The Konto page (`/account/`) and the header ask `/api/me` in the browser who is logged in (`src/lib/account.svelte.ts`).
- **api** container: [`app/api/`](../app/api/), Python 3.12 with FastAPI, uvicorn, argon2-cffi and tzdata (pinned in `requirements.txt`), `sqlite3` from the standard library. It also serves the games under `/api/games/` ([games.md](games.md)). One process, read-only, non-root, no capabilities, only on the internal network `api-net` (no internet access).
- **Network** `api-net` is internal (no internet) and has its own small range `10.91.0.0/29`, because Docker's default address pools are used up on this server.
- **nginx** proxies `/api/` (GET/POST, bodies up to 8 KB) and passes the visitor IP from Cloudflare's `CF-Connecting-IP` as `X-Client-IP`. nginx writes no access log.

## Data

| Table | Columns |
|---|---|
| `users` | `id` (internal number, so a rename never breaks results), `name` (unique, case-insensitive), `password_hash`, `recovery_hash`, `leaderboards`, `replays` (Sudoku replays recorded and shown, on by default), `created_at`, `password_changed_at` |
| `sessions` | `token_hash`, `user_id`, `created_at`, `expires_at` |

The games add `puzzles`, `runs` (one row per game played) and `streaks` ([games.md](games.md#data)), Pixel-Link adds `links`, `link_days` and `link_referrers` ([links.md](links.md#data)); runs, streaks and links reference `users(id)` with `ON DELETE CASCADE`, so deleting an account removes everything that belongs to it. Guest runs have no user and are deleted after 7 days. Schema changes are steps in `MIGRATIONS` in `db.py` (`PRAGMA user_version` counts the applied ones).

## Security

- **Passwords**: Argon2id (RFC 9106 low-memory profile, 64 MiB), at most two hashes at a time. Before hashing, the password is mixed with `ACCOUNTS_PEPPER` (HMAC), a secret that is only in `.env`, never in the database. Hashes made with older settings are upgraded at the next login.
- **Rules**: at least 10 characters, not one of the most common passwords, not containing the username.
- **Recovery code**: 20 characters of Crockford base32 (100 bits), shown once at sign-up; stored as HMAC. With name + code a new password can be set; the code is then used up and replaced, every other session ends. Look-alikes (O/0, I/L/1) and missing dashes are accepted when typing.
- **Sessions**: 32 random bytes in the cookie `__Host-session` (HttpOnly, Secure, SameSite=Lax, path `/`); the database stores only an HMAC of it. Valid 30 days, extended when used.
- **Cross-site requests**: writes need JSON (`Content-Type: application/json`) and, if the browser sends an `Origin`, it must match the host.
- **Attempt limits** (memory only, never on disk): login 20 failures per IP and 8 per name in 15 minutes; sign-up 5 per IP per hour; recovery 10 per IP and 5 per name per hour. Unknown names take as long to fail as known ones.
- **Errors** are logged without request data (no names, no passwords).

## Endpoints

All JSON, all under `/api/`. Errors: `{ "error": "<German message>", "field"?: "name|password|current|adult" }`.

| Method and path | Body | Result |
|---|---|---|
| `GET /api/health` | | `{ ok }` |
| `GET /api/me` | | `{ user: { name, createdAt, leaderboards, replays } \| null }` |
| `POST /api/register` | `name, password, adult` | `201 { user, recoveryCode }` + session |
| `POST /api/login` | `name, password` | `{ user }` + session |
| `POST /api/logout` | | session ended |
| `POST /api/recover` | `name, code, password` | `{ user, recoveryCode }` (new code) + session |
| `POST /api/password` | `current, password` | other sessions end |
| `POST /api/recovery-code` | `password` | `{ recoveryCode }` |
| `POST /api/settings` | `leaderboards?`, `replays?` (each only when it changes) | `{ user }` |
| `GET /api/export` | | JSON file with everything stored (Art. 15/20 DSGVO), including all games played, streaks, short links with their statistics and the Gamecenter (coins with every booking, quests, badges, days played, slot spins, notifications) |
| `POST /api/delete` | `password` | account and all its data deleted (Art. 17 DSGVO) |

## Moderation

There is no admin page on purpose. On the server:

```bash
cd app
docker compose exec api python admin.py list
docker compose exec api python admin.py rename <name> <new name>
docker compose exec api python admin.py delete <name>
docker compose exec api python admin.py links …   # Pixel-Link: list, reported, block, unblock, dismiss, delete (see links.md)
```

The same as scripts (from anywhere, they find `app/` themselves):

```bash
app/scripts/set-password.sh <name> <password>   # or without <password>: asks, hidden and twice
app/scripts/delete-user.sh                      # numbered list of accounts (names only), pick one, confirm with j
app/scripts/restart-site.sh                     # web, api and stats exporter restarted, waits until healthy
app/scripts/backup-db.sh                        # checked copy of the database, see Backups
app/scripts/restore-db.sh <backup.db.gz>        # puts a backup back, asks first
```

- `set-password.sh` passes the password on stdin to `admin.py password <name>`, which hashes it like the site (argon2 + pepper), logs out every device of the account and keeps the recovery code. Any password is accepted; one the site itself would refuse (shorter than 10 characters, too common, contains the name) gets a warning. A password given as an argument stays in the shell history.
- `delete-user.sh` lists with `admin.py names` and deletes with `admin.py delete`: the same as *Konto löschen* (Art. 17 DSGVO), can't be undone; games and tournaments with others stay for them without the account.
- Only the server's operator: each script stops unless it runs as the owner of the checkout (`server`) or root, and the scripts are `chmod 700` (git only keeps the executable bit: after a fresh clone run `chmod 700 app/scripts/*.sh` again). Behind that, `docker compose exec` needs the Docker socket (root and the `docker` group). Nothing of it is reachable from the web: `admin.py` has no route, and the web image only contains the built site. Members of the `sudo` group can still become root and do anything.
- `restart-site.sh` recreates the containers from the images built already (no new code): Pixel-Quiz and Stadt, Land, Fluss games, Pixel-Kino rooms and open lobbies end, stored games go on.

## Backups

`app/scripts/backup-db.sh` runs nightly from the crontab of the user `server` (03:30, log in `backup.log` next to the copies). It writes `/home/server/backups/mrxmrq/accounts-<date>.db.gz`: `admin.py backup` makes a consistent copy with `VACUUM INTO` while the API keeps running, the script checks it with `PRAGMA integrity_check` before it counts and deletes copies older than 30 days. The folder is on `sda`, Docker on the NVMe, so a broken disk or `docker compose down -v` leaves the backups alone; there is no copy outside the house yet.

Copies hold hashes and game data, so the folder is `700` and the files `600`. The Datenschutzerklärung names the 30 days: a deleted account is gone from the backups after that time. Don't keep other copies of the database in the volume, they would outlive that promise.

`app/scripts/restore-db.sh <backup.db.gz>` saves the current state, stops the api, replaces the database, removes the old WAL and starts the api again. Without the `ACCOUNTS_PEPPER` of the time the backup is useless (no password fits, the daily puzzles change), so the pepper is kept in the password manager, not next to the backups.

## Configuration

`ACCOUNTS_PEPPER` in `app/.env` (required, Compose refuses to start without it):

```bash
openssl rand -hex 32
```

**Never change or lose it**: every password and recovery code depends on it. Keep a copy with the backup of the `accounts-data` volume.

## Development

```bash
cd app
npm run api:setup     # once: Python venv in api/.venv with the pinned packages
npm run api:dev       # API on :3000 with a fixed dev pepper, database in .dev-data/
npm run dev -- --host # Vite proxies /api to it
npm run api:test      # end-to-end tests against a throwaway database
```

Locally the cookie is called `session` and has no `Secure` flag (`COOKIE_SECURE=0`), so login works over plain http.

## Legal

- Impressum and Datenschutzerklärung: `src/routes/impressum/`, `src/routes/datenschutz/`. The operator's details (`PUBLIC_IMPRESSUM_*`, `PUBLIC_DATENSCHUTZ_BEHOERDE*`) live only in `app/.env`, never in Git; Compose passes them to the web build as build args and [`src/lib/legal.ts`](../app/src/lib/legal.ts) reads them. The production build stops and names the missing entries while one is empty.
- The session cookie and the theme in local storage are strictly necessary (§ 25 Abs. 2 Nr. 2 TDDDG): no consent banner.
- Accounts from 18 (checkbox at sign-up).
- Whenever something new is stored (game results, new cookies), update the Datenschutzerklärung and its date.
