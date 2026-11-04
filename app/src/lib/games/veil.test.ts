import assert from 'node:assert/strict';
import { test } from 'node:test';
import { veil, type VeilKind } from './veil.ts';

const KINDS: VeilKind[] = ['sudoku', 'zip', 'minesweeper'];

test('the picture stays the same all day and changes with the next one', () => {
	for (const kind of KINDS) {
		assert.deepEqual(veil(kind, '2026-10-30'), veil(kind, '2026-10-30'));
		assert.notEqual(JSON.stringify(veil(kind, '2026-10-30')), JSON.stringify(veil(kind, '2026-10-31')));
	}
});

test('it fits the board of its game', () => {
	assert.equal(veil('sudoku', '2026-10-30').width, 36);
	assert.equal(veil('sudoku', '2026-10-30').height, 36);
	assert.equal(veil('zip', '2026-10-30').width, 24);
	// a Minesweeper board of the day's level: three pixels per cell
	const hard = veil('minesweeper', '2026-10-30', { columns: 30, rows: 16 });
	assert.deepEqual([hard.width, hard.height], [90, 48]);
});

test('every pixel of a path is a rectangle one pixel high', () => {
	for (const kind of KINDS) {
		for (const { d } of veil(kind, '2026-10-30').layers) assert.match(d, /^(M\d+ \d+h\d+v1H\d+z)+$/);
	}
});
