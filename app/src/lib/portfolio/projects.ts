import { tr } from '$lib/i18n';
import galaxyBoss from '$lib/assets/portfolio/galaxy-wars-boss.webp';
import galaxyPlay from '$lib/assets/portfolio/galaxy-wars-gameplay.webp';
import multiThird from '$lib/assets/portfolio/multiplayer-third.webp';
import multiFirst from '$lib/assets/portfolio/multiplayer-first.webp';
import quizBoard from '$lib/assets/portfolio/quiz-board.webp';
import quizQuestion from '$lib/assets/portfolio/quiz-question.webp';
import pwDashboard from '$lib/assets/portfolio/password-dashboard.webp';
import pwGenerator from '$lib/assets/portfolio/password-generator.webp';

/**
 * The portfolio's projects, oldest first: the flagship repositories on github.com/MrXMrQ (the
 * six pinned ones and Remote-Control). Texts follow the README of each repository. Texts in two
 * languages are getters, so they follow the language switch; never copy an entry with a spread.
 */
export interface Shot {
	src: string;
	alt: string;
	/** width / height of the picture */
	ratio: number;
}

export interface ProjectLink {
	href: string;
	label: string;
	/** leaves the site */
	external?: boolean;
}

export interface Project {
	id: string;
	name: string;
	/** colour of the station: its blocks, its node on the path and the backdrop while it is in view */
	tone: string;
	year: number;
	/** month and year, or "seit …" */
	when: string;
	/** kind of project, one or two words */
	kind: string;
	lead: string;
	body: string;
	highlights: string[];
	tech: string[];
	/** state as on GitHub: done, stopped (playable, not continued), live, in progress */
	state: 'done' | 'stopped' | 'live' | 'wip';
	status: string;
	repo: string;
	links?: ProjectLink[];
	/** the picture of the station: screenshots, or a drawn scene for projects without them */
	visual: 'shots' | 'leds' | 'site' | 'remote';
	/** file name in the title bar of the window around the picture */
	file: string;
	main?: Shot;
	detail?: Shot;
}

const GITHUB = 'https://github.com/MrXMrQ/';

export const PROJECTS: Project[] = [
	{
		id: 'galaxy-wars',
		name: 'Galaxy Wars',
		tone: 'amethyst',
		year: 2024,
		get when() {
			return tr('Juli 2024', 'July 2024');
		},
		get kind() {
			return tr('Spiel · Unity', 'Game · Unity');
		},
		get lead() {
			return tr(
				'Mein erstes Spiel, ein Jahr später neu gebaut: diesmal mit einer echten Engine.',
				'My first game, rebuilt a year later: this time with a real engine.'
			);
		},
		get body() {
			return tr(
				'Galaxy Wars war mein erstes Spiel, geschrieben in Java Swing. In Unity habe ich es neu aufgebaut, um zu sehen, wie weit dieselbe Idee mit einer richtigen Engine kommt: durch Asteroidenfelder fliegen, Münzen und Items sammeln, das Schiff aufrüsten und Bosse besiegen.',
				'Galaxy Wars was my first game, written in Java Swing. I rebuilt it in Unity to see how far the same idea could go with a real engine: fly through asteroid fields, collect coins and items, upgrade your ship and beat the bosses.'
			);
		},
		get highlights() {
			return [
				tr('Bosskämpfe mit eigenen Movesets: Dash, Schnellfeuer, Dreifachschuss', 'Boss fights with their own move sets: dash, rapid fire, triple shot'),
				tr('Shop mit Karten für Upgrades, Waffen und Fähigkeiten', 'A card based shop for upgrades, weapons and abilities'),
				tr('Fähigkeiten Dash, Klon und Geschütz, vier Arten von Geschossen', 'Dash, clone and turret abilities, four kinds of projectiles'),
				tr('Items mit Power-ups, Schilde und ein Speichersystem', 'Items with power ups, shields and a save system')
			];
		},
		tech: ['C#', 'Unity 2022.3', 'LeanTween', 'TextMesh Pro'],
		state: 'stopped',
		get status() {
			return tr('Spielbar, nicht fertig gebaut', 'Playable, never finished');
		},
		repo: GITHUB + 'Galaxy-Wars-Remake',
		visual: 'shots',
		file: 'galaxy-wars.exe',
		get main() {
			return { src: galaxyBoss, ratio: 16 / 9, alt: tr('Bosskampf gegen den Outlaw Sheriff in Galaxy Wars', 'Boss fight against the Outlaw Sheriff in Galaxy Wars') };
		},
		get detail() {
			return { src: galaxyPlay, ratio: 16 / 9, alt: tr('Das Schiff mit Dreifachschuss zwischen Asteroiden', 'The ship with triple shot between asteroids') };
		}
	},
	{
		id: 'led-controller',
		name: 'LED Controller',
		tone: 'pink',
		year: 2025,
		get when() {
			return tr('März 2025', 'March 2025');
		},
		get kind() {
			return tr('Hardware · ESP8266', 'Hardware · ESP8266');
		},
		get lead() {
			return tr(
				'Hardware und Software in einem Projekt: LED-Streifen per WLAN steuern.',
				'Hardware and software in one project: LED strips controlled over WiFi.'
			);
		},
		get body() {
			return tr(
				'Ein ESP8266 betreibt einen kleinen Webserver, der einen adressierbaren LED-Streifen ansteuert. Eine Desktop-App findet den Controller im Netzwerk und setzt Farben, einzelne LEDs und Animationen. Die Firmware ist in C++ geschrieben, die Oberfläche in Python.',
				'An ESP8266 runs a small web server that drives an addressable LED strip. A desktop app finds the controller in the network and sets colours, single LEDs and animations. The firmware is written in C++, the interface in Python.'
			);
		},
		get highlights() {
			return [
				tr('Findet Controller im Netzwerk von selbst', 'Finds controllers in the network on its own'),
				tr('Jede LED einzeln steuerbar, Farben per RGB oder Hex', 'Every LED on its own, colours as RGB or hex'),
				tr('Sechs Animationen, von Regenbogen bis Kaminfeuer', 'Six animations, from rainbow to fireplace'),
				tr('Merkt sich den letzten Zustand über Stromausfälle hinweg', 'Keeps its last state through a power cut')
			];
		},
		tech: ['C++', 'PlatformIO', 'NeoPixel', 'ArduinoJson', 'Python', 'CustomTkinter'],
		state: 'done',
		get status() {
			return tr('Fertig, läuft auf einem NodeMCU v2', 'Finished, runs on a NodeMCU v2');
		},
		repo: GITHUB + 'LED-Controller-Arduino-ESP8266',
		visual: 'leds',
		file: 'led-controller'
	},
	{
		id: 'multiplayer',
		name: 'Unity Multiplayer',
		tone: 'redstone',
		year: 2026,
		get when() {
			return tr('April 2026', 'April 2026');
		},
		get kind() {
			return tr('Spiel · Netzwerk', 'Game · Networking');
		},
		get lead() {
			return tr(
				'Ein kleiner Online-Shooter, um Multiplayer von Grund auf zu verstehen.',
				'A small online shooter to understand multiplayer from the ground up.'
			);
		},
		get body() {
			return tr(
				'Mich hat interessiert, wie Netzwerkcode, Echtzeit-Synchronisation und Server-Autorität zusammenspielen. Der Server läuft headless unter Linux in Docker auf meinem selbst gebauten Homeserver, gespielt wird mit einem Windows-Client.',
				'I wanted to understand how networking, real time synchronisation and server authority fit together. The server runs headless on Linux in Docker on my self-built home server, players join with a Windows client.'
			);
		},
		get highlights() {
			return [
				tr('Dedizierter Server, Treffer entscheidet der Server', 'Dedicated server, the server decides every hit'),
				tr('Modulares Waffensystem aus ScriptableObjects', 'Modular weapon system built on ScriptableObjects'),
				tr('First- und Third-Person-Kamera', 'First and third person camera'),
				tr('Leben, Schadenszonen, Respawns und ein kleiner Shop', 'Health, damage zones, respawns and a small shop')
			];
		},
		tech: ['C#', 'Unity 6', 'Netcode for GameObjects', 'URP', 'Docker'],
		state: 'stopped',
		get status() {
			return tr('Proof of Concept, bleibt so', 'Proof of concept, stays as it is');
		},
		repo: GITHUB + 'Unity-Multiplayer-Game',
		visual: 'shots',
		file: 'multiplayer.exe',
		get main() {
			return { src: multiThird, ratio: 16 / 9, alt: tr('Third-Person-Ansicht zwischen gebauten Wänden', 'Third person view between built walls') };
		},
		get detail() {
			return { src: multiFirst, ratio: 16 / 9, alt: tr('First-Person-Ansicht mit einem anderen Spieler', 'First person view with another player') };
		}
	},
	{
		id: 'quizduell',
		name: 'Jeopardy X Quizduell',
		tone: 'lava',
		year: 2026,
		get when() {
			return tr('April 2026', 'April 2026');
		},
		get kind() {
			return tr('Web · Echtzeit', 'Web · Real time');
		},
		get lead() {
			return tr(
				'Eine Quizshow für Spieleabende, mit Buzzer und Webcam auf jedem Gerät.',
				'A quiz show for game nights, with a buzzer and a webcam on every device.'
			);
		},
		get body() {
			return tr(
				'Ein Moderator öffnet die Fragen vom Board, die Spieler buzzern von ihren eigenen Geräten und sehen sich dabei über ihre Webcams. Gebaut habe ich es, um Echtzeit-Kommunikation mit Socket.IO und Video von Gerät zu Gerät mit WebRTC zu lernen.',
				'A moderator opens the questions from the board, the players buzz in from their own devices and see each other through their webcams. I built it to learn real time communication with Socket.IO and device to device video with WebRTC.'
			);
		},
		get highlights() {
			return [
				tr('Board aus einer JSON-Datei, mit Text-, Bild- und Mischfragen', 'Board from a JSON file, with text, image and mixed questions'),
				tr('Buzzer für alle, freigegeben vom Moderator', 'A buzzer for everyone, released by the moderator'),
				tr('Live-Webcams zwischen allen Spielern, Peer-to-Peer', 'Live webcams between all players, peer to peer'),
				tr('Finalrunde mit doppelten Punkten und Siegerbildschirm', 'Final round with double points and a winner screen')
			];
		},
		tech: ['TypeScript', 'React 19', 'Vite', 'Python', 'Socket.IO', 'WebRTC', 'Docker'],
		state: 'done',
		get status() {
			return tr('Fertig, für Spieleabende im Heimnetz', 'Finished, for game nights at home');
		},
		repo: GITHUB + 'Jeopardy-X-Quizduell',
		get links() {
			return [{ href: '/games/pixel-quiz/', label: tr('Die Idee lebt im Pixel-Quiz weiter →', 'The idea lives on in the Pixel-Quiz →') }];
		},
		visual: 'shots',
		file: 'quizduell',
		get main() {
			return { src: quizBoard, ratio: 1280 / 730, alt: tr('Das Fragen-Board mit drei Spielern auf Webcam', 'The question board with three players on webcam') };
		},
		get detail() {
			return { src: quizQuestion, ratio: 720 / 411, alt: tr('Eine offene Frage mit dem roten Buzzer', 'An open question with the red buzzer') };
		}
	},
	{
		id: 'password-manager',
		name: 'Password Manager',
		tone: 'diamond',
		year: 2026,
		get when() {
			return tr('Juni 2026', 'June 2026');
		},
		get kind() {
			return tr('Web · Full Stack', 'Web · Full stack');
		},
		get lead() {
			return tr(
				'Ein Passwortmanager, dessen Daten auf meiner eigenen Hardware bleiben.',
				'A password manager whose data stays on my own hardware.'
			);
		},
		get body() {
			return tr(
				'Meine erste Full-Stack-App mit Anmeldung, verschlüsselter Speicherung und Docker-Deployment. Dabei habe ich gelernt, wie JWT-Sessions, Passwort-Hashing und symmetrische Verschlüsselung zusammenpassen.',
				'My first full stack app with sign-in, encrypted storage and a Docker deployment. Along the way I learned how JWT sessions, password hashing and symmetric encryption fit together.'
			);
		},
		get highlights() {
			return [
				tr('Gespeicherte Passwörter mit Fernet (AES) verschlüsselt', 'Stored passwords encrypted with Fernet (AES)'),
				tr('Login-Passwörter gehasht, E-Mail-Adressen nur als HMAC', 'Login passwords hashed, e-mail addresses only as HMAC'),
				tr('CSV-Import und eingebauter Passwort-Generator', 'CSV import and a built-in password generator'),
				tr('Helles und dunkles Design, Session-Timer', 'Light and dark theme, session timer')
			];
		},
		tech: ['Python', 'Flask', 'SQLAlchemy', 'SQLite', 'SvelteKit', 'Docker'],
		state: 'done',
		get status() {
			return tr('Fertig, zum Lernen gebaut, ohne Audit', 'Finished, built to learn, not audited');
		},
		repo: GITHUB + 'Password-Manager',
		visual: 'shots',
		file: 'passvault',
		get main() {
			return { src: pwDashboard, ratio: 16 / 10, alt: tr('Die Passwortliste im dunklen Design, mit Demodaten', 'The password list in the dark theme, with demo data') };
		},
		get detail() {
			return { src: pwGenerator, ratio: 16 / 10, alt: tr('Der Passwort-Generator', 'The password generator') };
		}
	},
	{
		id: 'mrxmrq',
		name: 'mrxmrq.de',
		tone: 'grass',
		year: 2026,
		get when() {
			return tr('seit September 2026', 'since September 2026');
		},
		get kind() {
			return tr('Web · diese Seite', 'Web · this site');
		},
		get lead() {
			return tr(
				'Die Seite, auf der du gerade bist: Browser-Games, Minecraft-Statistiken und kleine Werkzeuge.',
				'The site you are on right now: browser games, Minecraft stats and small tools.'
			);
		},
		get body() {
			return tr(
				'Angefangen hat sie als Statistik-Seite für unsere Minecraft-Server. Inzwischen gibt es hier tägliche Rätsel mit Bestenlisten, Multiplayer-Spiele mit Lobbys und Turnieren, ein Gamecenter mit Coins und Werkzeuge wie Pixel-Link und Pixel-Kino. Alles läuft selbst gehostet auf meinem Homeserver.',
				'It started as a stats page for our Minecraft servers. By now there are daily puzzles with leaderboards, multiplayer games with lobbies and tournaments, a game centre with coins and tools like Pixel-Link and Pixel-Kino. All of it is self-hosted on my home server.'
			);
		},
		get highlights() {
			return [
				tr('Jeden Tag neue Rätsel: Wordle, Sudoku, Zip und Pixelsweeper', 'New puzzles every day: Wordle, Sudoku, Zip and Pixelsweeper'),
				tr('Schach, Pixel-Pasch, Pixel-Ships, Stadt Land Fluss und ein Quiz', 'Chess, Pixel-Pasch, Pixel-Ships, Stadt Land Fluss and a quiz'),
				tr('Minecraft-Server mit Live-Statistiken für jeden Spieler', 'Minecraft servers with live stats for every player'),
				tr('Konten, Coins, Quests und Abzeichen, Deutsch und Englisch', 'Accounts, coins, quests and badges, in German and English')
			];
		},
		tech: ['SvelteKit', 'TypeScript', 'Python', 'FastAPI', 'SQLite', 'nginx', 'Docker'],
		state: 'live',
		get status() {
			return tr('Live, wächst mit jedem Update', 'Live, grows with every update');
		},
		repo: GITHUB + 'mrxmrq.de',
		get links() {
			return [
				{ href: '/games/', label: tr('Zu den Daily Games →', 'To the daily games →') },
				{ href: '/bestenliste/', label: tr('Bestenliste →', 'Leaderboard →') },
				{ href: '/minecraft/', label: 'Minecraft →' }
			];
		},
		visual: 'site',
		file: 'mrxmrq.de'
	},
	{
		id: 'remote-control',
		name: 'Remote Control',
		tone: 'sky',
		year: 2026,
		get when() {
			return tr('Dezember 2026', 'December 2026');
		},
		get kind() {
			return tr('Windows & Android', 'Windows & Android');
		},
		get lead() {
			return tr(
				'Das Handy als Touchpad für den PC, so flüssig wie ein echtes.',
				'The phone as a touchpad for the PC, as smooth as a real one.'
			);
		},
		get body() {
			return tr(
				'Remote Control soll KDE Connect auf Windows ersetzen. Zuerst geht es um das Steuern vom Sofa: die Maus mit der Abtastrate des Handys statt gefühlt 20 Updates pro Sekunde, eigene Befehle direkt in der App und alle Monitore mit Live-Vorschau. Danach kommen Benachrichtigungen, Zwischenablage, Dateien und Mediensteuerung.',
				'Remote Control is meant to replace KDE Connect on Windows. First comes control from the couch: the mouse at the phone’s touch sample rate instead of what feels like 20 updates a second, custom commands right in the app and every monitor with a live preview. Then notifications, clipboard, files and media control.'
			);
		},
		get highlights() {
			return [
				tr('Maus über verschlüsseltes UDP, alles andere über TLS 1.3', 'Mouse over encrypted UDP, everything else over TLS 1.3'),
				tr('Eingabepfad in Rust, unabhängig von Python und allen Features', 'Input path in Rust, independent of Python and every feature'),
				tr('Ziel: unter 1 ms vom Paket bis zur Mausbewegung', 'Goal: under 1 ms from packet to mouse movement'),
				tr('Android-App in Kotlin mit Jetpack Compose', 'Android app in Kotlin with Jetpack Compose')
			];
		},
		tech: ['Rust', 'Python', 'PyO3', 'Kotlin', 'Jetpack Compose', 'GitHub Actions'],
		state: 'wip',
		get status() {
			return tr('In Arbeit, als Nächstes v0.1.0: Maus, Tastatur, Pairing', 'In progress, next v0.1.0: mouse, keyboard, pairing');
		},
		repo: GITHUB + 'Remote-Control',
		visual: 'remote',
		file: 'remote-control'
	}
];
