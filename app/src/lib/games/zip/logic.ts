/** Zip in the browser: drawing the path by the rules. The server checks the finished path. */

export interface ZipRules {
	size: number;
	/** cell -> number */
	numbers: Map<number, number>;
	/** "a-b" with a < b for every wall between two cells */
	walls: Set<string>;
	/** the highest number: the path ends there */
	last: number;
}

const wallKey = (a: number, b: number) => (a < b ? `${a}-${b}` : `${b}-${a}`);

export function rules(size: number, numbers: [number, number][], walls: [number, number][]): ZipRules {
	return {
		size,
		numbers: new Map(numbers),
		walls: new Set(walls.map(([a, b]) => wallKey(a, b))),
		last: Math.max(...numbers.map(([, n]) => n))
	};
}

/** Next to each other and no wall in between. */
export function connected(r: ZipRules, a: number, b: number): boolean {
	const ra = Math.floor(a / r.size);
	const rb = Math.floor(b / r.size);
	const near = (ra === rb && Math.abs(a - b) === 1) || Math.abs(a - b) === r.size;
	return near && !r.walls.has(wallKey(a, b));
}

/** The number the path has to reach next. */
export function nextNumber(r: ZipRules, path: number[]): number {
	return path.filter((cell) => r.numbers.has(cell)).length + 1;
}

/**
 * The path after touching `cell`: a cell already on the path cuts it back to there, a free
 * neighbour of the end extends it (numbers only in order, the last number only as the very last
 * cell). Anything else leaves the path as it is.
 */
export function touch(r: ZipRules, path: number[], cell: number): number[] {
	const at = path.indexOf(cell);
	if (at >= 0) return path.slice(0, at + 1);
	if (!path.length) return r.numbers.get(cell) === 1 ? [cell] : path;
	if (!connected(r, path[path.length - 1], cell)) return path;
	const label = r.numbers.get(cell);
	if (label !== undefined && label !== nextNumber(r, path)) return path;
	if (label === r.last && path.length + 1 !== r.size * r.size) return path;
	return [...path, cell];
}

/** One step from the end of the path with the arrow keys. */
export function step(r: ZipRules, path: number[], key: string): number[] {
	if (!path.length) {
		const start = [...r.numbers].find(([, n]) => n === 1)?.[0];
		return start === undefined ? path : [start];
	}
	const end = path[path.length - 1];
	const delta: Record<string, number> = { ArrowUp: -r.size, ArrowDown: r.size, ArrowLeft: -1, ArrowRight: 1 };
	if (!(key in delta)) return path;
	const cell = end + delta[key];
	if (cell < 0 || cell >= r.size * r.size || !connected(r, end, cell)) return path;
	// stepping back onto the previous cell takes the last step back
	if (path.length > 1 && cell === path[path.length - 2]) return path.slice(0, -1);
	return touch(r, path, cell);
}

export function solved(r: ZipRules, path: number[]): boolean {
	return path.length === r.size * r.size && r.numbers.get(path[path.length - 1]) === r.last;
}
