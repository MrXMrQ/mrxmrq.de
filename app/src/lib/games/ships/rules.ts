/**
 * Pixel-Ships in the browser: the fleet, placing it, and the commanders with their abilities and
 * what they cover. The server (app/api/shipsrules.py) is the referee; this file only mirrors its
 * geometry for the placement and the previews while aiming (rules.test.ts checks the same cases
 * as test_ships.py), and holds the texts (getters in both languages, see i18n.ts).
 *
 * Cells are numbered 0 … 99 row by row (cell = y * 10 + x), shown as columns A–J and rows 1–10.
 */

import { tr } from '../../i18n.ts';

export const SIZE = 10;
export const CELLS = SIZE * SIZE;
const COLUMNS = 'ABCDEFGHIJ';

export const label = (cell: number) => `${COLUMNS[cell % SIZE]}${Math.floor(cell / SIZE) + 1}`;
export const columnLabel = (x: number) => COLUMNS[x];

export type ShipId = 'carrier' | 'battleship' | 'cruiser' | 'submarine' | 'destroyer';

const ship = (id: ShipId, size: number, de: string, en: string) => ({
	id,
	size,
	get name() {
		return tr(de, en);
	}
});

export const FLEET: { id: ShipId; name: string; size: number }[] = [
	ship('carrier', 5, 'Träger', 'Carrier'),
	ship('battleship', 4, 'Schlachtschiff', 'Battleship'),
	ship('cruiser', 3, 'Kreuzer', 'Cruiser'),
	ship('submarine', 3, 'U-Boot', 'Submarine'),
	ship('destroyer', 2, 'Zerstörer', 'Destroyer')
];

export const shipName = (id: string) => FLEET.find((s) => s.id === id)?.name ?? id;

export type Dir = 'h' | 'v';

/** one ship as the server takes it: its first cell (top or left end) and its direction */
export interface Placed {
	cell: number;
	dir: Dir;
}

/** a fleet being placed: one entry per ship of FLEET, null while it isn't on the sea */
export type Layout = (Placed | null)[];

export const MODES = {
	classic: {
		get name() {
			return tr('Klassisch', 'Classic');
		},
		get short() {
			return tr('Nur Schüsse, wie auf Papier', 'Only shots, like on paper');
		}
	},
	tactics: {
		name: 'Pixel-Ships',
		get short() {
			return tr('Mit Kommandanten, Energie und Fähigkeiten', 'With commanders, energy and abilities');
		}
	}
};
export type Mode = keyof typeof MODES;

export const ENERGY = { action: 1, max: 10 };

// ---------- the fleet ----------

/** The cells of a ship from its first cell, null if it sticks out of the sea. */
export function shipCells(cell: number, dir: Dir, size: number): number[] | null {
	const x = cell % SIZE;
	const y = Math.floor(cell / SIZE);
	if (cell < 0 || cell >= CELLS || (dir === 'h' ? x + size : y + size) > SIZE) return null;
	return Array.from({ length: size }, (_, i) => cell + i * (dir === 'h' ? 1 : SIZE));
}

/** The cells of every placed ship except `skip`: cell -> index of the ship. */
export function occupied(layout: Layout, skip = -1): Map<number, number> {
	const cells = new Map<number, number>();
	layout.forEach((placed, i) => {
		if (!placed || i === skip) return;
		for (const c of shipCells(placed.cell, placed.dir, FLEET[i].size) ?? []) cells.set(c, i);
	});
	return cells;
}

/** Whether ship `index` fits at a cell: on the sea and not on another ship (touching is fine). */
export function fits(layout: Layout, index: number, cell: number, dir: Dir): boolean {
	const cells = shipCells(cell, dir, FLEET[index].size);
	if (!cells) return false;
	const taken = occupied(layout, index);
	return cells.every((c) => !taken.has(c));
}

// ---------- the ship in hand ----------

/** where a ship in hand points from the part it is held by: right, down, left, up (clockwise) */
export type Heading = 0 | 1 | 2 | 3;
const STEPS = [[1, 0], [0, 1], [-1, 0], [0, -1]] as const;

/**
 * The cells of a ship of `size` held by its part `grab` at `cell` and pointing to `heading`, part by
 * part; null for a part off the sea. Turning the heading turns the ship around the held part.
 */
export function heldCells(cell: number, heading: Heading, size: number, grab: number): (number | null)[] {
	const [dx, dy] = STEPS[heading];
	const x0 = cell % SIZE;
	const y0 = Math.floor(cell / SIZE);
	return Array.from({ length: size }, (_, i) => {
		const x = x0 + (i - grab) * dx;
		const y = y0 + (i - grab) * dy;
		return x >= 0 && x < SIZE && y >= 0 && y < SIZE ? y * SIZE + x : null;
	});
}

/** A held ship as the server takes it (first cell top or left, direction), null if it sticks out. */
export function heldPlaced(cell: number, heading: Heading, size: number, grab: number): Placed | null {
	const cells = heldCells(cell, heading, size, grab);
	if (cells.some((c) => c === null)) return null;
	return { cell: Math.min(...(cells as number[])), dir: heading % 2 === 0 ? 'h' : 'v' };
}

/** How a placed ship is held when it is picked up at one of its cells: by that part, as it lies. */
export function holdAt(placed: Placed, size: number, cell: number): { heading: Heading; grab: number } {
	const cells = shipCells(placed.cell, placed.dir, size) ?? [];
	return { heading: placed.dir === 'h' ? 0 : 1, grab: Math.max(0, cells.indexOf(cell)) };
}

export const complete = (layout: Layout): layout is Placed[] =>
	layout.length === FLEET.length && layout.every((p, i) => p !== null && fits(layout, i, p.cell, p.dir));

/** A random valid fleet. */
export function randomLayout(random: () => number = Math.random): Placed[] {
	for (;;) {
		const layout: Layout = FLEET.map(() => null);
		let ok = true;
		for (let i = 0; i < FLEET.length && ok; i++) {
			ok = false;
			for (let attempt = 0; attempt < 200; attempt++) {
				const placed: Placed = { cell: Math.floor(random() * CELLS), dir: random() < 0.5 ? 'h' : 'v' };
				if (fits(layout, i, placed.cell, placed.dir)) {
					layout[i] = placed;
					ok = true;
					break;
				}
			}
		}
		if (ok && complete(layout)) return layout;
	}
}

/** A layout read from storage, if it is a complete valid fleet. */
export function validLayout(raw: unknown): Placed[] | null {
	if (!Array.isArray(raw) || raw.length !== FLEET.length) return null;
	const layout = raw.map((p) =>
		p && typeof p === 'object' && Number.isInteger(p.cell) && (p.dir === 'h' || p.dir === 'v') ? { cell: p.cell as number, dir: p.dir as Dir } : null
	);
	return complete(layout) ? layout : null;
}

// ---------- commanders ----------

export type CharacterId = 'scout' | 'gunner' | 'navigator';
export type AbilityId = 'spyglass' | 'sector' | 'recon' | 'double' | 'salvo' | 'barrage' | 'bearing' | 'crossbearing' | 'chart';
export type Tier = 'light' | 'mid' | 'ultimate';

export const TIERS: Record<Tier, { name: string; cost: number }> = {
	light: {
		get name() {
			return tr('Leicht', 'Light');
		},
		cost: 2
	},
	mid: {
		get name() {
			return tr('Mittel', 'Medium');
		},
		cost: 4
	},
	ultimate: {
		get name() {
			return tr('Ultimativ', 'Ultimate');
		},
		cost: 8
	}
};

export interface Ability {
	id: AbilityId;
	character: CharacterId;
	tier: Tier;
	cost: number;
	name: string;
	/** attacks shoot (hits, sinking), scans only show */
	attack: boolean;
	/** what the player chooses: an area around a cell, two cells, a line (with direction), nothing */
	target: 'cell' | 'pair' | 'line' | 'none';
	shape?: 'cross' | 'square3' | 'square5';
	length?: number;
	/** bearings: water up to the first ship segment from the edges */
	ray?: boolean;
	once?: boolean;
	/** one line for cards and buttons */
	short: string;
	/** the exact rule */
	rule: string;
}

export interface Commander {
	id: CharacterId;
	name: string;
	role: string;
	tone: string;
	icon: string;
	style: string;
	abilities: [Ability, Ability, Ability];
}

/** both languages of a text: [German, English] */
type Both = [string, string];

// the texts become getters, so cards and buttons follow the language switch
const ability = ({
	name,
	short,
	rule,
	...a
}: Omit<Ability, 'cost' | 'name' | 'short' | 'rule'> & { name: Both; short: Both; rule: Both }): Ability => ({
	...a,
	cost: TIERS[a.tier].cost,
	get name() {
		return tr(...name);
	},
	get short() {
		return tr(...short);
	},
	get rule() {
		return tr(...rule);
	}
});

export const COMMANDERS: Record<CharacterId, Commander> = {
	scout: {
		id: 'scout',
		get name() {
			return tr('Möwe', 'Gull');
		},
		get role() {
			return tr('Aufklärung', 'Scouting');
		},
		tone: 'sky',
		icon: 'gull',
		get style() {
			return tr('Sieht, wo andere raten. Ihre Fähigkeiten schießen nie, sie zeigen genau, wo sich ein Schuss lohnt.', 'Sees where others guess. Her abilities never shoot, they show exactly where a shot is worth it.');
		},
		abilities: [
			ability({ id: 'spyglass', character: 'scout', tier: 'light', name: ['Fernglas', 'Spyglass'], attack: false, target: 'cell', shape: 'cross', short: ['Kreuz aus 5 Feldern aufklären', 'Scout a cross of 5 cells'], rule: ['Ein Feld und seine vier Nachbarn: zeigt genau, auf welchen ein Schiffsteil liegt.', 'A cell and its four neighbours: shows exactly which of them hold a ship part.'] }),
			ability({ id: 'sector', character: 'scout', tier: 'mid', name: ['Sektorscan', 'Sector scan'], attack: false, target: 'cell', shape: 'square3', short: ['3 × 3 Felder aufklären', 'Scout 3 × 3 cells'], rule: ['3 × 3 Felder um ein Feld: zeigt genau, auf welchen ein Schiffsteil liegt.', '3 × 3 cells around a cell: shows exactly which of them hold a ship part.'] }),
			ability({ id: 'recon', character: 'scout', tier: 'ultimate', name: ['Luftaufklärung', 'Air recon'], attack: false, target: 'cell', shape: 'square5', short: ['5 × 5 Felder aufklären', 'Scout 5 × 5 cells'], rule: ['5 × 5 Felder um ein Feld: zeigt genau, auf welchen ein Schiffsteil liegt.', '5 × 5 cells around a cell: shows exactly which of them hold a ship part.'] })
		]
	},
	gunner: {
		id: 'gunner',
		get name() {
			return tr('Donner', 'Thunder');
		},
		get role() {
			return tr('Artillerie', 'Artillery');
		},
		tone: 'redstone',
		icon: 'cannon',
		get style() {
			return tr('Schießt lieber öfter. Mehr Schüsse in einem Zug, aber kein Blick unter Wasser.', 'Would rather shoot more often. More shots in one turn, but no look under water.');
		},
		abilities: [
			ability({ id: 'double', character: 'gunner', tier: 'light', name: ['Doppelschuss', 'Double shot'], attack: true, target: 'pair', short: ['Zwei Felder beschießen', 'Fire at two cells'], rule: ['Zwei beliebige Felder, auf die du noch nicht geschossen hast, auf einmal beschießen.', 'Fire at any two cells you haven’t shot at yet, at once.'] }),
			ability({ id: 'salvo', character: 'gunner', tier: 'mid', name: ['Salve', 'Salvo'], attack: true, target: 'line', length: 4, short: ['Linie aus 4 Feldern beschießen', 'Fire at a line of 4 cells'], rule: ['Vier Felder in einer Linie nach rechts oder unten beschießen (am Rand weniger). Schon beschossene Felder zählen nicht doppelt.', 'Fire at four cells in a line to the right or down (fewer at the edge). Cells already shot at don’t count twice.'] }),
			ability({ id: 'barrage', character: 'gunner', tier: 'ultimate', name: ['Sperrfeuer', 'Barrage'], attack: true, target: 'cell', shape: 'square3', short: ['3 × 3 Felder beschießen', 'Fire at 3 × 3 cells'], rule: ['3 × 3 Felder um ein Feld auf einmal beschießen. Schon beschossene Felder zählen nicht doppelt.', 'Fire at 3 × 3 cells around a cell at once. Cells already shot at don’t count twice.'] })
		]
	},
	navigator: {
		id: 'navigator',
		get name() {
			return tr('Kompass', 'Compass');
		},
		get role() {
			return tr('Navigation', 'Navigation');
		},
		tone: 'amethyst',
		icon: 'compass',
		get style() {
			return tr('Denkt in Linien und Zahlen. Peilt quer über das Meer und lässt dich die Flotte erschließen.', 'Thinks in lines and numbers. Takes bearings across the sea and lets you work out the fleet.');
		},
		abilities: [
			ability({ id: 'bearing', character: 'navigator', tier: 'light', name: ['Peilung', 'Bearing'], attack: false, target: 'line', ray: true, short: ['Eine Zeile oder Spalte anpeilen', 'Take a bearing along a row or column'], rule: ['Eine ganze Zeile oder Spalte, von beiden Rändern aus: zeigt Wasser bis zum ersten Schiffsteil und dieses Teil.', 'A whole row or column, from both edges: shows water up to the first ship part, and that part.'] }),
			ability({ id: 'crossbearing', character: 'navigator', tier: 'mid', name: ['Kreuzpeilung', 'Cross bearing'], attack: false, target: 'cell', ray: true, short: ['Zeile und Spalte von allen Rändern', 'Row and column from all edges'], rule: ['Zeile und Spalte eines Feldes, von allen vier Rändern aus: zeigt Wasser bis zum ersten Schiffsteil und dieses Teil.', 'Row and column of a cell, from all four edges: shows water up to the first ship part, and that part.'] }),
			ability({ id: 'chart', character: 'navigator', tier: 'ultimate', name: ['Lagekarte', 'Sea chart'], attack: false, target: 'none', once: true, short: ['Schiffsteile je Zeile und Spalte', 'Ship parts per row and column'], rule: ['Zeigt für jede Zeile und jede Spalte, wie viele Schiffsteile dort liegen; leere Zeilen und Spalten werden zu Wasser. Einmal pro Spiel.', 'Shows for every row and column how many ship parts lie there; empty rows and columns turn to water. Once per game.'] })
		]
	}
};

export const CHARACTER_IDS = Object.keys(COMMANDERS) as CharacterId[];

export const ABILITIES = Object.fromEntries(
	Object.values(COMMANDERS).flatMap((c) => c.abilities.map((a) => [a.id, a]))
) as Record<AbilityId, Ability>;

// ---------- what an ability covers (the preview while aiming) ----------

/** An area around a cell, clipped at the edge of the sea, row by row. */
export function area(shape: NonNullable<Ability['shape']>, center: number): number[] {
	const cx = center % SIZE;
	const cy = Math.floor(center / SIZE);
	const offsets =
		shape === 'cross'
			? [[0, -1], [-1, 0], [0, 0], [1, 0], [0, 1]]
			: Array.from({ length: (shape === 'square3' ? 3 : 5) ** 2 }, (_, i) => {
					const r = shape === 'square3' ? 1 : 2;
					const side = 2 * r + 1;
					return [(i % side) - r, Math.floor(i / side) - r];
				});
	return offsets
		.map(([dx, dy]) => [cx + dx, cy + dy])
		.filter(([x, y]) => x >= 0 && x < SIZE && y >= 0 && y < SIZE)
		.map(([x, y]) => y * SIZE + x)
		.sort((a, b) => a - b);
}

export const row = (cell: number) => Array.from({ length: SIZE }, (_, i) => Math.floor(cell / SIZE) * SIZE + i);
export const column = (cell: number) => Array.from({ length: SIZE }, (_, i) => i * SIZE + (cell % SIZE));

/** what the browser sends with an ability */
export interface Target {
	cell?: number;
	cells?: number[];
	dir?: Dir;
}

/** The cells an ability covers with a target (for the preview; the server decides). */
export function coverage(a: Ability, target: Target): number[] {
	if (a.target === 'none') return Array.from({ length: CELLS }, (_, i) => i);
	if (a.target === 'pair') return [...new Set(target.cells ?? [])];
	const cell = target.cell;
	if (cell === undefined || cell < 0 || cell >= CELLS) return [];
	if (a.ray && a.target === 'cell') return [...new Set([...row(cell), ...column(cell)])].sort((x, y) => x - y);
	if (a.ray) return target.dir === 'v' ? column(cell) : row(cell);
	if (a.target === 'cell' && a.shape) return area(a.shape, cell);
	const dir = target.dir ?? 'h';
	const free = SIZE - (dir === 'h' ? cell % SIZE : Math.floor(cell / SIZE));
	return shipCells(cell, dir, Math.min(a.length ?? 1, free)) ?? [];
}
