import assert from 'node:assert/strict';
import { test } from 'node:test';
import { codeFrom, countStates, displayUrl, fillDays, filterLinks, fromLocalInput, toLocalInput, type Link } from './logic.ts';

function link(patch: Partial<Link>): Link {
	return {
		id: 1, code: 'abc2345', path: '/s/abc2345', target: 'https://example.com/', custom: false, state: 'active',
		enabled: true, blocked: false, expiresAt: null, createdAt: '2026-10-01T10:00:00Z', updatedAt: '2026-10-01T10:00:00Z',
		clicks: 0, bots: 0, lastClickAt: null,
		...patch
	};
}

const LINKS = [
	link({ id: 1, code: 'Discord', target: 'https://discord.gg/abcdef', clicks: 5, lastClickAt: '2026-10-20T10:00:00Z' }),
	link({ id: 2, code: 'k7qh2mn', target: 'https://www.youtube.com/watch?v=xyz', clicks: 40, state: 'disabled' }),
	link({ id: 3, code: 'flyer', target: 'https://example.org/sommerfest', state: 'expired', lastClickAt: '2026-10-25T08:00:00Z' })
];

test('search looks at code and destination, without case and without https://', () => {
	assert.deepEqual(filterLinks(LINKS, 'discord', 'all').map((l) => l.id), [1]);
	assert.deepEqual(filterLinks(LINKS, 'https://www.YOUTUBE', 'all').map((l) => l.id), [2]);
	assert.deepEqual(filterLinks(LINKS, 'FLY', 'all').map((l) => l.id), [3]);
	assert.deepEqual(filterLinks(LINKS, '  ', 'all').map((l) => l.id), [1, 2, 3]);
	assert.deepEqual(filterLinks(LINKS, 'nichts', 'all'), []);
});

test('filter by state and sort by clicks or the latest click', () => {
	assert.deepEqual(filterLinks(LINKS, '', 'expired').map((l) => l.id), [3]);
	assert.deepEqual(filterLinks(LINKS, '', 'all', 'clicks').map((l) => l.id), [2, 1, 3]);
	assert.deepEqual(filterLinks(LINKS, '', 'all', 'recent').map((l) => l.id), [3, 1, 2]);
	assert.deepEqual(countStates(LINKS), { all: 3, active: 1, disabled: 1, expired: 1, blocked: 0 });
});

test('destinations read well but keep look-alike domains visible', () => {
	assert.equal(displayUrl('https://example.com/'), 'example.com');
	assert.equal(displayUrl('https://example.com/a/'), 'example.com/a/');
	assert.equal(displayUrl('http://example.com/'), 'http://example.com/');
	assert.equal(displayUrl('https://example.com/stra%C3%9Fe?q=%C3%A4'), 'example.com/straße?q=ä');
	assert.equal(displayUrl('https://xn--pple-43d.com/'), 'xn--pple-43d.com');
	assert.equal(displayUrl('https://example.com/%E0%A4%A'), 'example.com/%E0%A4%A');
});

test('every day of the span, 0 where nobody clicked, also across a month', () => {
	const days = fillDays('2026-10-30', '2026-11-02', [{ day: '2026-10-31', clicks: 3 }]);
	assert.deepEqual(days, [
		{ day: '2026-10-30', clicks: 0 },
		{ day: '2026-10-31', clicks: 3 },
		{ day: '2026-11-01', clicks: 0 },
		{ day: '2026-11-02', clicks: 0 }
	]);
	assert.equal(fillDays('2026-10-01', '2026-10-30', []).length, 30);
});

test('codes from what people paste', () => {
	assert.equal(codeFrom('abc2345'), 'abc2345');
	assert.equal(codeFrom(' https://mrxmrq.de/s/Discord/ '), 'Discord');
	assert.equal(codeFrom('mrxmrq.de/s/my_link-1?x=1'), 'my_link-1');
	assert.equal(codeFrom('https://example.com/a b'), '');
	assert.equal(codeFrom(''), '');
});

test('datetime-local values round-trip at minute precision', () => {
	const iso = '2026-12-24T17:30:00.000Z';
	assert.equal(fromLocalInput(toLocalInput(iso)), iso);
	assert.equal(fromLocalInput(''), null);
	assert.equal(fromLocalInput('kein datum'), null);
});
