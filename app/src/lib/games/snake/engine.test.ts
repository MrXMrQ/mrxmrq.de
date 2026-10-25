import assert from 'node:assert/strict';
import { test } from 'node:test';
import vectors from '../../../../api/fixtures/snake-vectors.json' with { type: 'json' };
import { decode, encode, Game, simulate, tickMs, xorshift } from './engine.ts';

test('the same games as the server (fixtures/snake-vectors.json)', () => {
	assert.ok(vectors.length > 3);
	for (const v of vectors) {
		assert.deepEqual(simulate(v.seed, decode(v.inputs), v.ticks), v.result, v.name);
	}
});

test('inputs survive encoding', () => {
	const inputs: [number, 'u' | 'd' | 'l' | 'r'][] = [[0, 'u'], [3, 'l'], [40, 'd'], [1300, 'r']];
	assert.deepEqual(decode(encode(inputs)), inputs);
	assert.equal(encode(inputs), '0u,3l,11d,z0r');
});

test('xorshift stays in 32 bits like Python', () => {
	assert.equal(xorshift(1), 270369);
	assert.equal(xorshift(0xffffffff), 253983);
});

test('turning back is ignored, walls end the game', () => {
	const game = new Game(5);
	game.step('l');
	assert.equal(game.direction, 'r');
	while (game.step()) {
		// straight on
	}
	assert.equal(game.alive, false);
	assert.equal(tickMs(0), 140);
});
