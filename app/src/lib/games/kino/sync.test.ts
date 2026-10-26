import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Clock, expectedPosition, needsSeek, SEEK_COOLDOWN_MS, syncText, timeText } from './sync.ts';
import type { Playback } from './types.ts';

const video = { provider: 'youtube' as const, id: 'dQw4w9WgXcQ', title: null, duration: null };

function pb(patch: Partial<Playback>): Playback {
	return { video, playing: false, position: 0, updated: 1000, version: 1, server: 1000, ...patch };
}

test('the clock trusts the sample with the shortest round trip', () => {
	const clock = new Clock();
	clock.guess(10_000, 9_000);
	assert.equal(clock.offset, 1000);
	clock.sample(0, 400, 1_200); // slow: server in the middle would be 200 → offset 1000
	clock.sample(1000, 1020, 2_005); // fast: offset 995
	clock.sample(2000, 2600, 3_300); // slow again: ignored
	assert.equal(clock.offset, 995);
	assert.equal(clock.now(5000), 5995);
	clock.sample(10, 5, 0); // impossible round trip: ignored
	assert.equal(clock.offset, 995);
});

test('a playing video moves on with the clock, a paused one stays', () => {
	assert.equal(expectedPosition(pb({ position: 10 }), 61_000), 10);
	assert.equal(expectedPosition(pb({ playing: true, position: 10 }), 3_500), 12.5);
	assert.equal(expectedPosition(pb({ playing: true, position: 10, video: { ...video, duration: 11 } }), 9_000), 11);
	assert.equal(expectedPosition(pb({ playing: true, position: 0, updated: 5000 }), 4000), 0); // clocks a bit apart
});

test('players are moved only when far off, not while buffering, not right after a seek', () => {
	const base = { expected: 100, playing: true, buffering: false, sinceSeek: 10_000 };
	const small = needsSeek({ ...base, actual: 100.6 });
	assert.equal(small.seek, false);
	assert.ok(Math.abs(small.drift - 0.6) < 1e-9);
	assert.equal(needsSeek({ ...base, actual: 98.5 }).seek, true);
	assert.equal(needsSeek({ ...base, actual: 98.5, buffering: true }).seek, false);
	assert.equal(needsSeek({ ...base, actual: 98.5, sinceSeek: SEEK_COOLDOWN_MS - 1 }).seek, false);
	assert.equal(needsSeek({ ...base, actual: 100.5, playing: false }).seek, true); // paused: tighter
});

test('times and sync labels', () => {
	assert.equal(timeText(0), '0:00');
	assert.equal(timeText(83.9), '1:23');
	assert.equal(timeText(3723), '1:02:03');
	assert.equal(syncText('playing', 0.4, true).text, 'synchron');
	assert.equal(syncText('playing', -3.2, true).text, '−3.2 s');
	assert.equal(syncText('playing', 0, false).text, 'getrennt');
	assert.equal(syncText('error', null, true).tone, 'redstone');
});
