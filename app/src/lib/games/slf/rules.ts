/**
 * The game's rules as the screens need them: the same choices, checks and threshold as
 * app/api/slfrules.py. The server decides; these only say so before a click. Plain functions, so
 * node --test can check them.
 */

import { texts, tr } from '../../i18n.ts';
import type { FinalRow, GameView, Out, Rule, Settings, Status, StopRule, Template } from './types.ts';

export const ROUNDS = [3, 5, 10, 15] as const;
export const ROUND_TIMES = [60, 90, 120, 180, 240, 300] as const;
export const VOTE_TIMES = [60, 90, 120, 180, 300] as const;
export const APPROVALS = [50, 66, 75, 100] as const;
export const STOP_RULES = ['stop', 'all', 'timer'] as const;
export const CATEGORIES_MIN = 3;
export const CATEGORIES_MAX = 12;
export const CATEGORY_MAX = 28;
export const ANSWER_MAX = 60;
export const LETTERS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
export const HARD_LETTERS = 'QXY';
export const LETTERS_MIN = 3;

export const STOP_LABELS: Record<StopRule, string> = texts({
	stop: ['Stopp-Ruf', 'Call stop'],
	all: ['Alle geben ab', 'Everyone hands in'],
	timer: ['Nur die Uhr', 'Only the clock']
});

export const STOP_HELP: Record<StopRule, string> = texts({
	stop: [
		'Wer alle Felder gefüllt hat, ruft Stopp. Die anderen haben dann noch 3 Sekunden.',
		'Whoever has filled every field calls stop. The others then have 3 more seconds.'
	],
	all: ['Die Runde endet, sobald alle abgegeben haben, spätestens mit der Uhr.', 'The round ends once everyone has handed in, at the latest with the clock.'],
	timer: ['Alle schreiben, bis die Zeit um ist. Was dann im Feld steht, zählt.', 'Everyone writes until the time is up. What stands in the field then counts.']
});

export const STATUS_LABELS: Record<Status, string> = texts({
	unique: ['Gültig, einzigartig', 'Valid, unique'],
	duplicate: ['Gültig, doppelt', 'Valid, duplicate'],
	rejected: ['Zu wenig Stimmen', 'Not enough votes'],
	letter: ['Falscher Anfangsbuchstabe', 'Wrong first letter'],
	empty: ['Keine Antwort', 'No answer']
});

export const OUT_LABELS: Record<Out, string> = texts({
	gone: ['nicht mehr verbunden', 'no longer connected'],
	left: ['ausgestiegen', 'left'],
	removed: ['herausgenommen', 'removed']
});

/** ceil(voters × percent / 100) in whole numbers, at least 1: never rounded down. */
export const requiredVotes = (voters: number, percent: number) => Math.max(1, Math.ceil((voters * percent) / 100 - 1e-9));

/** Lower case and without accents, the German umlauts as ae, oe, ue, ß as ss. */
function plain(text: string): string {
	return text
		.normalize('NFC')
		.toLowerCase()
		.replace(/[äöü]/g, (c) => ({ ä: 'ae', ö: 'oe', ü: 'ue' })[c] ?? c)
		.replace(/ß/g, 'ss')
		.normalize('NFKD')
		.replace(/\p{M}/gu, '');
}

/** Two names are the same if this is (case, accents, spaces and punctuation don't matter). */
export const compareKey = (text: string) => plain(text).replace(/[^\p{L}\p{N}]/gu, '');

/** The first letter that counts: Ä counts as A, quotes and such before it don't count. */
export function firstLetter(text: string): string {
	const first = text.match(/[\p{L}\p{N}]/u)?.[0] ?? '';
	return first.normalize('NFKD').charAt(0).toUpperCase();
}

export function ruleOf(text: string, letter: string): Rule {
	if (!compareKey(text)) return 'empty';
	return firstLetter(text) === letter ? 'ok' : 'letter';
}

/** Why this category name can't stand at `index` of the list; null if it can. */
export function categoryProblem(name: string, list: string[], index: number | null = null): string | null {
	const clean = name.trim();
	if (!compareKey(clean)) return tr('Eine Kategorie braucht einen Namen.', 'A category needs a name.');
	if (clean.length > CATEGORY_MAX) return tr(`Höchstens ${CATEGORY_MAX} Zeichen.`, `At most ${CATEGORY_MAX} characters.`);
	if (list.some((other, i) => i !== index && compareKey(other) === compareKey(clean)))
		return tr(`„${clean}“ gibt es schon.`, `“${clean}” is already there.`);
	return null;
}

/** How many categories are still missing for a start. */
export const categoriesMissing = (list: string[]) => Math.max(0, CATEGORIES_MIN - list.length);

/** A category moved one step up (-1) or down (1); the list as it was at the edges. */
export function moved(list: string[], index: number, step: -1 | 1): string[] {
	const next = [...list];
	const to = index + step;
	if (to < 0 || to >= next.length) return next;
	[next[index], next[to]] = [next[to], next[index]];
	return next;
}

/**
 * Names from the templates in the reader's language, wherever they stand in the list, so a language
 * switch also reaches the categories; the server keeps them as the host chose them. Own names stay
 * as they are, and so does a list that would end up with two equal names (Stadt next to City).
 */
export function categoryNames(names: string[], templates: Template[], lang: string): string[] {
	const table = new Map<string, string>();
	for (const t of templates)
		t.categories.forEach((de, i) => {
			const en = t.categoriesEn[i];
			table.set(de, lang === 'en' ? en : de);
			table.set(en, lang === 'en' ? en : de);
		});
	const local = names.map((name) => table.get(name) ?? name);
	return new Set(local).size === local.length ? local : names;
}

/** A percentage as a fraction anyone can picture, whatever the number of players. */
export function approvalExample(percent: number): string {
	const voters = { 50: 2, 66: 3, 75: 4 }[percent];
	if (!voters) return tr('alle', 'all');
	return tr(`${requiredVotes(voters, percent)} von ${voters}`, `${requiredVotes(voters, percent)} of ${voters}`);
}

/** Who may vote on one answer: everyone but its owner. */
export const votersPerAnswer = (players: number) => Math.max(1, players - 1);

/** What a percentage means for the seats taken now. */
export function approvalHint(players: number, percent: number): string {
	const voters = votersPerAnswer(players);
	if (voters === 1) return tr('Zu zweit entscheidet die andere Person allein, egal bei welcher Prozentzahl.', 'With two players the other person decides alone, whatever the percentage.');
	const need = requiredVotes(voters, percent);
	return tr(`Bei ${players} Spielern braucht eine Antwort ${need} von ${voters} Stimmen der anderen.`, `With ${players} players an answer needs ${need} of ${voters} votes from the others.`);
}

/** What a player reads about the threshold, with the real number of votes. */
export function thresholdLine(voters: number, percent: number): string {
	if (voters === 1) return tr('Eine Antwort zählt, wenn die andere Person zustimmt.', 'An answer counts if the other person approves.');
	return tr(`Eine Antwort zählt mit mindestens ${requiredVotes(voters, percent)} von ${voters} Stimmen (${percent} %).`, `An answer counts with at least ${requiredVotes(voters, percent)} of ${voters} votes (${percent} %).`);
}

/** The extra word where the percentage has a special effect. */
export function thresholdNote(voters: number, percent: number): string | null {
	if (voters < 2) return null;
	const need = requiredVotes(voters, percent);
	if (need === 1) return tr('Hier reicht eine einzige Stimme der anderen.', 'A single vote from the others is enough here.');
	if (need === voters) return tr('Hier müssen alle anderen zustimmen.', 'All the others have to agree here.');
	return null;
}

/** How many fields keep a player from calling stop: empty, or with the wrong first letter. */
export function missingFields(fields: string[], letter: string): number {
	return fields.filter((text) => ruleOf(text, letter) !== 'ok').length;
}

export const letterHint = (settings: Pick<Settings, 'letters'>) => {
	const left = [...LETTERS].filter((c) => !settings.letters.includes(c));
	if (!left.length) return tr('Alle 26', 'All 26');
	return left.length <= 6 ? tr(`Ohne ${left.join(', ')}`, `Without ${left.join(', ')}`) : tr(`${settings.letters.length} von 26`, `${settings.letters.length} of 26`);
};

/** minutes:seconds, rounded up: it shows 0:01 until the very end. */
export function clock(ms: number): string {
	const s = Math.max(0, Math.ceil(ms / 1000));
	return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

/** The rows for the shared podium and results table: only who stayed until the end. */
export function placedResults(rows: FinalRow[]) {
	return rows.flatMap((r) => (r.place === null ? [] : [{ id: String(r.seat), name: r.name, score: r.score, rounds: r.rounds, place: r.place, tied: r.tied }]));
}

export const leftEarly = (rows: FinalRow[]) => rows.filter((r) => r.place === null);

/** Where the match stands, for the line above the title. */
export function phaseLine(v: GameView): string {
	if (v.phase === 'play' || v.phase === 'roll') return tr(`Runde ${v.round} von ${v.rounds}`, `Round ${v.round} of ${v.rounds}`);
	if (v.phase === 'voting') return tr('Abstimmung', 'Voting');
	if (v.phase === 'results') return tr('Ergebnis', 'Results');
	return tr('Endstand', 'Final score');
}
