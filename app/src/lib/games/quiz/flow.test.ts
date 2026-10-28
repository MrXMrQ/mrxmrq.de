import assert from 'node:assert/strict';
import { test } from 'node:test';
import { buzzerLabel, exclusive, modeLabel, podiumEntrants, secondsLeft, statusLine, winnerLine } from './flow.ts';
import type { QuizPlayer, QuizQuestion, QuizResult } from './types.ts';

const players: QuizPlayer[] = ['Anna', 'Ben', 'Cleo'].map((name, i) => ({
	id: `p${i}`,
	name,
	guest: true,
	score: 0,
	connected: true,
	camera: false,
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
	expired: false,
	countdown: null,
	text: null,
	image: null,
	hints: [],
	hintsShown: 0,
	hintsTotal: 0,
	answer: null,
	...extra
});

const result = (name: string, score: number, place: number, tied = false): QuizResult => ({ id: name, name, score, rounds: [score], place, tied });

test('everyone sees who may answer', () => {
	assert.equal(modeLabel(question(), players), 'Anna antwortet zuerst');
	const first = question({ revealed: true, answering: 'p0' });
	assert.ok(exclusive(first));
	assert.equal(modeLabel(first, players), 'Antwortrecht: Anna');
	assert.equal(modeLabel(question({ mode: 'open' }), players), 'Buzzer für alle');
	// the picker answers: they are asked to answer or pass it on, the others wait
	assert.match(statusLine(first, players, 'p0', false).text, /gib den Buzzer für alle frei/);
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
	assert.equal(statusLine(question({ revealed: true, mode: 'open', expired: true }), players, 'p1', false).text, 'Zeit um!');
	assert.equal(buzzerLabel(question({ revealed: true, mode: 'open', expired: true }), players, 'p1'), 'Zeit um');
	const nobody = question({ revealed: true, mode: 'open', locked: ['p0', 'p1', 'p2'] });
	assert.match(statusLine(nobody, players, 'host', true).text, /Lösung zeigen/);
	assert.equal(statusLine(question({ revealed: true, solved: true }), players, 'p1', false).text, 'Aufgelöst.');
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
