import assert from 'node:assert/strict';
import { test } from 'node:test';
import fixture from '../../../../api/fixtures/sudoku-replay.json' with { type: 'json' };
import { decode, encode, frames, start } from './replay.ts';

test('the same board as the server (fixtures/sudoku-replay.json)', () => {
	const moves = decode(fixture.moves);
	const last = frames(fixture.givens, moves).at(-1)!;
	assert.equal(last.entries, fixture.entries);
	assert.deepEqual(last.notes, fixture.notes);
});

test('a time that looks like a move is still a time', () => {
	// "1p0u3": one tenth, then the digit 3 into cell 0u (30), not "1p0" tenths and an undo
	assert.deepEqual(decode('1p0u3'), [{ t: 1, op: 'p', cell: 30, digit: 3 }]);
	assert.deepEqual(decode('pn0a1,1u'), [
		{ t: 25, op: 'n', cell: 10, digit: 1 },
		{ t: 26, op: 'u', cell: -1, digit: 0 }
	]);
});

test('logs survive encoding', () => {
	const moves = decode(fixture.moves);
	assert.equal(encode(moves), fixture.moves);
	assert.equal(encode([{ t: 0, op: 'p', cell: 80, digit: 9 }, { t: 37, op: 'c', cell: -1, digit: 0 }]), '0p289,11c');
});

test('every frame follows from the one before', () => {
	const moves = decode(fixture.moves);
	const all = frames(fixture.givens, moves);
	assert.equal(all.length, moves.length);
	// a check changes nothing on the board
	assert.equal(all.at(-1), all.at(-2));
	assert.deepEqual(start(fixture.givens).notes, Array(81).fill(0));
});

test('16 × 16: letters survive encoding and play back', () => {
	const givens = '0'.repeat(256);
	const moves = [
		{ t: 5, op: 'p' as const, cell: 255, digit: 16 },
		{ t: 9, op: 'n' as const, cell: 17, digit: 10 },
		{ t: 12, op: 'p' as const, cell: 17, digit: 9 }
	];
	const text = encode(moves);
	assert.equal(text, '5p73g,4n0ha,3p0h9');
	assert.deepEqual(decode(text), moves);
	const last = frames(givens, moves).at(-1)!;
	assert.equal(last.entries[255], 'G');
	assert.equal(last.entries[17], '9');
	assert.equal(start(givens).notes.length, 256);
});
