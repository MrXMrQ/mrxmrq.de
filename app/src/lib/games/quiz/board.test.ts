import assert from 'node:assert/strict';
import { test } from 'node:test';
import { check, template } from './board.ts';

test('the template is a valid board of 2 × 6 × 4', () => {
	const result = check(JSON.parse(template()));
	assert.deepEqual(result.problems, []);
	assert.deepEqual(result.rounds.map((r) => r.length), [6, 6]);
	assert.ok(result.rounds.flat().every((c) => c.questions === 4));
});

test('the format of the original repo (one round, 5 questions, images) works', () => {
	const result = check({
		board_name: 'Alt',
		categories: [
			{ name: 'A', questions: Array.from({ length: 5 }, (_, i) => ({ id: `q${i}`, value: 100 * i, type: 'text', text: 'T', answer: 'A' })) },
			{ name: 'B', questions: [
				{ type: 'image', text: 'T', answer: 'A', image_main: '/images/example/bird.png' },
				{ type: 'mix', text: 'T', answer: 'A', image_main: 'x.png', hints: ['/a/lion.png', 'bird.png'] },
				{ type: 'text', text: 'T', answer: 'A' }
			] }
		]
	});
	assert.deepEqual(result.problems, []);
	assert.equal(result.rounds.length, 1);
	assert.deepEqual(result.images.sort(), ['bird.png', 'lion.png', 'x.png']);
});

test('problems are named', () => {
	assert.ok(check([]).problems.length);
	assert.match(check({ categories: [{ name: 'A', questions: [] }] }).problems[0], /2 bis 6 Kategorien/);
	const bad = JSON.parse(template());
	delete bad.rounds[0].categories[0].questions[1].answer;
	bad.rounds[1].categories[2].questions[0].type = 'video';
	const problems = check(bad).problems;
	assert.equal(problems.length, 2);
	assert.match(problems[0], /Antwort fehlt/);
});
