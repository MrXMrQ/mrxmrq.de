import assert from 'node:assert/strict';
import { test } from 'node:test';
import { CRITICAL, deflection, imagesOf, lensMap, NO_RING, trace } from './blackhole.ts';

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

test('a star of the sky shows up at the pixels that look at it, on both sides of the hole', () => {
	const lens = lensMap(options);
	const { W, cx, cy } = { ...options };
	let near = 0;
	let bent = 0;
	for (const [x, y] of [[40, 30], [280, 150], [100, 20], [160, 170], [127, 60], [196, 118], [122, 90]]) {
		const i = y * W + x;
		if (lens.shadow[i]) continue;
		const vx = lens.skyX[i] - cx;
		const vy = lens.skyY[i] - cy;
		const d = Math.hypot(vx, vy);
		const images = imagesOf(lens.images, d);
		const here = Math.hypot(x + 0.5 - cx, y + 0.5 - cy);
		// the pixel sees the sky on its own side, or, inside the ring of images, across the hole
		const across = (x + 0.5 - cx) * vx + (y + 0.5 - cy) * vy < 0;
		assert.ok(Math.abs((across ? images.bent : images.near) - here) < 2.5, `(${x}, ${y})`);
		if (across) bent++;
		else near++;
	}
	assert.ok(near > 0 && bent > 0);
});

test('the images of a star move without jumps', () => {
	const lens = lensMap(options);
	let last = imagesOf(lens.images, 0.5);
	for (let d = 0.6; d < 300; d += 0.1) {
		const now = imagesOf(lens.images, d);
		assert.ok(now.near >= last.near && Math.abs(now.near - last.near) < 0.5);
		assert.ok(Math.abs(now.bent - last.bent) < 0.5);
		last = now;
	}
});
