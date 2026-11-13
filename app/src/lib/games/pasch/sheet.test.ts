import assert from 'node:assert/strict';
import { test } from 'node:test';
import { BOX_COUNT, BOXES, compare, isFiveKind, LOWER, PIPS, UPPER } from './sheet.ts';
import type { GameView } from './types.ts';

function view(patch: Partial<GameView> = {}): GameView {
	return {
		id: 'G1', mode: 'casual', stake: 0, status: 'active', phase: 'play', reason: null, you: 0, host: 0, turn: 0, version: 0,
		round: 1, dice: [0, 0, 0, 0, 0], held: [false, false, false, false, false], rolls: 0, rollsLeft: 3, options: null,
		players: [], turnLeft: null, grace: null, tiebreak: null, last: null, tournament: null, slot: null, rematch: null,
		...patch
	};
}

test('the sheet has 13 boxes with a name each, the lower ones with what counts', () => {
	assert.equal(BOX_COUNT, 13);
	assert.deepEqual(new Set([...UPPER, ...LOWER]).size, 13);
	assert.ok([...UPPER, ...LOWER].every((box) => BOXES[box].name));
	assert.ok(LOWER.every((box) => BOXES[box].hint));
});

test('every face shows its number of pips', () => {
	for (let face = 1; face <= 6; face++) assert.equal(PIPS[face].length, face);
	assert.ok(Object.values(PIPS).every((pips) => pips.every((p) => p >= 0 && p < 9)));
});

test('the first state of a new game is its start', () => {
	assert.deepEqual(compare(null, view()).changes, ['start']);
	assert.deepEqual(compare(null, view({ version: 5 })).changes, []);
});

test('a roll throws the dice that are not held', () => {
	const first = compare(view(), view({ version: 1, rolls: 1, dice: [1, 2, 3, 4, 5] }));
	assert.deepEqual(first, { thrown: [0, 1, 2, 3, 4], changes: ['roll'] });
	const second = compare(
		view({ version: 1, rolls: 1, held: [true, false, true, false, false] }),
		view({ version: 2, rolls: 2, held: [true, false, true, false, false] })
	);
	assert.deepEqual(second.thrown, [1, 3, 4]);
});

test('holding dice or a reconnect changes nothing', () => {
	const before = view({ version: 1, rolls: 1 });
	assert.deepEqual(compare(before, view({ version: 1, rolls: 1, held: [true, true, false, false, false] })), { thrown: [], changes: [] });
	assert.deepEqual(compare(before, before), { thrown: [], changes: [] });
});

test('an entry and the next turn', () => {
	const rolled = view({ version: 1, rolls: 1, you: 1 });
	const scored = view({ version: 2, turn: 1, you: 1, last: { seat: 0, box: 'chance', points: 17, bonus: false, dice: [1, 2, 3, 5, 6] } });
	assert.deepEqual(compare(rolled, scored).changes, ['score', 'yourTurn']);
	// entering a Pixel-Pasch is an entry: it was celebrated when it was rolled
	const entered = view({ version: 2, turn: 1, last: { seat: 0, box: 'five_kind', points: 50, bonus: false, dice: [4, 4, 4, 4, 4] } });
	assert.deepEqual(compare(rolled, entered).changes, ['score']);
});

test('a Pixel-Pasch is celebrated when it is rolled', () => {
	const before = view({ version: 1, rolls: 1, dice: [4, 4, 4, 2, 4], held: [true, true, true, false, true] });
	const rolled = view({ version: 2, rolls: 2, dice: [4, 4, 4, 4, 4], held: [true, true, true, false, true] });
	assert.deepEqual(compare(before, rolled), { thrown: [3], changes: ['roll', 'fiveKind'] });
	const almost = view({ version: 2, rolls: 2, dice: [4, 4, 4, 1, 4], held: [true, true, true, false, true] });
	assert.deepEqual(compare(before, almost).changes, ['roll']);
	const tiebreak = compare(view({ phase: 'tiebreak', version: 30 }), view({ phase: 'tiebreak', version: 31, turn: 1, last: { seat: 0, tiebreak: 30, dice: [6, 6, 6, 6, 6] } }));
	assert.deepEqual(tiebreak.changes, ['tiebreak', 'fiveKind']);
});

test('only rolled dice count as five of a kind', () => {
	assert.ok(isFiveKind([2, 2, 2, 2, 2]));
	assert.ok(!isFiveKind([0, 0, 0, 0, 0]));
	assert.ok(!isFiveKind([2, 2, 2, 2, 3]));
});

test('leaving, the Stechen and the end', () => {
	const before = view({ version: 4, turn: 0, you: 0 });
	assert.deepEqual(compare(before, view({ version: 5, turn: 1, last: { seat: 0, out: 'left' } })).changes, ['out']);
	const tiebreak = compare(view({ phase: 'tiebreak', version: 30 }), view({ phase: 'tiebreak', version: 31, turn: 1, last: { seat: 0, tiebreak: 17, dice: [1, 2, 3, 5, 6] } }));
	assert.deepEqual(tiebreak, { thrown: [0, 1, 2, 3, 4], changes: ['tiebreak'] });
	const end = compare(before, view({ version: 5, status: 'finished', turn: null, last: { seat: 0, box: 'chance', points: 9, dice: [1, 1, 2, 2, 3] } }));
	assert.deepEqual(end.changes, ['score', 'end']);
});
