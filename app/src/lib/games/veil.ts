/**
 * The picture behind the start button of a daily puzzle: a coarse mosaic that looks like the day's
 * board. It is not the puzzle. That stays on the server until the clock runs, or anyone could read
 * it from the network and solve it before starting. No DOM here, so the node tests can check it.
 */

export type VeilKind = 'sudoku' | 'zip' | 'minesweeper';
export type Veil = { width: number; height: number; layers: { tone: string; d: string }[] };

type Pixels = (string | null)[][];

function seeded(text: string) {
	let seed = 2166136261;
	for (let i = 0; i < text.length; i++) seed = Math.imul(seed ^ text.charCodeAt(i), 16777619);
	return () => {
		seed = (seed + 0x6d2b79f5) | 0;
		let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
		t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

const blank = (width: number, height: number): Pixels => Array.from({ length: height }, () => Array(width).fill(null));

function fill(pixels: Pixels, x: number, y: number, size: number, tone: (px: number, py: number) => string) {
	for (let py = 0; py < size; py++) {
		for (let px = 0; px < size; px++) pixels[y + py][x + px] = tone(px, py);
	}
}

/** Cells of four pixels; a digit is a dark clump in the middle of its cell. */
function sudoku(rand: () => number) {
	const pixels = blank(36, 36);
	for (let row = 0; row < 9; row++) {
		for (let col = 0; col < 9; col++) {
			const base = (Math.floor(row / 3) + Math.floor(col / 3)) % 2 ? 'shade' : 'paper';
			const digit = rand() < 0.36;
			fill(pixels, col * 4, row * 4, 4, (px, py) => {
				const inner = px > 0 && px < 3 && py > 0 && py < 3;
				if (digit && inner) return rand() < 0.75 ? 'ink' : 'mid';
				if (digit && rand() < 0.3) return 'mid';
				return rand() < 0.1 ? 'shade' : base;
			});
		}
	}
	return pixels;
}

/** A path winding through part of a board of six cells, with a few dark numbers on it. */
function zip(rand: () => number) {
	const pixels = blank(24, 24);
	const length = 16 + Math.floor(rand() * 14);
	const inner = (at: number) => at > 0 && at < 3;
	for (let row = 0; row < 6; row++) {
		for (let col = 0; col < 6; col++) {
			const step = row * 6 + (row % 2 ? 5 - col : col);
			const on = step < length;
			const number = on && rand() < 0.2;
			// the path runs along its row and turns into the next one at the end
			const down = on && step % 6 === 5 && step + 1 < length;
			const up = on && step % 6 === 0 && step > 0;
			const left = on && (row % 2 ? step % 6 !== 5 : step % 6 !== 0);
			const right = on && (row % 2 ? step % 6 !== 0 : step % 6 !== 5);
			fill(pixels, col * 4, row * 4, 4, (px, py) => {
				if (number && inner(px) && inner(py)) return 'ink';
				const path = (inner(py) && ((px === 0 && left) || (px === 3 && right) || inner(px))) || (inner(px) && ((py === 3 && down) || (py === 0 && up)));
				if (on && path) return rand() < 0.1 ? 'mid' : 'trail';
				return rand() < 0.1 ? 'shade' : 'paper';
			});
		}
	}
	return pixels;
}

/**
 * Covered blocks of three pixels with a bevel, and an uncovered patch in the middle with a few dark
 * numbers: any minefield of that size, never the day's (`columns` × `rows` of its level).
 */
function minesweeper(rand: () => number, columns: number, rows: number) {
	const pixels = blank(columns * 3, rows * 3);
	// the patch: a rough blob around the middle
	const cx = (columns - 1) / 2 + (rand() - 0.5) * columns * 0.3;
	const cy = (rows - 1) / 2 + (rand() - 0.5) * rows * 0.3;
	const radius = Math.min(columns, rows) * (0.22 + rand() * 0.1);
	for (let row = 0; row < rows; row++) {
		for (let col = 0; col < columns; col++) {
			const open = Math.hypot((col - cx) * 0.8, row - cy) < radius + (rand() - 0.5) * 1.6;
			const number = open && rand() < 0.3;
			fill(pixels, col * 3, row * 3, 3, (px, py) => {
				if (open) return number && px === 1 && py === 1 ? 'ink' : rand() < 0.08 ? 'shade' : 'paper';
				// a covered block: the tone, with a darker seam to the next one
				return px === 2 || py === 2 ? 'mid' : 'trail';
			});
		}
	}
	return pixels;
}

/** Pixels of one color as one path, runs of a row as one rectangle: far fewer elements than pixels. */
function layers(pixels: Pixels) {
	const paths = new Map<string, string[]>();
	pixels.forEach((row, y) => {
		for (let x = 0; x < row.length; ) {
			const tone = row[x];
			let end = x + 1;
			while (end < row.length && row[end] === tone) end++;
			if (tone) {
				if (!paths.has(tone)) paths.set(tone, []);
				paths.get(tone)!.push(`M${x} ${y}h${end - x}v1H${x}z`);
			}
			x = end;
		}
	});
	return [...paths].map(([tone, parts]) => ({ tone, d: parts.join('') }));
}

/** The same picture all day, another one tomorrow; `shape` is the size of a Minesweeper board. */
export function veil(kind: VeilKind, day: string, shape = { columns: 9, rows: 9 }): Veil {
	const rand = seeded(`${kind}:${day}`);
	const pixels = kind === 'sudoku' ? sudoku(rand) : kind === 'zip' ? zip(rand) : minesweeper(rand, shape.columns, shape.rows);
	return { width: pixels[0].length, height: pixels.length, layers: layers(pixels) };
}
