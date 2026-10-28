/**
 * Browser games and puzzles. Every entry gets a link in the header menu, the footer and the
 * games page; `planned` ones are served as a "kommt bald" page by `routes/games/[game]`.
 * A finished game gets its own `routes/games/<id>/+page.svelte` and `planned: false`.
 */
export interface Game {
	/** route segment: /games/<id>/ */
	id: string;
	name: string;
	/** one line for menus and cards */
	tagline: string;
	description: string;
	/** what the first version is meant to have (shown on the placeholder page) */
	plans: string[];
	tone: string;
	/** PixelIcon name */
	icon: string;
	planned: boolean;
}

export const GAMES: Game[] = [
	{
		id: 'wordle',
		name: 'Wordle',
		tagline: 'Ein Wort am Tag',
		description: 'Errate das englische Wort mit fünf Buchstaben in sechs Versuchen.',
		plans: ['jeden Tag ein neues Wort', 'Bildschirmtastatur für Handys', 'Ergebnis ohne Spoiler teilen'],
		tone: 'gold',
		icon: 'tiles',
		planned: false
	},
	{
		id: 'sudoku',
		name: 'Sudoku',
		tagline: 'Neun mal neun Felder',
		description: 'Zahlen von 1 bis 9, jede nur einmal pro Zeile, Spalte und Block.',
		plans: ['mehrere Schwierigkeitsstufen', 'Notizen für Kandidaten', 'Fehler auf Wunsch markieren'],
		tone: 'sky',
		icon: 'grid',
		planned: false
	},
	{
		id: 'puzzles',
		name: 'Logikrätsel',
		tagline: 'Jeden Tag ein neues Rätsel',
		description: 'Zip: ein Pfad durch jedes Feld, die Zahlen der Reihe nach. Jeden Tag ein neues Rätsel für alle.',
		plans: ['mehrere Rätselarten', 'jeden Tag dasselbe Rätsel für alle', 'Zeit und Serie im Browser'],
		tone: 'pink',
		icon: 'puzzle',
		planned: false
	},
	{
		id: 'snake',
		name: 'Snake',
		tagline: 'Der Klassiker in Pixeln',
		description: 'Äpfel fressen, länger werden und bloß nicht in den eigenen Schwanz beißen.',
		plans: ['Steuerung mit Pfeiltasten, WASD oder Wischen', 'wird mit jeder Länge schneller', 'Highscore bleibt im Browser'],
		tone: 'grass',
		icon: 'snake',
		planned: false
	},
	{
		id: 'pixel-quiz',
		name: 'Pixel-Quiz',
		tagline: 'Quizshow mit Buzzer',
		description: 'Die Quizshow für deine Freunde: Lobby hosten, Board wählen und buzzern. Ihr redet im Discord, die Kamera ist optional.',
		plans: ['Lobbys mit Passwort', 'eigene Boards als JSON oder ZIP', 'Kamerabilder der Kandidaten'],
		tone: 'diamond',
		icon: 'bell',
		planned: false
	},
	{
		id: 'chess',
		name: 'Schach',
		tagline: 'Gewertet, privat oder im Turnier',
		description: 'Online-Schach mit Uhr: gewertete Partien mit Elo, private Lobbys für Freunde und Turniere für bis zu vier.',
		plans: ['gewertete Partien mit Elo', 'private Lobbys mit Einladungslink', 'K.-o.-Turniere für 2 bis 4'],
		tone: 'emerald',
		icon: 'knight',
		planned: false
	},
	{
		id: 'pixel-pasch',
		name: 'Pixel-Pasch',
		tagline: 'Würfeln mit bis zu vier',
		description: 'Fünf Würfel, drei Würfe, dreizehn Felder: Würfeln mit Freunden in einer Lobby oder im K.-o.-Turnier mit Siegertreppchen.',
		plans: ['Lobbys für bis zu vier, Gäste willkommen', 'K.-o.-Turniere mit Spiel um Platz 3', 'der Server würfelt und rechnet'],
		tone: 'redstone',
		icon: 'dice',
		planned: false
	},
	{
		id: 'pixel-ships',
		name: 'Pixel-Ships',
		tagline: 'Seeschlacht zu zweit',
		description: 'Flotte aufstellen, Feld für Feld zielen, versenken. Klassisch oder mit Kommandanten, die aufklären, peilen und Salven feuern.',
		plans: ['klassisch oder mit drei Kommandanten', 'Lobbys zu zweit, Gäste willkommen', 'der Server kennt die Flotten, sonst niemand'],
		tone: 'lapis',
		icon: 'boat',
		planned: false
	}
];

export const gameHref = (id: string) => `/games/${id}/`;

export function getGame(id: string): Game | undefined {
	return GAMES.find((g) => g.id === id);
}
