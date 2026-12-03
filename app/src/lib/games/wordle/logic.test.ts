import assert from 'node:assert/strict';
import { test } from 'node:test';
import { isLetter, KEY_ROWS, letterStates } from './logic.ts';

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

test('German has the umlauts, English does not', () => {
	assert.equal(isLetter('ä', 'de'), true);
	assert.equal(isLetter('a\u0308', 'de'), true); // a + combining diaeresis, as some keyboards send it
	assert.equal(isLetter('ä', 'en'), false);
	assert.equal(isLetter('ß', 'de'), false);
	assert.equal(isLetter('Enter', 'de'), false);
	for (const lang of ['en', 'de'] as const) {
		const keys = KEY_ROWS[lang].join('');
		assert.equal(new Set(keys).size, keys.length);
		assert.ok([...keys].every((k) => isLetter(k, lang)));
	}
	assert.equal(KEY_ROWS.de.join('').length, 29);
});
