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
		id: 'snake',
		name: 'Snake',
		tagline: 'Der Klassiker in Pixeln',
		description: 'Äpfel fressen, länger werden und bloß nicht in den eigenen Schwanz beißen.',
		plans: ['Steuerung mit Pfeiltasten, WASD oder Wischen', 'wird mit jeder Länge schneller', 'Highscore bleibt im Browser'],
		tone: 'grass',
		icon: 'snake',
		planned: true
	},
	{
		id: 'wordle',
		name: 'Wordle',
		tagline: 'Ein Wort am Tag',
		description: 'Errate das deutsche Wort mit fünf Buchstaben in sechs Versuchen.',
		plans: ['jeden Tag ein neues Wort', 'Bildschirmtastatur für Handys', 'Ergebnis ohne Spoiler teilen'],
		tone: 'gold',
		icon: 'tiles',
		planned: true
	},
	{
		id: 'sudoku',
		name: 'Sudoku',
		tagline: 'Neun mal neun Felder',
		description: 'Zahlen von 1 bis 9, jede nur einmal pro Zeile, Spalte und Block.',
		plans: ['mehrere Schwierigkeitsstufen', 'Notizen für Kandidaten', 'Fehler auf Wunsch markieren'],
		tone: 'sky',
		icon: 'grid',
		planned: true
	},
	{
		id: 'puzzles',
		name: 'Tagesrätsel',
		tagline: 'Kurze Logikrätsel, jeden Tag neu',
		description: 'Kleine Denkaufgaben für zwischendurch: ein paar Minuten, ein Rätsel pro Tag.',
		plans: ['mehrere Rätselarten', 'jeden Tag dasselbe Rätsel für alle', 'Zeit und Serie im Browser'],
		tone: 'pink',
		icon: 'puzzle',
		planned: true
	}
];

export const gameHref = (id: string) => `/games/${id}/`;

export function getGame(id: string): Game | undefined {
	return GAMES.find((g) => g.id === id);
}
