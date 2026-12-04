# Patchnotes

`/patchnotes/` lists every update of the site: the newest one big on top, every update before it as a timeline below, filterable by area. The portfolio links the newest one in the mrxmrq.de station ("Neu: …"), the footer has "Patchnotes" under "Mehr".

## Adding an update

Everything is in `app/src/lib/patchnotes.ts`; the page and the portfolio read it, nothing else changes.

1. Add an entry **at the top** of `UPDATES` (the list is newest first; `LATEST` is the first one, and "Update N" is counted from the bottom):
   - `date`: the day it went live (`YYYY-MM-DD`), also the anchor `#update-<date>`. One update per deploy day; small fixes of the same day join it.
   - `title`, `summary`: `[German, English]`, written for visitors, not developers.
   - `tone`, `icon`: a tone (`data-tone`) and a `PixelIcon` name for its badge and timeline dot.
   - `changes`: one line each, `{ area, kind, text }`. Areas: `games`, `gamecenter`, `minecraft`, `tools`, `site`. Kinds: `new` (Neu), `better` (Besser), `fix` (Fix).
2. Leave out what visitors never see (backups, Docker, refactoring) and the secret pages (`/aio1`–`/aio3`).

## The history

The updates up to 13 Nov 2026 were written afterwards from the git log, one per day with commits (23 Sep, 11 Oct, 24–26 Oct, 28–30 Oct, 4 Nov, 11–13 Nov 2026), in the words of a visitor.
