import assert from 'node:assert/strict';
import { test } from 'node:test';
import { intent, layout, minesLeft, MoveQueue, neighbours, overlay, shouldTurn, type Move } from './logic.ts';

// 3 × 3 as the server shows it: the top row covered, a flag on the left, a 1 and a 2 below it
//   . . .
//   F 1 2
//   0 0 1
const cells = '...F12001';

test('neighbours stay on the board', () => {
	assert.deepEqual(neighbours(3, 3, 4), [0, 1, 2, 3, 5, 6, 7, 8]);
	assert.deepEqual(neighbours(3, 3, 0), [1, 3, 4]);
	assert.deepEqual(neighbours(30, 16, 479), [448, 449, 478]);
});

test('what a click does', () => {
	assert.equal(intent(cells, 3, 3, 0, false), 'r0');
	assert.equal(intent(cells, 3, 3, 0, true), 'f0');
	// a flag is never opened by mistake, only taken off in flag mode
	assert.equal(intent(cells, 3, 3, 3, false), null);
	assert.equal(intent(cells, 3, 3, 3, true), 'f3');
	// the 1 has its flag: a chord; the 2 hasn't: nothing to send
	assert.equal(intent(cells, 3, 3, 4, false), 'c4');
	assert.equal(intent(cells, 3, 3, 4, true), 'c4');
	assert.equal(intent(cells, 3, 3, 5, false), null);
	// an empty cell and a cell on its way do nothing
	assert.equal(intent(cells, 3, 3, 6, false), null);
	assert.equal(intent('p..F12001', 3, 3, 0, false), null);
	// a chord with nothing left to open
	assert.equal(intent('FFF' + 'F32' + '001', 3, 3, 4, false), null);
});

test('moves on their way show at once', () => {
	assert.equal(overlay(cells, 3, 3, []), cells);
	assert.equal(overlay(cells, 3, 3, ['f0', 'f3', 'r2']), 'F.p.12001');
	// the flag goes on and off again
	assert.equal(overlay(cells, 3, 3, ['f1', 'f1']), cells);
	// a chord presses what it will open
	assert.equal(overlay(cells, 3, 3, ['c4']), 'pppF12001');
});

test('mines left', () => {
	assert.equal(minesLeft(cells, 2), 1);
	assert.equal(minesLeft('FFF', 2), -1);
	// a wrong flag at the end still was a flag
	assert.equal(minesLeft('W*X', 2), 1);
});

test('turning a wide board', () => {
	const flat = layout(30, 16, false);
	assert.deepEqual([flat.columns, flat.rows, flat.cellAt(1, 2)], [30, 16, 32]);
	const turned = layout(30, 16, true);
	assert.deepEqual([turned.columns, turned.rows], [16, 30]);
	// row 2 on screen is column 2 of the board, column 1 on screen its row 1
	assert.equal(turned.cellAt(2, 1), 32);
	// every cell appears exactly once
	const seen = new Set<number>();
	for (let r = 0; r < turned.rows; r++) for (let c = 0; c < turned.columns; c++) seen.add(turned.cellAt(r, c));
	assert.equal(seen.size, 480);
	assert.equal(shouldTurn(30, 16, 360), true);
	assert.equal(shouldTurn(30, 16, 900), false);
	assert.equal(shouldTurn(16, 16, 300), false);
});

test('the queue sends what piled up as one batch', async () => {
	const sent: Move[][] = [];
	let release: () => void = () => {};
	const changes: Move[][] = [];
	const queue = new MoveQueue(
		(moves) => {
			sent.push(moves);
			return new Promise((resolve) => (release = resolve));
		},
		(pending) => changes.push(pending),
		() => {
			throw new Error('nothing fails here');
		}
	);
	queue.push('r1');
	queue.push('f2');
	queue.push('r3');
	assert.deepEqual(sent, [['r1']]);
	assert.deepEqual(queue.pending, ['r1', 'f2', 'r3']);
	release();
	await new Promise((resolve) => setTimeout(resolve));
	assert.deepEqual(sent, [['r1'], ['f2', 'r3']]);
	release();
	await new Promise((resolve) => setTimeout(resolve));
	assert.equal(queue.busy, false);
	assert.deepEqual(changes.at(-1), []);
});

test('a failed batch drops what waits', async () => {
	let failed: unknown = null;
	let reject: (err: Error) => void = () => {};
	const queue = new MoveQueue(
		() => new Promise((_, no) => (reject = no)),
		() => {},
		(err) => (failed = err)
	);
	queue.push('r1');
	queue.push('r2');
	reject(new Error('over'));
	await new Promise((resolve) => setTimeout(resolve));
	assert.equal((failed as Error).message, 'over');
	assert.deepEqual(queue.pending, []);
});
