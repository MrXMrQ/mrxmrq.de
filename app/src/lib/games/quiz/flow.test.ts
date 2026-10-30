import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buzzerLabel, buzzerStatus, clock, exclusive, modeLabel, podiumEntrants, secondsLeft, statusLine, timerControls, winnerLine } from './flow.ts';
import type { QuizPlayer, QuizQuestion, QuizResult, QuizTimer } from './types.ts';

const players: QuizPlayer[] = ['Anna', 'Ben', 'Cleo'].map((name, i) => ({
	id: `p${i}`,
	name,
	guest: true,
	score: 0,
	connected: true,
	camera: false, watching: false,
	rounds: [0]
}));

const question = (extra: Partial<QuizQuestion> = {}): QuizQuestion => ({
	cat: 0,
	q: 0,
	category: 'K',
	value: 100,
	type: 'text',
	picker: 'p0',
	mode: 'picker',
	revealed: false,
	armed: false,
	answering: null,
	locked: [],
	solved: false,
	timer: null,
	text: null,
	image: null,
	hints: [],
	hintsShown: 0,
	hintsTotal: 0,
	answer: null,
	...extra
});

const timer = (extra: Partial<QuizTimer> = {}): QuizTimer => ({
	id: 1,
	kind: 'buzzer',
	player: 'p1',
	seconds: 10,
	status: 'running',
	remaining: 10000,
	...extra
});

const result = (name: string, score: number, place: number, tied = false): QuizResult => ({ id: name, name, score, rounds: [score], place, tied });

test('everyone sees who may answer', () => {
	assert.equal(modeLabel(question(), players), 'Anna antwortet zuerst');
	const first = question({ revealed: true, answering: 'p0' });
	assert.ok(exclusive(first));
	assert.equal(modeLabel(first, players), 'Antwortrecht: Anna');
	assert.equal(modeLabel(question({ mode: 'open' }), players), 'Buzzer für alle');
	// the picker answers (only the host can open the buzzer for the others), the others wait
	assert.equal(statusLine(first, players, 'p0', false).text, 'Du bist zuerst dran: sag deine Antwort an!');
	assert.equal(statusLine(first, players, 'p1', false).text, 'Anna ist zuerst dran …');
	assert.equal(buzzerLabel(first, players, 'p1'), 'Anna ist zuerst dran');
	assert.equal(buzzerLabel(first, players, 'p0'), 'Du antwortest!');
});

test('the buzzer for all, a buzz, the time and the solution', () => {
	const open = question({ revealed: true, mode: 'open', armed: true });
	assert.deepEqual(statusLine(open, players, 'p1', false), { text: 'Buzzer frei!', hot: true });
	assert.equal(buzzerLabel(open, players, 'p1'), 'oder Leertaste');
	assert.equal(buzzerLabel({ ...open, locked: ['p1'], armed: true }, players, 'p1'), 'Für diese Frage gesperrt');
	const buzzed = question({ revealed: true, mode: 'open', answering: 'p2' });
	assert.ok(!exclusive(buzzed));
	assert.equal(statusLine(buzzed, players, 'p1', false).text, 'Cleo antwortet …');
	// Cleo's time ran out: she still answers, nothing else changed
	const late = { ...buzzed, timer: timer({ player: 'p2', status: 'expired', remaining: 0 }) };
	assert.equal(statusLine(late, players, 'p1', false).text, 'Cleo antwortet …');
	assert.equal(buzzerLabel(late, players, 'p1'), 'Noch nicht');
	const nobody = question({ revealed: true, mode: 'open', locked: ['p0', 'p1', 'p2'] });
	assert.match(statusLine(nobody, players, 'host', true).text, /Frage schließen/);
	assert.equal(statusLine(question({ revealed: true, solved: true }), players, 'p1', false).text, 'Frage geschlossen: die Lösung.');
});

test('ties stand together on the podium, without a made-up place', () => {
	const results = [result('Ben', 500, 1, true), result('Cleo', 500, 1, true), result('Anna', 300, 3), result('Dora', 100, 4)];
	assert.deepEqual(
		podiumEntrants(results).map((e) => [e.name, e.place]),
		[['Ben', 1], ['Cleo', 1], ['Anna', 3]]
	);
	assert.equal(winnerLine(results), 'Ben & Cleo gewinnen!');
	assert.equal(winnerLine([result('Anna', 1, 1)]), 'Anna gewinnt!');
	assert.equal(podiumEntrants([result('Anna', 1, 1)])[0].detail, '1 Punkt');
	assert.equal(winnerLine([]), 'Spiel vorbei');
	assert.deepEqual(podiumEntrants([result('Anna', 0, 1), result('Ben', -50, 2)]).map((e) => e.detail), ['0 Punkte', '-50 Punkte']);
});

test('the countdown shows whole seconds, rounded up', () => {
	assert.deepEqual([10000, 9001, 1000, 1, 0, -40].map(secondsLeft), [10, 10, 1, 1, 0, 0]);
});

test('the countdown reads like a stopwatch', () => {
	assert.deepEqual([120000, 59001, 10000, 1, 0].map(clock), ['02:00', '01:00', '00:10', '00:01', '00:00']);
});

test('the host only gets the countdown buttons that fit', () => {
	const on = (t: QuizTimer | null) => Object.entries(timerControls(t)).filter(([k, v]) => k !== 'startLabel' && v).map(([k]) => k);
	assert.deepEqual(on(null), []);
	assert.deepEqual(on(timer()), ['pause', 'reset', 'cancel']);
	assert.deepEqual(on(timer({ status: 'paused', remaining: 4000 })), ['start', 'reset', 'cancel']);
	assert.equal(timerControls(timer({ status: 'paused', remaining: 4000 })).startLabel, 'Fortsetzen');
	assert.deepEqual(on(timer({ status: 'paused' })), ['start', 'cancel']); // reset already: full time
	assert.deepEqual(on(timer({ status: 'expired', remaining: 0 })), ['reset', 'cancel']); // start only after a reset
	assert.deepEqual(on(timer({ status: 'ready' })), ['start', 'cancel']);
	assert.deepEqual(on(timer({ status: 'cancelled', remaining: 0 })), ['start', 'reset']);
	assert.equal(timerControls(timer({ status: 'cancelled' })).startLabel, 'Starten');
});

test('the host sees who may press the buzzer', () => {
	const state = (q: QuizQuestion) => buzzerStatus(q, players);
	assert.equal(state(question()).state, 'locked');
	assert.deepEqual(state(question({ revealed: true, answering: 'p0' })), { state: 'locked', text: 'Gesperrt: Anna antwortet zuerst' });
	assert.deepEqual(state(question({ revealed: true, mode: 'open', armed: true, locked: ['p0'] })), {
		state: 'open',
		text: 'Frei für alle (2 dürfen noch)'
	});
	assert.deepEqual(state(question({ revealed: true, mode: 'open', answering: 'p1' })), { state: 'claimed', text: 'Ben hat gebuzzert' });
	assert.equal(state(question({ revealed: true, mode: 'open', locked: ['p0', 'p1', 'p2'] })).state, 'closed');
	assert.equal(state(question({ revealed: true, solved: true })).state, 'closed');
});
