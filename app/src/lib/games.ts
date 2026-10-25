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
	}
];

export const gameHref = (id: string) => `/games/${id}/`;

export function getGame(id: string): Game | undefined {
	return GAMES.find((g) => g.id === id);
}
