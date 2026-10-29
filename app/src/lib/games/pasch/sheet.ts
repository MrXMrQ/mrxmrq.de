/**
 * Texts of the Pixel-Pasch score sheet and what changed between two states of a game (for the dice
 * animation and the sounds). No rules here: the server sends every point and every allowed box.
 */

import type { Box, GameView, OutReason } from './types';
import { i18n, texts } from '../../i18n.ts';

export const UPPER: Box[] = ['ones', 'twos', 'threes', 'fours', 'fives', 'sixes'];
export const LOWER: Box[] = ['three_kind', 'four_kind', 'full_house', 'small_straight', 'large_straight', 'five_kind', 'chance'];
export const BOX_COUNT = UPPER.length + LOWER.length;

/** names and, for the lower section, what counts (the upper boxes say it themselves) */
const box = (name: [string, string], hint: [string, string] = ['', '']) => texts({ name, hint });

export const BOXES: Record<Box, { name: string; hint: string }> = {
	ones: box(['Einser', 'Ones']),
	twos: box(['Zweier', 'Twos']),
	threes: box(['Dreier', 'Threes']),
	fours: box(['Vierer', 'Fours']),
	fives: box(['Fünfer', 'Fives']),
	sixes: box(['Sechser', 'Sixes']),
	three_kind: box(['Dreierpasch', 'Three of a kind'], ['3 gleiche · Summe', '3 the same · sum']),
	four_kind: box(['Viererpasch', 'Four of a kind'], ['4 gleiche · Summe', '4 the same · sum']),
	full_house: box(['Full House', 'Full house'], ['3 + 2 gleiche · 25', '3 + 2 the same · 25']),
	small_straight: box(['Kleine Straße', 'Small straight'], ['4 in Folge · 30', '4 in a row · 30']),
	large_straight: box(['Große Straße', 'Large straight'], ['5 in Folge · 40', '5 in a row · 40']),
	five_kind: box(['Fünferpasch', 'Five of a kind'], ['5 gleiche · 50', '5 the same · 50']),
	chance: box(['Chance', 'Chance'], ['Summe', 'sum'])
};

export const OUT_TEXT: Record<OutReason, string> = texts({
	left: ['hat das Spiel verlassen', 'left the game'],
	removed: ['wurde vom Host herausgenommen', 'was removed by the host'],
	abandoned: ['war zu lange nicht verbunden', 'was disconnected for too long'],
	timeout: ['hat die Zugzeit überschritten', 'ran out of turn time']
});

/** the same, said to the player */
export const OUT_TEXT_YOU: Record<OutReason, string> = texts({
	left: ['hast das Spiel verlassen', 'left the game'],
	removed: ['wurdest vom Host herausgenommen', 'were removed by the host'],
	abandoned: ['warst zu lange nicht verbunden', 'were disconnected for too long'],
	timeout: ['hast die Zugzeit überschritten', 'ran out of turn time']
});

export const UPPER_BONUS_AT = 63;

/** Pip positions on a 3 × 3 grid (row by row) for each face. */
export const PIPS: Record<number, number[]> = {
	0: [],
	1: [4],
	2: [2, 6],
	3: [2, 4, 6],
	4: [0, 2, 6, 8],
	5: [0, 2, 4, 6, 8],
	6: [0, 2, 3, 5, 6, 8]
};

export const faceName = (n: number) =>
	[
		['', ''],
		['eins', 'one'],
		['zwei', 'two'],
		['drei', 'three'],
		['vier', 'four'],
		['fünf', 'five'],
		['sechs', 'six']
	][n]?.[i18n.lang === 'en' ? 1 : 0] ?? String(n);

export type Change = 'start' | 'roll' | 'score' | 'fiveKind' | 'yourTurn' | 'out' | 'tiebreak' | 'end';

/**
 * What happened between two states (`prev` null: the first one): `thrown` are the dice that were
 * rolled just now (to animate them), `changes` the events to play a sound for.
 */
export function compare(prev: GameView | null, next: GameView): { thrown: number[]; changes: Change[] } {
	const changes: Change[] = [];
	let thrown: number[] = [];
	if (!prev) {
		if (next.status === 'active' && next.version === 0) changes.push('start');
		return { thrown, changes };
	}
	if (next.version <= prev.version && next.status === prev.status) return { thrown, changes };
	const sameTurn = next.turn === prev.turn && next.phase === prev.phase;
	if (next.phase === 'play' && sameTurn && next.rolls === prev.rolls + 1) {
		thrown = next.held.flatMap((held, i) => (held ? [] : [i]));
		changes.push('roll');
		// five of a kind is celebrated the moment it lies on the table, not when it is entered
		if (isFiveKind(next.dice)) changes.push('fiveKind');
	}
	const last = next.last;
	if (last && next.version > prev.version && JSON.stringify(last) !== JSON.stringify(prev.last)) {
		if (last.out) changes.push('out');
		else if (last.tiebreak !== undefined) {
			thrown = [0, 1, 2, 3, 4];
			changes.push('tiebreak');
			if (last.dice && isFiveKind(last.dice)) changes.push('fiveKind');
		} else if (last.box) {
			changes.push('score');
		}
	}
	if (prev.status === 'active' && next.status !== 'active') changes.push('end');
	else if (next.status === 'active' && next.you !== null && next.turn === next.you && (prev.turn !== next.you || prev.phase !== next.phase)) {
		changes.push('yourTurn');
	}
	return { thrown, changes };
}

/** Five dice showing the same face (0 is a die not rolled yet). */
export const isFiveKind = (dice: number[]) => dice.length === 5 && dice[0] > 0 && dice.every((d) => d === dice[0]);

/** "1. Platz" style text of a place, shared places included. */
export const placeText = (place: number | null) => (place ? `${place}. Platz` : '–');
