import assert from 'node:assert/strict';
import { test } from 'node:test';
import { letterStates } from './logic.ts';

test('a letter keeps its best mark', () => {
	const states = letterStates(['crane', 'cloud'], ['bybbg', 'gbbbb']);
	assert.equal(states.c, 'g'); // grey first, green later
	assert.equal(states.r, 'y');
	assert.equal(states.e, 'g');
	assert.equal(states.l, 'b');
	assert.equal(states.z, undefined);
});

test('repeated letters: green wins over grey in the same word', () => {
	const states = letterStates(['lllll'], ['bbggb']);
	assert.equal(states.l, 'g');
});
