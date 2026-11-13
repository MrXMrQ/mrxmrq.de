import assert from 'node:assert/strict';
import { test } from 'node:test';
import { conflicts, countOf, History, isFull, move, PEERS, place, toggleNote, type Grid, shapeOf, sym, val } from './logic.ts';

const empty = (): Grid => ({ entries: '0'.repeat(81), notes: Array(81).fill(0) });

test('every cell sees 20 others', () => {
	assert.ok(PEERS.every((p) => p.length === 20));
	assert.ok(PEERS[0].includes(8) && PEERS[0].includes(72) && PEERS[0].includes(20));
	assert.ok(!PEERS[0].includes(30));
});

test('conflicts mark both cells of a clash', () => {
	let g = place(empty(), 0, 5);
	g = place(g, 8, 5); // same row
	g = place(g, 40, 5); // no clash with those
	assert.deepEqual([...conflicts(g.entries)].sort((a, b) => a - b), [0, 8]);
	assert.equal(conflicts(place(g, 8, 0).entries).size, 0);
});

test('placing a digit clears it from the notes around', () => {
	let g = toggleNote(empty(), 1, 5);
	g = toggleNote(g, 1, 3);
	g = toggleNote(g, 30, 5);
	g = place(g, 0, 5);
	assert.equal(g.notes[1], 1 << 2); // only the 3 is left
	assert.equal(g.notes[30], 1 << 4); // does not see cell 0
	assert.equal(toggleNote(toggleNote(empty(), 4, 9), 4, 9).notes[4], 0);
});

test('undo and redo', () => {
	const history = new History();
	let g = empty();
	history.push(g);
	g = place(g, 0, 1);
	history.push(g);
	g = place(g, 1, 2);
	g = history.undo(g)!;
	assert.equal(g.entries.slice(0, 2), '10');
	g = history.undo(g)!;
	assert.equal(g.entries.slice(0, 2), '00');
	assert.equal(history.undo(g), null);
	g = history.redo(g)!;
	assert.equal(g.entries.slice(0, 2), '10');
	history.push(g); // a new move drops the redo steps
	assert.equal(history.canRedo, false);
});

test('counting, full grid, moving', () => {
	assert.equal(countOf(place(place(empty(), 0, 4), 50, 4).entries, 4), 2);
	assert.equal(isFull('1'.repeat(81)), true);
	assert.equal(isFull(empty().entries), false);
	assert.equal(move(0, 'ArrowLeft'), 8);
	assert.equal(move(0, 'ArrowUp'), 72);
	assert.equal(move(80, 'ArrowRight'), 72);
});

test('16 × 16, the Malte mode: letters, boxes of 4 × 4, moving', () => {
	const big = { entries: '0'.repeat(256), notes: Array(256).fill(0) };
	assert.equal(shapeOf(256).peers[0].length, 3 * 15 - 6); // row 15, column 15, box 9 not counted twice
	let g = place(big, 0, 16);
	assert.equal(g.entries[0], 'G');
	assert.equal(sym(10), 'A');
	assert.equal(val('a'), 10);
	assert.equal(val('G'), 16);
	assert.equal(countOf(g.entries, 16), 1);
	// a G in cell 0 clears the G note of a cell in its box (row 3, column 3), not one outside
	g = toggleNote(toggleNote(big, 51, 16), 68, 16);
	g = place(g, 0, 16);
	assert.equal(g.notes[51], 0);
	assert.equal(g.notes[68], 1 << 15);
	assert.deepEqual([...conflicts(place(place(big, 0, 12), 255, 12).entries)], []);
	assert.deepEqual([...conflicts(place(place(big, 0, 12), 51, 12).entries)].sort((a, b) => a - b), [0, 51]);
	assert.equal(move(0, 'ArrowLeft', 16), 15);
	assert.equal(move(0, 'ArrowUp', 16), 240);
});
