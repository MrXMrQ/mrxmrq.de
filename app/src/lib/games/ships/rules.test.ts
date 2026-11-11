import assert from 'node:assert/strict';
import { test } from 'node:test';
import { again, compare, describe } from './events.ts';
import {
	ABILITIES, area, CHARACTER_IDS, COMMANDERS, complete, coverage, fits, FLEET, heldCells, heldPlaced, holdAt, label, randomLayout,
	shipCells, TIERS, validLayout
} from './rules.ts';
import type { Layout } from './rules.ts';
import type { GameView, LogEvent } from './types.ts';

// the fleets of test_ships.py: rows from the left edge, columns from the top
const ROWS = [0, 20, 40, 60, 80].map((cell) => ({ cell, dir: 'h' as const }));

test('cells have the labels of the board', () => {
	assert.equal(label(0), 'A1');
	assert.equal(label(9), 'J1');
	assert.equal(label(99), 'J10');
	assert.equal(label(34), 'E4');
});

test('ships stay on the sea and never overlap, touching is fine', () => {
	assert.deepEqual(shipCells(0, 'h', 5), [0, 1, 2, 3, 4]);
	assert.deepEqual(shipCells(9, 'v', 5), [9, 19, 29, 39, 49]);
	assert.equal(shipCells(6, 'h', 5), null);
	assert.equal(shipCells(70, 'v', 4), null);
	assert.equal(shipCells(100, 'h', 2), null);
	assert.ok(complete(ROWS));
	const touching: Layout = [0, 10, 20, 30, 40].map((cell) => ({ cell, dir: 'h' as const }));
	assert.ok(complete(touching));
	const layout: Layout = [ROWS[0], null, null, null, null];
	assert.equal(fits(layout, 1, 2, 'v'), false); // on the carrier
	assert.equal(fits(layout, 1, 10, 'h'), true);
	assert.equal(fits(layout, 0, 2, 'h'), true); // the ship itself doesn't block its new place
	assert.equal(complete(layout), false);
});

test('a ship in hand turns around the part it is held by', () => {
	// held by its last part at E5 (cell 44): right, down, left, up
	assert.deepEqual(heldCells(44, 0, 3, 2), [42, 43, 44]);
	assert.deepEqual(heldCells(44, 1, 3, 2), [24, 34, 44]);
	assert.deepEqual(heldCells(44, 2, 3, 2), [46, 45, 44]);
	assert.deepEqual(heldCells(44, 3, 3, 2), [64, 54, 44]);
	assert.deepEqual(heldPlaced(44, 2, 3, 2), { cell: 44, dir: 'h' });
	assert.deepEqual(heldPlaced(44, 3, 3, 2), { cell: 44, dir: 'v' });
	assert.deepEqual(heldPlaced(44, 1, 3, 0), { cell: 44, dir: 'v' });
	// parts off the sea, also across the row ends
	assert.deepEqual(heldCells(1, 2, 3, 0), [1, 0, null]);
	assert.equal(heldPlaced(9, 0, 2, 0), null);
	assert.equal(heldPlaced(95, 1, 2, 0), null);
	// picked up where it was clicked, lying as before
	assert.deepEqual(holdAt({ cell: 20, dir: 'h' }, 5, 23), { heading: 0, grab: 3 });
	assert.deepEqual(holdAt({ cell: 20, dir: 'v' }, 4, 40), { heading: 1, grab: 2 });
	for (const heading of [0, 1, 2, 3] as const) {
		const placed = heldPlaced(55, heading, 4, 1)!;
		const { grab } = holdAt(placed, 4, 55);
		assert.deepEqual(heldCells(55, (placed.dir === 'h' ? 0 : 1), 4, grab).sort(), heldCells(55, heading, 4, 1).sort());
	}
});

test('a random fleet is always complete', () => {
	let seed = 7;
	const random = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
	for (let i = 0; i < 50; i++) assert.ok(complete(randomLayout(random)));
});

test('stored fleets are only taken when valid', () => {
	assert.deepEqual(validLayout(ROWS), ROWS);
	assert.equal(validLayout(ROWS.slice(0, 4)), null);
	assert.equal(validLayout([{ cell: 6, dir: 'h' }, ...ROWS.slice(1)]), null);
	assert.equal(validLayout('nonsense'), null);
});

test('areas are clipped at the edge of the sea (as on the server)', () => {
	assert.deepEqual(area('cross', 44), [34, 43, 44, 45, 54]);
	assert.deepEqual(area('cross', 0), [0, 1, 10]);
	assert.deepEqual(area('square3', 99), [88, 89, 98, 99]);
	assert.equal(area('square3', 55).length, 9);
	assert.equal(area('square5', 55).length, 25);
	assert.equal(area('square5', 0).length, 9);
});

test('lines and bearings cover what the server covers', () => {
	assert.deepEqual(coverage(ABILITIES.salvo, { cell: 12, dir: 'h' }), [12, 13, 14, 15]);
	assert.deepEqual(coverage(ABILITIES.salvo, { cell: 18, dir: 'h' }), [18, 19]);
	assert.deepEqual(coverage(ABILITIES.salvo, { cell: 72, dir: 'v' }), [72, 82, 92]);
	assert.deepEqual(coverage(ABILITIES.bearing, { cell: 34, dir: 'h' }), [30, 31, 32, 33, 34, 35, 36, 37, 38, 39]);
	assert.equal(coverage(ABILITIES.bearing, { cell: 34, dir: 'v' })[1], 14);
	assert.equal(coverage(ABILITIES.crossbearing, { cell: 34 }).length, 19);
	assert.equal(coverage(ABILITIES.chart, {}).length, 100);
	assert.deepEqual(coverage(ABILITIES.double, { cells: [5, 7] }), [5, 7]);
	assert.deepEqual(coverage(ABILITIES.barrage, {}), []);
});

test('three commanders, each with a light, mid and ultimate ability for 2, 4 and 8', () => {
	assert.equal(CHARACTER_IDS.length, 3);
	for (const id of CHARACTER_IDS) {
		const c = COMMANDERS[id];
		assert.deepEqual(c.abilities.map((a) => [a.tier, a.cost]), [['light', 2], ['mid', 4], ['ultimate', 8]]);
		assert.ok(c.abilities.every((a) => a.character === id && a.name && a.short && a.rule));
	}
	assert.equal(Object.keys(ABILITIES).length, 9);
	assert.equal(TIERS.ultimate.cost, 8);
	assert.equal(FLEET.reduce((n, s) => n + s.size, 0), 17);
});

function view(patch: Partial<GameView> = {}): GameView {
	return {
		id: 'G1', mode: 'tactics', stake: 0, status: 'active', reason: null, you: 0, host: 0, turn: 0, version: 0, turns: 0,
		players: [
			{ seat: 0, name: 'Anna', guest: false, connected: true, out: null, place: null, character: 'scout', energy: 0, shots: 0, hits: 0, abilities: 0, fleet: [] },
			{ seat: 1, name: 'Ben', guest: true, connected: true, out: null, place: null, character: 'gunner', energy: 0, shots: 0, hits: 0, abilities: 0, fleet: [] }
		],
		own: { ships: [], hits: [], misses: [], scanned: [], charted: false },
		sea: { hits: [], misses: [], sunk: [], seenShips: [], seenWater: [], chart: null, ships: null },
		used: {}, turnLeft: null, grace: null, log: [], rematch: null,
		...patch
	};
}

test('log lines say what happened', () => {
	const v = view();
	const shot: LogEvent = { seat: 0, kind: 'shot', turn: 1, cells: [9], hits: [9], sunk: ['destroyer'] };
	assert.equal(describe(shot, v), 'Du schießt auf J1: Treffer! Zerstörer versenkt!');
	assert.equal(describe({ ...shot, seat: 1, hits: [], sunk: [] }, v), 'Ben schießt auf J1: Wasser.');
	const scan: LogEvent = { seat: 0, kind: 'ability', ability: 'spyglass', turn: 2, cells: [9, 18, 19, 29], found: [9, 19] };
	assert.equal(describe(scan, v), 'Du setzt Fernglas ein: 2 Schiffsteile gesichtet (J1, J2).');
	assert.equal(describe({ ...scan, seat: 1 }, v), 'Ben setzt Fernglas ein: 2 Schiffsteile gesichtet.');
	assert.equal(describe({ seat: 1, kind: 'ability', ability: 'barrage', turn: 3, hits: [] }, v), 'Ben setzt Sperrfeuer ein: nur Wasser.');
	assert.equal(describe({ seat: 1, kind: 'out', out: 'left', turn: 3 }, v), 'Ben hat aufgegeben.');
	assert.equal(describe({ ...shot, again: true }, v), 'Du schießt auf J1: Treffer! Zerstörer versenkt! Noch ein Zug.');
});

test('what changed between two states: fresh cells, sounds, energy, the own turn', () => {
	const first = view({ turn: 1 });
	assert.deepEqual(compare(null, view()).start, true);
	assert.equal(compare(null, view()).yourTurn, true);
	assert.equal(compare(null, view({ turns: 4 })).start, false); // a reload in the middle
	const theirShot: LogEvent = { seat: 1, kind: 'shot', turn: 1, cells: [5], hits: [5], energy: 3 };
	const changes = compare(first, view({ turn: 0, turns: 1, version: 1, log: [theirShot] }));
	assert.deepEqual([changes.own, changes.sea, changes.sounds, changes.energy, changes.yourTurn], [[5], [], ['fire', 'hit'], 0, true]);
	const scan: LogEvent = { seat: 0, kind: 'ability', ability: 'sector', turn: 2, cells: [1, 2, 3], found: [], energy: 1 };
	const after = compare(view({ turns: 1, log: [theirShot] }), view({ turn: 1, turns: 2, log: [theirShot, scan] }));
	assert.deepEqual([after.sea, after.sounds, after.energy, after.yourTurn], [[1, 2, 3], ['scan', 'energy'], 1, false]);
	const end = compare(view({ turns: 2 }), view({ turns: 2, status: 'finished', turn: null, log: [{ seat: 1, kind: 'out', out: 'left', turn: 2 }] }));
	assert.equal(end.end, true);
});

test('a hit keeps the turn: the own screen says so, an older hit or the other seat does not count', () => {
	const hit = { seat: 0, kind: 'shot' as const, turn: 4, cells: [9], hits: [9], again: true };
	const miss = { seat: 1, kind: 'shot' as const, turn: 5, cells: [50], hits: [] };
	assert.ok(again({ you: 0, turn: 0, log: [hit] }));
	assert.ok(!again({ you: 1, turn: 0, log: [hit] }));
	assert.ok(!again({ you: 0, turn: 0, log: [hit, miss] }));
	assert.ok(!again({ you: 0, turn: 0, log: [] }));
});

test('energy per shot: each new action counts once, a repeated state adds nothing', () => {
	const hit: LogEvent = { seat: 0, kind: 'shot', turn: 1, cells: [9], hits: [9], again: true, energy: 1 };
	const hit2: LogEvent = { seat: 0, kind: 'shot', turn: 2, cells: [19], hits: [19], again: true, energy: 1 };
	const miss: LogEvent = { seat: 0, kind: 'shot', turn: 3, cells: [50], hits: [], energy: 1 };
	const one = view({ turns: 1, version: 1, log: [hit] });
	const three = view({ turn: 1, turns: 3, version: 3, log: [hit, hit2, miss] });
	assert.equal(compare(view(), one).energy, 1); // the hit: +1 at once
	assert.equal(compare(one, three).energy, 2); // the next two shots: +2, the turn change nothing
	assert.equal(compare(view(), three).energy, 3); // two hits and a miss: +3
	assert.equal(compare(three, three).energy, 0); // the same state again (a reconnect): nothing
});
