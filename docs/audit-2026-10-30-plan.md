# Audit-Fixes: Tracker

Stand der Umsetzung des [Audits vom 2026-10-30](audit-2026-10-30.md). Dies ist die einzige Liste mit Status. Beschreibung und Nachweis jedes Befunds stehen im Audit.

**Fortschritt: 35 von 39 erledigt** · 2 warten auf den Deploy (SEC-03, PRIV-04) · 1 liegt bei dir (OPS-02) · 1 bewusst offen (FAIR-01) · Branch `site-audit`

**Status:** `offen`, `in Arbeit`, `erledigt`, `wartet auf dich`, `bewusst offen`. Die Spalte *Commit* füllt sich am Ende jedes Pakets.

## Entscheidungen

| Befund | Entscheidung |
|---|---|
| PRIV-01 | Opt-in-Button „Kameras der anderen anzeigen“, kein TURN-Server |
| BUG-04 | Zuglimit 5 Minuten (Pixel-Ships und private Pasch-Spiele) |
| BUG-05 | Einfacher Start-Button für alle drei Tagesrätsel, die Sudoku-Auswahlseite bleibt eigenes Feature |
| SEC-03 | `LINKS_CREATORS`: Catstone, DunkleMelone, MrXMrQ, Paro, Yannick |
| OPS-01 | Nächtlich nach `/home/server/backups/mrxmrq` auf `sda`, 30 Tage, Cron des Nutzers `server` |
| FAIR-01 | So lassen, bleibt dokumentierte Grenze |
| Deploy | Alles auf `site-audit`, am Ende Test und Freigabe durch dich, dann Merge und Deploy |

## Wartet auf dich

| Aufgabe | Zu Befund | Status |
|---|---|---|
| Fertige Branch testen und freigeben | Paket 8 | wartet auf dich |
| `git push` von `site-audit` und `main` | – | offen |
| `www`-CNAME und Redirect-Regel in Cloudflare | OPS-02 | offen |
| `ACCOUNTS_PEPPER` in den Passwort-Manager (ohne ihn ist das Backup wertlos) | OPS-01 | offen |
| Prüfen, ob große Downloads zu den Cloudflare-Bedingungen passen | SEC-08 | offen |

## Paket 1: Schnelle Fixes

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| PRIV-02 | IP-Adressen bleiben länger im Speicher als zugesagt | Hoch | erledigt | `0d83546` |
| BUG-01 | Quiz: Kamera blockiert nach Klick auf der Website | Hoch | erledigt | `835b4b6` |
| BUG-02 | Ships: Energie-Kasten bricht jedes Wort um | Mittel | erledigt | `0a8c857` |
| PRIV-03 | Kino: „Auf diesem Gerät merken“ vorangekreuzt | Mittel | erledigt | `327c0b8` |
| BUG-07 | Quiz auf dem Handy: Kategorien brechen mitten im Wort | Mittel | erledigt | `8a96e52` |
| PERF-01 | Gehashte Dateien nur 4 Stunden gecacht | Niedrig | erledigt | `835b4b6` |
| SEC-04 | WebSocket-Nachrichten bis 16 MiB | Niedrig | erledigt | `a2a18cb` |

## Paket 2: Daten absichern

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| OPS-01 | Kein Backup der Kontodatenbank | Hoch | erledigt | `49db27c` |
| PRIV-04 | Alte DB-Kopien im Volume | Mittel | wartet auf Paket 8 | |

## Paket 3: Datenschutz

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| PRIV-01 | Quiz: Gäste ohne Kamera geben ihre IP weiter | Hoch | erledigt | `3c67bc5` |
| PRIV-05 | Datenschutz-Details: Export, Sitzungen | Niedrig | erledigt | `82f00a0` |

## Paket 4: Härtung

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| SEC-02 | Fremde können Konten vom Login aussperren | Mittel | erledigt | `fb5e2a4` |
| SEC-03 | Pixel-Link für jedes neue Konto offen | Mittel | wartet auf Paket 8 | `ebe189a` |
| SEC-05 | Passwort-Endpunkte ohne Limit | Niedrig | erledigt | `fb5e2a4` |
| SEC-06 | Pixel-Link: Kettenschutz und Tageslimit umgehbar | Niedrig | erledigt | `ebe189a` |
| SEC-07 | Abhängigkeiten aktualisieren | Niedrig | erledigt | `4068823` |
| SEC-08 | Welt-ZIPs ohne Bandbreitenlimit | Niedrig | erledigt | `951e2f4` |
| SEC-01 | Keine CSP und kein HSTS | Mittel | erledigt | `acd3ca2` |

## Paket 5: Bugs

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| BUG-03 | Keine eigene Fehlerseite | Mittel | erledigt | `4e400da` |
| BUG-04 | Ships und Pasch: untätiger Spieler blockiert das Spiel | Mittel | erledigt | `8a65699` |
| BUG-05 | Tagesrätsel: Uhr läuft beim Öffnen | Mittel | erledigt | `48fff34` |
| BUG-06 | Konto gelöscht in Lobby: Start scheitert | Mittel | erledigt | `2939fba` |
| BUG-08 | Schachbrett schrumpft nicht mit dem Fenster | Niedrig | erledigt | `8b12a4f` |
| BUG-09 | Ships: Fähigkeits-Karte läuft über | Niedrig | erledigt | `0c410b6` |
| BUG-10 | Fehlerhafte WebSocket-Nachrichten beenden die Verbindung | Niedrig | erledigt | `2939fba` |
| BUG-11 | Kniffel-Weiterleitung, „1 Minuten“, Titel | Niedrig | erledigt | `2a8bd7c` |

## Paket 6: Polish

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| PERF-02 | Monocraft als WOFF2 | Niedrig | erledigt | `decb490` |
| SEO-01 | Link-Vorschau und Sitemap | Niedrig | erledigt | `decb490` |
| A11Y-01 | Barrierefreiheit: vier axe-Befunde | Niedrig | erledigt | `da59588` |
| A11Y-02 | Kontrast: Grenzfälle und Schachkoordinaten | Niedrig | erledigt | `da59588` |
| DES-02 | Handy: Tabs im Streifen versteckt | Niedrig | erledigt | `996a574` |
| DES-03 | Spielseiten: Inhalt fluchtet nicht mit dem Titel | Niedrig | erledigt | `996a574` |
| DES-04 | Wolken liegen hinter Text | Niedrig | erledigt | `996a574` |
| DES-05 | Switch-Zeilen quetschen ihren Text | Niedrig | erledigt | `996a574` |
| KLEIN | Kleinigkeiten aus dem Audit | Niedrig | erledigt | `996a574` |

## Paket 7: Große Punkte

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| DES-06 | Pixel-Link auf dem Handy: sechs Buttons pro Link | Niedrig | erledigt | `37f11f0` |
| DES-07 | Ships auf dem Handy: eigenes Meer weit weg | Niedrig | erledigt | `9bd6bff` |
| DES-01 | Startseite als Schaufenster | Mittel | erledigt | `5d985b9` |

## Paket 8: Abschluss und Deploy

| Schritt | Status |
|---|---|
| Kompletter Browser-Durchlauf (132 Seitenaufrufe, axe, echtes nginx, Backup und Restore in Testumgebung, Kamera-Ablauf) | erledigt |
| Test und Freigabe durch dich | wartet auf dich |
| Merge nach `main` und Deploy | offen |
| `LINKS_CREATORS` in `app/.env` | offen |
| Erstes Backup, Restore-Test im Temp-Verzeichnis | offen |
| Cron-Eintrag 03:30 | offen |
| `.bak`-Dateien löschen (PRIV-04) | offen |
| Live-Prüfung | offen |

## Bewusst offen

| ID | Befund | Grund |
|---|---|---|
| FAIR-01 | Als Gast aufgeben, mit Konto sofort lösen | Bei einer Runde, die sich kennt, lohnt der Aufwand nicht |
| OPS-02 | `www.mrxmrq.de` existiert nicht | Liegt in Cloudflare, siehe „Wartet auf dich“ |

## Abweichungen vom Audit

Diese Punkte sind erledigt, nur anders gelöst als im Audit vorgeschlagen.

| ID | Abweichung | Status | Commit |
|---|---|---|---|
| BUG-06 | Prüfung beim Spielstart statt Hook bei der Löschung, weil `admin.py` ein eigener Prozess ist und den Speicher der API nicht erreicht | erledigt | `2939fba` |
| BUG-07 | Statt kleinerer Schrift eine Zeile pro Kategorie auf dem Handy: Kein Name wird mehr geteilt, die Felder sind leichter zu treffen | erledigt | `8a96e52` |
| BUG-08 | Die Ursache lag in drei Ebenen (`.arena`, `.board-col`, `min-width`), und 320 px hat sich dabei mit erledigt | erledigt | `8b12a4f` |
| BUG-11 | Die zwei „deutschen“ Titel waren ein Artefakt des Audit-Browsers, dort gab es nichts zu ändern | erledigt | `2a8bd7c` |
| PERF-02 | WOFF2 spart 85 % (210 auf 32 KB), nicht nur die im Audit geschätzte Hälfte | erledigt | `decb490` |
| DES-02 | Rand-Ausblendung und nicht-sticky Header wie geplant; das Einklappen beim Scrollen entfällt dadurch | erledigt | `996a574` |

## Während der Umsetzung gefunden

| Thema | Lösung | Status | Commit |
|---|---|---|---|
| Kamera nach Reconnect | Der Server vergaß den Kamera-Status, der Browser nicht: Die anderen sahen nur noch Initialen. Zusammen mit PRIV-01 behoben, Kamera und Zustimmung werden nach dem Reconnect neu gemeldet | erledigt | `3c67bc5` |
