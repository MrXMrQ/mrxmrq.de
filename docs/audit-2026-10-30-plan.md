# Audit-Fixes: Tracker

Stand der Umsetzung des [Audits vom 2026-10-30](audit-2026-10-30.md). Dies ist die einzige Liste mit Status. Beschreibung und Nachweis jedes Befunds stehen im Audit.

**Fortschritt: 16 von 39 erledigt** · 1 bewusst offen · Branch `site-audit`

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
| Fertige Branch testen und freigeben | Paket 8 | offen |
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
| BUG-03 | Keine eigene Fehlerseite | Mittel | offen | |
| BUG-04 | Ships und Pasch: untätiger Spieler blockiert das Spiel | Mittel | offen | |
| BUG-05 | Tagesrätsel: Uhr läuft beim Öffnen | Mittel | offen | |
| BUG-06 | Konto gelöscht in Lobby: Start scheitert | Mittel | offen | |
| BUG-08 | Schachbrett schrumpft nicht mit dem Fenster | Niedrig | offen | |
| BUG-09 | Ships: Fähigkeits-Karte läuft über | Niedrig | offen | |
| BUG-10 | Fehlerhafte WebSocket-Nachrichten beenden die Verbindung | Niedrig | offen | |
| BUG-11 | Kniffel-Weiterleitung, „1 Minuten“, Titel | Niedrig | offen | |

## Paket 6: Polish

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| PERF-02 | Monocraft als WOFF2 | Niedrig | offen | |
| SEO-01 | Link-Vorschau und Sitemap | Niedrig | offen | |
| A11Y-01 | Barrierefreiheit: vier axe-Befunde | Niedrig | offen | |
| A11Y-02 | Kontrast: Grenzfälle und Schachkoordinaten | Niedrig | offen | |
| DES-02 | Handy: Tabs im Streifen versteckt | Niedrig | offen | |
| DES-03 | Spielseiten: Inhalt fluchtet nicht mit dem Titel | Niedrig | offen | |
| DES-04 | Wolken liegen hinter Text | Niedrig | offen | |
| DES-05 | Switch-Zeilen quetschen ihren Text | Niedrig | offen | |
| KLEIN | Kleinigkeiten aus dem Audit | Niedrig | offen | |

## Paket 7: Große Punkte

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| DES-06 | Pixel-Link auf dem Handy: sechs Buttons pro Link | Niedrig | offen | |
| DES-07 | Ships auf dem Handy: eigenes Meer weit weg | Niedrig | offen | |
| DES-01 | Startseite als Schaufenster | Mittel | offen | |

## Paket 8: Abschluss und Deploy

| Schritt | Status |
|---|---|
| Kompletter Browser-Durchlauf | offen |
| Test und Freigabe durch dich | offen |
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

| ID | Abweichung |
|---|---|
| BUG-06 | Prüfung beim Spielstart statt Hook bei der Löschung, weil `admin.py` ein eigener Prozess ist und den Speicher der API nicht erreicht |
