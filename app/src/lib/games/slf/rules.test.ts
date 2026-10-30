import assert from 'node:assert/strict';
import { test } from 'node:test';
import { categoryProblem, clock, compareKey, firstLetter, leftEarly, letterHint, missingFields, moved, placedResults, requiredVotes, ruleOf, thresholdLine, thresholdNote } from './rules.ts';
import type { FinalRow } from './types.ts';

test('the threshold is the same as on the server', () => {
	const table: [number, number, number][] = [
		[2, 50, 1], [2, 66, 2], [3, 66, 2], [4, 66, 3], [5, 66, 4], [6, 66, 4], [4, 75, 3], [4, 100, 4], [3, 75, 3], [8, 75, 6]
	];
	for (const [voters, percent, need] of table) assert.equal(requiredVotes(voters, percent), need, `${voters} ${percent}`);
});

test('the threshold in words names the real number of votes', () => {
	assert.match(thresholdLine(4, 66), /3 von 4 Stimmen \(66 %\)/);
	assert.match(thresholdNote(2, 50) ?? '', /eine einzige Stimme/);
	assert.match(thresholdNote(2, 66) ?? '', /alle zustimmen/);
	assert.equal(thresholdNote(4, 66), null);
});

test('first letters and the basic rule', () => {
	assert.equal(firstLetter('  äpfel'), 'A');
	assert.equal(firstLetter('Österreich'), 'O');
	assert.equal(firstLetter('"Bad" Homburg'), 'B');
	assert.equal(firstLetter('...'), '');
	assert.equal(ruleOf('Bär', 'B'), 'ok');
	assert.equal(ruleOf('bär', 'B'), 'ok');
	assert.equal(ruleOf('  ', 'B'), 'empty');
	assert.equal(ruleOf('...', 'B'), 'empty');
	assert.equal(ruleOf('Hamburg', 'B'), 'letter');
	assert.equal(missingFields(['Bonn', '', 'Hamburg', 'bär'], 'B'), 2);
});

test('names compare without case, accents, spaces and punctuation', () => {
	assert.equal(compareKey('Bär'), compareKey('BAER'));
	assert.equal(compareKey('St. Pauli'), compareKey('st pauli'));
	assert.equal(compareKey('Straße'), compareKey('strasse'));
	assert.notEqual(compareKey('Bär'), compareKey('Bar'));
});

test('category lists: no empty names, no doubles, renaming itself is fine', () => {
	const list = ['Stadt', 'Land', 'Fluss'];
	assert.equal(categoryProblem('Tier', list), null);
	assert.match(categoryProblem('  ', list) ?? '', /Namen/);
	assert.match(categoryProblem('???', list) ?? '', /Namen/);
	assert.match(categoryProblem(' stadt', list) ?? '', /gibt es schon/);
	assert.equal(categoryProblem('STADT', list, 0), null);
	assert.match(categoryProblem('x'.repeat(29), list) ?? '', /Höchstens/);
});

test('moving categories stays inside the list', () => {
	assert.deepEqual(moved(['a', 'b', 'c'], 1, -1), ['b', 'a', 'c']);
	assert.deepEqual(moved(['a', 'b', 'c'], 1, 1), ['a', 'c', 'b']);
	assert.deepEqual(moved(['a', 'b', 'c'], 0, -1), ['a', 'b', 'c']);
	assert.deepEqual(moved(['a', 'b', 'c'], 2, 1), ['a', 'b', 'c']);
});

test('the letters in words', () => {
	assert.equal(letterHint({ letters: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ' }), 'Alle 26');
	assert.equal(letterHint({ letters: 'ABCDEFGHIJKLMNOPRSTUVWZ' }), 'Ohne Q, X, Y');
	assert.equal(letterHint({ letters: 'ABC' }), '3 von 26');
});

test('the clock rounds up', () => {
	assert.equal(clock(120_000), '2:00');
	assert.equal(clock(1), '0:01');
	assert.equal(clock(0), '0:00');
	assert.equal(clock(-5), '0:00');
});

test('who stayed stands on the podium, who left stands beside it', () => {
	const rows: FinalRow[] = [
		{ seat: 1, name: 'Anna', score: 30, rounds: [30], place: 1, tied: true, out: null },
		{ seat: 0, name: 'Ben', score: 30, rounds: [30], place: 1, tied: true, out: null },
		{ seat: 2, name: 'Cleo', score: 90, rounds: [90], place: null, tied: false, out: 'left' }
	];
	assert.deepEqual(placedResults(rows).map((r) => [r.id, r.place]), [['1', 1], ['0', 1]]);
	assert.deepEqual(leftEarly(rows).map((r) => r.name), ['Cleo']);
});
