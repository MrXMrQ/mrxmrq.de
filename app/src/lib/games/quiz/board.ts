/**
 * Board files in the browser: a quick check for the preview when hosting (the server checks
 * again on upload, see app/api/quizboard.py) and a template to start from.
 */

import { tr } from '../../i18n.ts';

export const LIMITS = { rounds: [1, 2], categories: [2, 6], questions: [3, 5], text: 300, answer: 200, name: 40 } as const;

type Json = Record<string, unknown>;

const isObject = (v: unknown): v is Json => typeof v === 'object' && v !== null && !Array.isArray(v);
const isText = (v: unknown) => (typeof v === 'string' && v.trim() !== '') || typeof v === 'number';

export interface Checked {
	name: string;
	/** categories per round with their number of questions */
	rounds: { name: string; questions: number }[][];
	images: string[];
	problems: string[];
}

/** What a board JSON contains and what is wrong with it (images are only listed: they come in a ZIP). */
export function check(data: unknown): Checked {
	const problems: string[] = [];
	const images = new Set<string>();
	const out: Checked = { name: '', rounds: [], images: [], problems };
	if (!isObject(data)) {
		problems.push(tr('Das Board muss ein JSON-Objekt sein.', 'The board must be a JSON object.'));
		return out;
	}
	out.name = String(data.board_name ?? data.name ?? 'Pixel-Quiz').slice(0, LIMITS.name);
	const rounds = 'rounds' in data ? data.rounds : [{ categories: data.categories }];
	if (!Array.isArray(rounds) || rounds.length < LIMITS.rounds[0] || rounds.length > LIMITS.rounds[1]) {
		problems.push(tr('Runden: 1 oder 2 erwartet.', 'Rounds: 1 or 2 expected.'));
		return out;
	}
	rounds.forEach((round, r) => {
		const cats = isObject(round) ? round.categories : undefined;
		if (!Array.isArray(cats) || cats.length < LIMITS.categories[0] || cats.length > LIMITS.categories[1]) {
			problems.push(tr(`Runde ${r + 1}: 2 bis 6 Kategorien erwartet.`, `Round ${r + 1}: 2 to 6 categories expected.`));
			out.rounds.push([]);
			return;
		}
		out.rounds.push(
			cats.map((cat, c) => {
				const name = isObject(cat) && isText(cat.name) ? String(cat.name) : tr(`Kategorie ${c + 1}`, `Category ${c + 1}`);
				if (!isObject(cat) || !isText(cat.name)) problems.push(tr(`Runde ${r + 1}, Kategorie ${c + 1}: Name fehlt.`, `Round ${r + 1}, category ${c + 1}: name missing.`));
				const questions = isObject(cat) ? cat.questions : undefined;
				if (!Array.isArray(questions) || questions.length < LIMITS.questions[0] || questions.length > LIMITS.questions[1]) {
					problems.push(tr(`„${name}“: 3 bis 5 Fragen erwartet.`, `“${name}”: 3 to 5 questions expected.`));
					return { name, questions: Array.isArray(questions) ? questions.length : 0 };
				}
				questions.forEach((q, i) => {
					const where = tr(`„${name}“, Frage ${i + 1}`, `“${name}”, question ${i + 1}`);
					if (!isObject(q)) return problems.push(`${where}: ${tr('kein Objekt.', 'not an object.')}`);
					const type = q.type ?? 'text';
					if (!['text', 'image', 'mix'].includes(String(type))) problems.push(`${where}: ${tr('Typ muss text, image oder mix sein.', 'type must be text, image or mix.')}`);
					if (type === 'text' && !isText(q.text)) problems.push(`${where}: ${tr('Fragetext fehlt.', 'question text missing.')}`);
					if (String(q.text ?? '').length > LIMITS.text) problems.push(`${where}: ${tr('Fragetext zu lang.', 'question text too long.')}`);
					if (!isText(q.answer)) problems.push(`${where}: ${tr('Antwort fehlt.', 'answer missing.')}`);
					if (String(q.answer ?? '').length > LIMITS.answer) problems.push(`${where}: ${tr('Antwort zu lang.', 'answer too long.')}`);
					if (type === 'image' || type === 'mix') {
						if (!isText(q.image_main)) problems.push(`${where}: ${tr('image_main fehlt.', 'image_main missing.')}`);
						else images.add(String(q.image_main).split(/[\\/]/).pop()!);
					}
					if (type === 'mix' && Array.isArray(q.hints)) for (const h of q.hints) if (isText(h)) images.add(String(h).split(/[\\/]/).pop()!);
				});
				return { name, questions: questions.length };
			})
		);
	});
	out.images = [...images];
	return out;
}

/** A template with two rounds of 6 × 4 to fill in. */
export function template(): string {
	const round = (r: number) => ({
		categories: Array.from({ length: 6 }, (_, c) => ({
			name: tr(`Kategorie ${c + 1}`, `Category ${c + 1}`),
			questions: Array.from({ length: 4 }, (_, q) => ({
				type: 'text',
				value: (q + 1) * 100,
				text: tr(`Frage ${q + 1} (Runde ${r}), je mehr Punkte, desto schwerer`, `Question ${q + 1} (round ${r}), the more points, the harder`),
				answer: tr('Antwort', 'Answer')
			}))
		}))
	});
	return JSON.stringify({ board_name: tr('Mein Quiz', 'My quiz'), rounds: [round(1), round(2)] }, null, '\t');
}
