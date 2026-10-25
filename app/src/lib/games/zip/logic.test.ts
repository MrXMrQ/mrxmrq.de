import assert from 'node:assert/strict';
import { test } from 'node:test';
import { connected, nextNumber, rules, solved, step, touch } from './logic.ts';

// 3 × 3:  1 . .     path: 0 1 2 5 4 3 6 7 8
//         . 2 .     wall between 3 and 4 is not used by the path
//         . . 3
const r = rules(3, [[0, 1], [4, 2], [8, 3]], [[0, 3]]);
const solution = [0, 1, 2, 5, 4, 3, 6, 7, 8];

test('walls and neighbours', () => {
	assert.equal(connected(r, 0, 1), true);
	assert.equal(connected(r, 0, 3), false); // wall
	assert.equal(connected(r, 2, 3), false); // next row, not next to each other
	assert.equal(connected(r, 0, 4), false); // diagonal
});

test('the path starts at 1 and takes the numbers in order', () => {
	assert.deepEqual(touch(r, [], 4), []);
	let path = touch(r, [], 0);
	assert.deepEqual(path, [0]);
	path = touch(r, path, 3); // through the wall
	assert.deepEqual(path, [0]);
	path = touch(r, touch(r, path, 1), 4); // 2 right after 1 is fine
	assert.deepEqual(path, [0, 1, 4]);
	assert.equal(nextNumber(r, path), 3);
	assert.deepEqual(touch(r, path, 5), [0, 1, 4, 5]);
	assert.deepEqual(touch(r, [0, 1, 2, 5], 8), [0, 1, 2, 5]); // the end only as the last cell
});

test('touching the path cuts it back', () => {
	assert.deepEqual(touch(r, [0, 1, 2, 5], 1), [0, 1]);
});

test('arrow keys', () => {
	let path = step(r, [], 'ArrowRight');
	assert.deepEqual(path, [0]);
	path = step(r, path, 'ArrowDown'); // wall
	assert.deepEqual(path, [0]);
	path = step(r, path, 'ArrowRight');
	assert.deepEqual(path, [0, 1]);
	path = step(r, path, 'ArrowLeft'); // back again
	assert.deepEqual(path, [0]);
});

test('solved only when every cell is visited and it ends on the last number', () => {
	let path: number[] = [];
	for (const cell of solution) path = touch(r, path, cell);
	assert.deepEqual(path, solution);
	assert.equal(solved(r, path), true);
	assert.equal(solved(r, path.slice(0, -1)), false);
});
