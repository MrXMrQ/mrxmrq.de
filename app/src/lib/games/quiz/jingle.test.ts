import assert from 'node:assert/strict';
import { test } from 'node:test';
import { JINGLE, JINGLE_MS, JinglePlayback, LAST } from './jingle.ts';

/** A playback whose end the test decides. */
function sound() {
	let end!: () => void;
	let fail!: (err: Error) => void;
	const done = new Promise<void>((resolve, reject) => ((end = resolve), (fail = reject)));
	return { play: () => done, end, fail };
}

const tick = () => new Promise((r) => setTimeout(r, 0));

test('the jingle lasts as long as its last note; the server waits a little less (2 s)', () => {
	assert.equal(JINGLE_MS, 2100);
	assert.ok(JINGLE.every(([, d, at]) => at + d <= JINGLE[LAST][1] + JINGLE[LAST][2]));
	assert.ok(JINGLE_MS > 2000); // JINGLE_GAP in app/api/quizroutes.py
});

test('it plays until its sound ended, then it can play again at once, as often as wanted', async () => {
	const seen: boolean[] = [];
	const jingle = new JinglePlayback((p) => seen.push(p));
	for (let id = 1; id <= 3; id++) {
		const s = sound();
		assert.ok(jingle.start(id, s.play));
		assert.equal(jingle.playing, true);
		s.end();
		await tick();
		assert.equal(jingle.playing, false);
	}
	assert.deepEqual(seen, [true, false, true, false, true, false]);
});

test('the same event twice plays once', async () => {
	let plays = 0;
	const jingle = new JinglePlayback();
	const s = sound();
	const play = () => (plays++, s.play());
	assert.ok(jingle.start(4, play));
	assert.ok(!jingle.start(4, play));
	assert.ok(!jingle.start(3, play)); // an older one arriving late
	assert.equal(plays, 1);
});

test('a failed or cut-off playback does not stay "playing"', async () => {
	const jingle = new JinglePlayback();
	const broken = sound();
	jingle.start(1, broken.play);
	broken.fail(new Error('interrupted'));
	await tick();
	assert.equal(jingle.playing, false);
	jingle.start(2, () => {
		throw new Error('no audio');
	});
	await tick();
	assert.equal(jingle.playing, false);
});

test('the late end of an older playback does not end a newer one', async () => {
	const jingle = new JinglePlayback();
	const first = sound();
	const second = sound();
	jingle.start(1, first.play);
	jingle.start(2, second.play);
	first.end();
	await tick();
	assert.equal(jingle.playing, true); // the second still plays
	second.end();
	await tick();
	assert.equal(jingle.playing, false);
});
