import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CRITICAL, deflection, lensMap, NO_RING, trace } from './blackhole.ts';
import { cheatCode, pumpkinDay, santaTime, wishTime } from './world.ts';

test('light closer than the critical distance falls in, further out it escapes', () => {
	assert.equal(trace(CRITICAL - 0.02).captured, true);
	assert.equal(trace(CRITICAL + 0.02).captured, false);
});

test('far from the hole light bends by 4M/b, like Einstein said', () => {
	const b = 500;
	assert.ok(Math.abs(deflection(trace(b)) - 4 / b) < 0.0005);
});

test('light close to the shadow is bent far more than a whole half turn', () => {
	assert.ok(deflection(trace(CRITICAL + 0.01)) > Math.PI);
});

const options = { W: 320, H: 180, cx: 160, cy: 90, M: 5, tilt: (83 * Math.PI) / 180, roll: 0, depth: 25 };

test('the shadow is round and as big as the critical distance', () => {
	const lens = lensMap(options);
	const shadowAt = (x: number, y: number) => lens.shadow[y * options.W + x];
	const radius = CRITICAL * options.M;
	assert.equal(shadowAt(Math.round(160 + radius + 2), 90), 0);
	assert.equal(shadowAt(160, Math.round(90 - radius - 2)), 0);
	assert.equal(shadowAt(160, Math.round(90 - radius + 3)), 1);
});

test('the far side of the disk is seen bent over the top of the shadow', () => {
	const lens = lensMap(options);
	const above = Math.round(CRITICAL * options.M + 7);
	assert.notEqual(lens.ringA[(90 - above) * options.W + 160], NO_RING);
});

test('the side of the disk turning towards the camera is brighter', () => {
	const lens = lensMap(options);
	const reach = 34;
	const at = (x: number) => lens.lightA[90 * options.W + x];
	assert.ok(at(160 - reach) > at(160 + reach) * 2);
});

test('far away from the hole the sky stays where it is, almost', () => {
	const lens = lensMap(options);
	assert.ok(Math.abs(lens.skyX[2 * options.W + 2] - 2) < 20);
});

test('the old cheat code, also with a stumble before it', () => {
	const code = ['ArrowUp', 'ArrowUp', 'ArrowDown', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'ArrowLeft', 'ArrowRight', 'b', 'a'];
	const cheat = cheatCode();
	assert.deepEqual(['x', 'ArrowUp', ...code].map(cheat).filter(Boolean).length, 1);
	assert.equal(code.slice(0, 9).map(cheat).some(Boolean), false);
	assert.equal(cheat('A'), true);
});

test('hidden in the calendar', () => {
	assert.equal(pumpkinDay(new Date(2026, 9, 31)), true);
	assert.equal(pumpkinDay(new Date(2026, 9, 30)), false);
	assert.equal(santaTime(new Date(2026, 11, 3)), true);
	assert.equal(wishTime(new Date(2026, 5, 5, 11, 11)), true);
	assert.equal(wishTime(new Date(2026, 5, 5, 23, 11)), true);
	assert.equal(wishTime(new Date(2026, 5, 5, 12, 11)), false);
});
