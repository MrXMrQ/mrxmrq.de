# Pixel-Link

Pixel-Link is the site's URL shortener: a long address becomes `https://mrxmrq.de/s/<code>`. Links belong to accounts; the owner creates, edits, switches off and deletes them and sees how often they were opened. It lives in the existing stack (Python API + SQLite + nginx, no new service, no new database).

| Where | What |
|---|---|
| `/pixel-link/` | the page: create, own links (search, filter, sort, statistics, QR code, edit, switch off/on, delete), "Link prüfen" for everyone |
| `/s/<code>` | the redirect (api, through nginx) |
| `/pixel-link/{unbekannt,abgelaufen,aus,zu-viele,fehler}/` | status pages that nginx shows under `/s/<code>` when a link leads nowhere |
| `app/api/linkrules.py` | destination, alias and code rules, bot detection, referrer domain (pure, no database) |
| `app/api/linkdb.py` | queries (tables of migration 6) |
| `app/api/linkroutes.py` | redirect, `/api/links/` routes, limits, click counter |
| `app/src/lib/links/` | browser side: `logic.ts` (types, helpers, tested), `api.ts`, components, `status.ts` (texts of the status pages) |

## How a Redirect Works

```
GET /s/abc2345 ──▶ nginx location /s/ ──▶ api follow()
                                             │ code format ok? one indexed lookup (UNIQUE code, NOCASE)
                                             │ state: active / disabled / blocked / expired (checked here, every time)
                                             ├─ active  → 302 Location: <destination>, Cache-Control: no-store
                                             │            click counted in memory (Clicks), stored in batches
                                             └─ else    → 403 / 404 / 410 / 429
nginx (proxy_intercept_errors) ──▶ shows /pixel-link/<status>/ with that status code
```

- **302, not 301.** A 301 is cached by browsers for good; a link could then never be changed, switched off or expire for someone who opened it once. The redirect carries `Cache-Control: no-store` (set for every API answer) and the status pages `no-store` from nginx, because 404 and 410 may otherwise be cached heuristically. The next request after an edit already uses the new state; this is tested.
- Codes compare without case (`/s/Discord` = `/s/discord`); a trailing slash is fine. Codes are `[A-Za-z0-9_-]{1,32}`; anything else is a 404 without a database query.
- `HEAD` is answered like `GET` but never counted. Other methods are refused by nginx.
- nginx drops the visitor's cookie on `/s/` (the redirect needs no login) and passes the IP as `X-Client-IP` (Cloudflare's `CF-Connecting-IP`) for the limits.
- The status pages are prerendered at `/pixel-link/<status>/` and get their content from a server `load` (baked into the page): in the browser the address is `/s/<code>`, where a universal `load` would run again without its parameter. `paths.relative: false` (absolute `/_app/` asset paths) lets them load under any `/s/…` address. They read the code from the address and offer "Link prüfen" for expired and switched-off links.

| Status | When | Page |
|---|---|---|
| 302 | active | (redirect) |
| 403 | switched off by the owner, or blocked by the operator | `aus` |
| 404 | unknown, deleted, malformed | `unbekannt` |
| 410 | expiry date passed | `abgelaufen` |
| 429 | too many requests or too many unknown codes from one IP | `zu-viele` |
| 5xx | api down or broken | `fehler` |

## Data

Migration 6 in `db.py` (`PRAGMA user_version` 6):

| Table | Columns |
|---|---|
| `links` | `id`, `code` (UNIQUE, `COLLATE NOCASE`: the redirect's index), `target` (normalised), `user_id` (→ users, `ON DELETE CASCADE`; nullable for later system links), `custom` (alias), `enabled` (owner), `blocked` (operator), `expires_at`, `created_at`, `updated_at`, `clicks`, `bot_hits`, `last_click_at`, `reports`, `reported_at` |
| `link_days` | `link_id`, `day` (Europe/Berlin, like the games), `clicks` |
| `link_referrers` | `link_id`, `host` (domain only, `""` = none sent), `clicks`; at most 20 domains per link, the rest as `andere` |

Deleting a link deletes its statistics; deleting an account deletes its links. The account export (`/api/export`) contains every link with its statistics (`kurzlinks`). Times are ISO strings in UTC.

## Statistics

What is stored per link: clicks per day, clicks per referring domain, total clicks, requests by bots, time of the last click. No IP address, no full referrer, no User-Agent, no cookie, no fingerprint, nothing per visitor.

- **A click is a redirect request, not a person.** It is a `GET` that is not from a known bot and not a repeat: the same IP on the same link within 30 seconds counts once (reloads, double clicks, prefetches). The IP is used for that only in memory and forgotten after 30 seconds. One IP can be many people (office, mobile networks), one person many IPs; the page says "Aufrufe", never "Besucher".
- **Bots** are recognised by their User-Agent (crawlers, link previews of Discord, WhatsApp, Telegram, Slack, Facebook, Mastodon …, HTTP libraries, headless browsers; none at all counts as bot) and counted apart as "von Bots & Vorschauen". Bots that pretend to be browsers count as clicks; the list in `linkrules.BOT` can never be complete.
- **Referrer**: only the domain, `www.` dropped, and only if the browser sends one (many apps and privacy settings don't: "direkt / unbekannt"), so the numbers per domain are a lower bound.
- **Writes**: `Clicks` counts in memory and stores one transaction every 5 seconds (and when the api stops; the owner's list and statistics flush first so a click just tried shows up). If writing fails the counts are kept for the next try. A crash loses at most the last 5 seconds.

## Security

- **Destinations** (`linkrules.normalise_url`): only `http`/`https`; `javascript:`, `data:`, `file:`, `ftp:`, `mailto:` … refused. No user name or password in the address (`https://bank.de@evil.com`), no backslash in the host, no whitespace or control characters (no header injection), at most 2048 characters. Hosts: real domains (ASCII/punycode via IDNA) or public IP addresses; `localhost`, private, loopback, link-local (`169.254.169.254`) and `.local`/`.internal`/… are refused. Short links of this site as destination are refused (no chains), other pages of the site are fine. A missing scheme means `https://`; scheme and host are lower-cased, default ports dropped, non-ASCII characters percent-encoded. The `Location` header only ever holds this normalised form.
- **The server never fetches a destination** (no SSRF). Destinations are not checked against malware lists either; that is what reports and blocking are for.
- **Aliases**: 3–32 characters `[A-Za-z0-9_-]`, starting and ending with a letter or digit (no `..`, `/`, `%`), reserved words refused, unique without case at the database level (a race ends as 409).
- **Random codes**: 7 characters from `abcdefghjkmnpqrstuvwxyz23456789` (no look-alikes), about 27 billion; the UNIQUE index decides, a taken code means drawing again (8 tries, then 503).
- **Owners**: every `/api/links/<id>` query has `AND user_id = ?`; a foreign link answers 404 like a missing one. Request bodies are Pydantic models with `extra="forbid"`: owner, counters, `blocked` or `code` in a request are a 400. Writes need the session cookie (SameSite=Lax) and pass the API's Origin check.
- **Limits** (memory only, IPs at most an hour, like the other limits): redirects 600 per IP in 10 minutes; unknown codes 30 per IP in 10 minutes, then that IP gets 429 for redirects and checks (guessing codes gets nowhere); checks 60 per IP in 10 minutes; new links 60 per IP an hour, plus per account `LINKS_PER_DAY` in 24 hours and `LINKS_MAX` in total (counted in the database, so they survive restarts; a counter in memory also knows links deleted again, deleting makes no room in the daily limit); edits 120 per account an hour; reports 10 per IP an hour, one per IP and link an hour counts.
- **Abuse**: only accounts create links (no anonymous links; sign-up is limited to 5 per IP an hour). `LINKS_CREATORS` restricts creating to named accounts, and the site runs with such a list: links are checked by nobody, and phishing under `mrxmrq.de/s/` could get the whole domain on a block list. A new account gets the right when its name is added to `app/.env` and the api is restarted. "Link prüfen" shows where a code leads without opening it; "Link melden" stores a counter and logs `Pixel-Link /s/<code> gemeldet` (`docker compose logs api`). The operator blocks links with `admin.py`; the owner then can neither switch them on nor change them, only delete them. No CAPTCHA: accounts, quotas and limits are enough for a small site; add one only if spam shows up.

## Configuration

In `app/.env` (all optional), passed to the api by `docker-compose.yml`:

| Variable | Default | |
|---|---|---|
| `LINKS_PER_DAY` | 30 | new links per account in 24 hours |
| `LINKS_MAX` | 500 | links per account |
| `LINKS_CREATORS` | empty | comma-separated account names that may create links; empty = every account |

Changes need `docker compose up -d api` (the api reads them at start).

## Moderation

```bash
cd app
docker compose exec api python admin.py links                   # the 50 newest links
docker compose exec api python admin.py links youtube           # code, destination or owner contains "youtube"
docker compose exec api python admin.py links reported          # reported links, newest report first
docker compose exec api python admin.py links block <code>      # no more redirect (403), owner can't undo it
docker compose exec api python admin.py links unblock <code>    # allowed again, reports cleared
docker compose exec api python admin.py links dismiss <code>    # reports cleared, link unchanged
docker compose exec api python admin.py links delete <code>
```

## Endpoints

JSON under `/api/`, errors like the accounts API: `{ "error": "<German message>", "field"?: "target|alias|expiresAt" }`.

| Method and path | Who | Body / query | Result |
|---|---|---|---|
| `GET /s/<code>` | everyone | | 302 or 403/404/410/429 |
| `GET /api/links` | account | | `{ links, quota: { perDay, max, today, total }, canCreate }` |
| `POST /api/links` | account | `target`, `alias?`, `expiresAt?` (ISO with time zone, 1 minute to 5 years ahead) | `201 { link, quota }` |
| `POST /api/links/<id>` | owner | any of `target`, `enabled`, `expiresAt` (`null` clears it) | `{ link }` |
| `POST /api/links/<id>/delete` | owner | | `{ ok, quota }` |
| `GET /api/links/<id>/stats?days=7\|30\|90` | owner | | `{ since, today, days: [{ day, clicks }], referrers: [{ host, clicks }], link }` (days without clicks are missing) |
| `GET /api/links/check/<code>` | everyone | | `{ code, state, target }` (`target` only while active) |
| `POST /api/links/report` | everyone | `code` | `{ ok }` |

A link: `{ id, code, path, target, custom, state: active|disabled|expired|blocked, enabled, blocked, expiresAt, createdAt, updatedAt, clicks, bots, lastClickAt }`. The page builds the short URL from its own origin plus `path`.

## Frontend

- Nav: section `pixel-link` in `src/lib/nav.ts` (tone `diamond`, icon `link`, `also: ['/s/']` so the status pages under `/s/…` belong to it). On phones the header's tab strip scrolls sideways and keeps the current tab in view.
- QR codes: `qrcode-generator` (MIT, bundled at build time), level M, drawn as pixel squares, always dark on light (also in the dark theme, for scanners); download as SVG or PNG.
- Destinations are shown without `https://` and with readable umlauts, but internationalised domains stay as `xn--…`, so a look-alike domain can't pass as the real one.
- Expiry dates use `<input type="datetime-local">` (the visitor's time zone) and travel as ISO UTC.

## Deployment

The first start of the new api applies migration 6 (adds three tables, changes nothing else). Back up the database first:

```bash
cd app
docker compose exec api python -c "import sqlite3; sqlite3.connect('/data/accounts.db').backup(sqlite3.connect('/data/accounts.db.bak-pre-links-$(date +%F)'))"
docker compose up -d --build
docker compose exec api python -c "import db; print(db._conn.execute('PRAGMA user_version').fetchone()[0])"   # 6
curl -sI https://mrxmrq.de/s/gibtsnicht | head -1        # HTTP/2 404 (the Pixel-Link page)
curl -sI https://mrxmrq.de/pixel-link/ | grep -i cache   # cache-control: no-store
```

Cloudflare: redirects and the status pages are `no-store` and have no file extension, so Cloudflare's default rules don't cache them. A custom cache rule for `/s/*` must not be added.

## Tests

```bash
cd app
npm run api:test                                      # all api tests, Pixel-Link in api/test_links.py
cd api && .venv/bin/python -m unittest -v test_links  # only Pixel-Link
cd .. && npm run test:links                           # browser helpers (src/lib/links/logic.test.ts)
```

`test_links.py` covers URL rules and refusals, aliases, codes and a forced collision, the redirect and its headers, unknown/malformed/expired/disabled/blocked links, a changed destination, owners vs. others vs. guests, cross-site writes, extra fields, account deletion and export, click counting (bots, repeats, HEAD, days, referrers and their cap, failed writes, deleted links), code guessing, quotas, `LINKS_CREATORS`, checks and reports, and the migration from schema 5 including the index used by the lookup. In development `/s/` is proxied by Vite to the api, so dead links show the api's JSON instead of the status pages (those need nginx).

## Limits and Ideas

- Click numbers are redirect requests with a best-effort bot filter, not people.
- A deleted code is free again; someone else could take a deleted alias and old printed links would lead there.
- Destinations are not checked against malware or phishing lists; reports reach the operator only through `admin.py` and the api log.
- Later, without changing the core: password-protected links (a column + an interstitial page), tags, custom domains (nginx `server_name` + a `domain` column in the unique key), more detailed analytics.
