# Audit-Fixes: Tracker

Stand der Umsetzung des [Audits vom 2026-10-30](audit-2026-10-30.md). Dies ist die einzige Liste mit Status. Beschreibung und Nachweis jedes Befunds stehen im Audit.

**Fortschritt: 36 von 39 erledigt** · alles Offene steht gesammelt [ganz unten](#noch-offen) · Branch `site-audit`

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

## Paket 3: Datenschutz

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| PRIV-01 | Quiz: Gäste ohne Kamera geben ihre IP weiter | Hoch | erledigt | `3c67bc5` |
| PRIV-05 | Datenschutz-Details: Export, Sitzungen | Niedrig | erledigt | `82f00a0` |

## Paket 4: Härtung

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| SEC-02 | Fremde können Konten vom Login aussperren | Mittel | erledigt | `fb5e2a4` |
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

## In Cloudflare

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| OPS-02 | `www.mrxmrq.de` existiert nicht: CNAME und Redirect-Regel eingerichtet, Pfad und Query bleiben erhalten, live geprüft | Niedrig | erledigt | – |

## Abschlussprüfung

| Schritt | Status |
|---|---|
| `ACCOUNTS_PEPPER` im Passwort-Manager gesichert (zu OPS-01) | erledigt |
| Kompletter Browser-Durchlauf (132 Seitenaufrufe, axe, echtes nginx, Backup und Restore in Testumgebung, Kamera-Ablauf) | erledigt |

## Stand mit `main`

| Thema | Status | Commit |
|---|---|---|
| `main` mit den aio-Szenen eingemergt. Deren nginx-Block bekommt HSTS, Link-Vorschau und Font-Preload bleiben von den geheimen Seiten fern, alle Tests und die Szenen unter der CSP geprüft | erledigt | `f499f10` |

## Neu auf dieser Branch

Kein Befund aus dem Audit, sondern dein Wunsch während des Tests.

| Thema | Umsetzung | Status | Commit |
|---|---|---|---|
| Sudoku-Auswahlseite und Start der Tagesrätsel | Sudoku beginnt mit der Wahl zwischen Tagesrätsel und freiem Spiel. Alle drei Tagesrätsel zeigen vor dem Start ein verpixeltes Abbild. Das echte Rätsel kommt weiter erst mit dem Start vom Server, sonst könnte man es vor dem Start der Uhr lösen | erledigt | `c9d97e3` |
| Laufendes Sudoku nicht erneut aufdecken | Wer mit laufendem Tagesrätsel zurückkommt, landet direkt auf dem Brett. „← Zur Auswahl“ führt weiter zur Auswahl, damit freie Spiele erreichbar bleiben. Logikrätsel und Wordle setzen schon direkt fort | erledigt | `42c6094` |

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
| Sonne und Mond laufen beim Theme-Wechsel über das Spiel | Das Spiel bekommt beim Wechsel eine eigene Ebene über dem Himmel. Das reichte nicht, weil die Sonne durch die halbtransparenten Felder schien: Auf Spielseiten bleiben Sonne und Mond jetzt im Kopfbereich und erreichen das Spiel nicht mehr (von dir beim Test gefunden) | erledigt | `f36459f`, `5a2d251` |
| Handy-Leisten zeigen nicht, dass sie seitlich scrollen | Tab-Streifen und Spielleiste bekommen Pfeile an den Enden, die auch mit der Maus funktionieren. Wischen geht weiter und reißt die Seite nicht mehr mit (von dir beim Test gefunden) | erledigt | `127106c` |
| Mond im Theme-Button sieht kaputt aus | Gefüllte Sichel statt dünnem Umriss mit Lücken (von dir beim Test gefunden) | erledigt | `127106c` |
| aio2: Sterne langsam und ruckelig | Sterne ziehen etwa 6- bis 20-mal so schnell in echten Pixeln bei voller Bildrate, geworfene Sterne fallen in 9 statt 16 Sekunden (von dir beim Test gewünscht) | erledigt | `e9669e0` |

---

## Noch offen

Alles, was noch nicht erledigt ist. Die Abschnitte stehen in der Reihenfolge, in der sie drankommen.

### 1. Wartet auf dich

| Aufgabe | Zu Befund | Status |
|---|---|---|
| Branch testen und freigeben: Danach beginnt der Deploy | Abschluss | wartet auf dich |
| `git push` von `main` nach dem Merge (`site-audit` ist gepusht) | – | wartet auf dich |

### 2. Deploy, nach deiner Freigabe

Diese Schritte erledige ich, in dieser Reihenfolge.

| Schritt | Zu Befund | Status |
|---|---|---|
| Merge nach `main`, Build, Deploy | – | offen |
| `LINKS_CREATORS` in `app/.env` setzen | SEC-03 | offen |
| Erstes Backup anlegen und prüfen, Restore-Test im Temp-Verzeichnis | OPS-01 | offen |
| Cron-Eintrag 03:30 anlegen | OPS-01 | offen |
| `.bak`-Dateien im Volume auflisten und löschen | PRIV-04 | offen |
| Live-Prüfung: Header, Kamera nach Klick, 404-Seite, CSP, Startseite | – | offen |

### 3. Offene Befunde

| ID | Befund | Schwere | Status | Commit |
|---|---|---|---|---|
| SEC-03 | Pixel-Link für jedes neue Konto offen | Mittel | Doku erledigt, `.env` beim Deploy | `ebe189a` |
| PRIV-04 | Alte DB-Kopien im Volume | Mittel | Löschung beim Deploy, nach geprüftem Backup | |
| FAIR-01 | Als Gast aufgeben, mit Konto sofort lösen | Niedrig | bewusst offen: Bei einer Runde, die sich kennt, lohnt der Aufwand nicht | |

### 4. Von dir entschieden: bleibt so

| Thema | Entscheidung |
|---|---|
| Große Downloads und Cloudflare-Bedingungen (SEC-08) | Kein Thema bei diesem Datenvolumen |
| Klartext-Zugangsdaten in den Server-Notizen | Bleibt wie es ist |
