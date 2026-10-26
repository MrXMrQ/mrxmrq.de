# Pixel-Kino

Pixel-Kino ("Watch Together") is its own tab at `/pixel-kino/`, next to Pixel-Link: an account opens a room, shares the invitation link, and everyone in it watches the same YouTube video at the same moment, with a chat beside it. Up to 12 people per room; guests join with a name, like in the Pixel-Quiz and Pixel-Pasch, whose lobby code (`rooms.py`, `GameSocket`, seat tokens) it reuses. The host steers (video, start, pause, seeking), everyone else follows.

```
browser ──HTTP /api/kino/rooms…────▶ api (kinoroutes.py, kino.py)   rooms in memory only
   │     ──WS /api/kino/ws/<room>──▶   playback commands, chat, player reports, clock sync
   └──── YouTube IFrame Player API (youtube-nocookie.com), only after consent, straight from the browser
```

## Provider

YouTube only, through its official IFrame Player API. A video is an 11-character id read from a link (`watch?v=`, `youtu.be/`, `shorts/`, `embed/`, `live/`, `music.youtube.com`, or the bare id; `t=`/`start=` become the start). Other hosts, playlists without a video, look-alike domains, user names in the link, odd ports and other schemes are refused (`kino.youtube_video`). The server never contacts YouTube (the api has no internet); title and length come from the host's player.

What YouTube decides stays with YouTube: videos whose owners forbid embedding (errors 101/150), private, age-restricted or region-locked videos show YouTube's refusal as a clear message in the room, and the person stays in the room. Nothing bypasses this, no DRM content, no downloads. Live streams have not been tried.

**Consent (DSGVO, TDDDG):** before the visitor clicks "YouTube laden", the browser makes no request to Google (no thumbnail either). The consent can be remembered (`kino:youtube` in local storage) and withdrawn with "YouTube ausschalten". Without YouTube one stays in the room, sees the title and chats. The player comes from `youtube-nocookie.com`, without YouTube's controls (`controls=0`, `disablekb=1`); a transparent layer over it keeps clicks off the video, because a click would only pause one player.

## Sync model

The room has **one authoritative playback state** on the server (`kino.Room`): video, `playing`, `position` at the moment `updated` (server ms), and a `version` that grows with every change. Positions in between are computed: `position + (now − updated)` while it plays, capped at the video's length. So the state only changes when the host does something, and joining, reloading or reconnecting just means: receive the state, compute where the video is now.

- **Clock**: every browser estimates the offset of its clock to the server's with round trips (`{type:"time"}`, five right after connecting, then every 30 s); the sample with the shortest round trip wins (`sync.ts` `Clock`).
- **Following**: each player compares its own position with the computed one once a second. Playing, it is moved when more than **1 s** off, paused when more than **0.3 s** off; never while it buffers and not within **3 s** after the last move, so a slow connection isn't thrown back over and over. No playback-rate tricks: YouTube only allows a few fixed rates.
- **Everyone follows, also the host.** The host's player obeys the room state like the others; the host's buttons send commands, the room's answer moves every player.
- **No loops**: players never send commands from their own events (pause, seek, buffering). Commands come only from the host's buttons; the one exception is the end of the video, where the host's player pauses the room at the video's length (once per version).
- **Double clicks and conflicts**: every command (`play`, `pause`, `seek`) names the `version` it was made on; an outdated one is refused (`409`, "Der Stand hat sich gerade geändert") and the sender gets the current state.
- **Autoplay**: browsers may refuse to start a video with sound without a click. The player then starts muted and offers "Ton einschalten"; if even that is refused, a "Mitschauen" button starts it by hand. Clicking "YouTube laden" usually counts as that click.
- **Reports**: each player tells the room its state (loading, playing, paused, buffering, muted, error with YouTube's code, consent missing) and drift; the list shows "synchron", "lädt", "stumm", "+1.4 s", "Fehler", "YouTube aus", "getrennt".

## Rooms and host

- States: `waiting` (open, video may be chosen, nothing started) → `active` (after the first play) → `closed`.
- **Host gone**: a reload changes nothing (the video keeps running for everyone). After **30 s** without the host the role moves to whoever is connected and in the room longest (`kino.HOST_GRACE_MS`); playback is not paused. The old host comes back as a guest. The host can hand the role over or remove people at any time; when the host leaves the room, the next person becomes host (nobody left: the room closes).
- Disconnected seats stay 10 minutes (a reload or a train tunnel), then they are freed. A room with nobody connected for 10 minutes closes, every room after 24 hours. One room per account; a new one replaces the old.
- Seats: a seat token from create/join (local storage `kino:seats`, only its HMAC is kept on the server) or, for accounts, the session. The same seat in a second window: the newest wins.

## Chat

In the same WebSocket, separate from playback: up to 300 characters per message, control and bidi characters removed, 5 messages per 10 s per person, the last 50 kept in memory for people who join later; joins, leaves and host changes appear as notices. Nothing is stored.

## Protocol

`POST /api/kino/rooms` `{ name?, url? }` (account) → `{ id, token }` · `GET /api/kino/rooms/<id>` → `{ id, name, host, count, max, status }` (what an invitation shows: no video, chat or other names) · `POST /api/kino/rooms/<id>/join` `{ name? }` → `{ token }` · WebSocket `/api/kino/ws/<id>`, first message `{ token }` (accounts may send `{}`).

| Browser → server | |
|---|---|
| `time {t}` | clock sync; answered with `time {t, server}` |
| `control {action: play\|pause\|seek, v, position?}` | host; `v` = the playback version seen |
| `video {url}` | host; the new video starts paused (or at `?t=`) |
| `describe {video, title, duration}` | host's player: title and length of the current video |
| `player {state, error?, drift?}` | the own player's state for the list |
| `chat {text}` | everyone |
| `host {to}`, `kick {who}`, `close` | host |
| `leave` | leave for good |

Server → browser: `state` (on connecting: you, host, room, playback, people, chat), `playback {video, playing, position, updated, version, server}`, `people {host, people, status}`, `chat {message}`, `notice {text, at}`, `error`, `closed {reason, seat?}`, `kicked`.

## Files

| File | Content |
|---|---|
| `app/api/kino.py` | links, room, playback state and versions, host rules, chat, time (no I/O) |
| `app/api/kinoroutes.py` | HTTP, WebSocket, ticker (host hand-over, cleanup) |
| `app/api/test_kino.py` | links, versions, rights, hand-over, chat, reconnects, cleanup, WebSocket flows |
| `src/lib/games/kino/sync.ts` (+ `sync.test.ts`) | clock, expected position, when to seek, labels |
| `src/lib/games/kino/youtube.ts` | loading the IFrame API after consent, the player, error texts |
| `src/lib/games/kino/connection.svelte.ts` | the room's WebSocket (on `GameSocket`), commands, clock sync |
| `src/lib/games/kino/Player.svelte` | consent, player, following the room, autoplay fallback, reports |
| `src/lib/games/kino/Controls.svelte`, `People.svelte`, `Chat.svelte` | time and host controls, the list, the chat |
| `src/routes/pixel-kino/`, `room/?r=…` | the section page (open or join a room); the room (invitation for people without a seat), on `GameShell` without the games row (`nav={false}`) |

## Limits

- One provider (YouTube); no playlists or queue, no playback speed other than 1×.
- Sync is "within a second" for most connections, not frame-exact; a player that keeps buffering falls behind and is pulled forward every few seconds. The room doesn't wait for slow players.
- Rooms live in memory: a restart of the api closes them.
- In headless tests the two players stayed within 0.1 s of the room; real phones on mobile networks and Safari's autoplay rules have not been tried yet.
