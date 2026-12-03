/** Wordle helpers for the page: languages, keyboards and keyboard colours. */

import { tr } from '../../i18n.ts';

export type Mark = 'g' | 'y' | 'b';

/** English is the original; German has a word of the day of its own, with ä, ö and ü. */
export type Lang = 'en' | 'de';
export const LANGS: Lang[] = ['en', 'de'];

/** The on-screen keyboard: QWERTY for English, QWERTZ with the umlauts for German. */
export const KEY_ROWS: Record<Lang, string[]> = {
	en: ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'],
	de: ['qwertzuiopü', 'asdfghjklöä', 'yxcvbnm']
};

/** A key that types a letter of the language (from the physical keyboard or the screen). */
export function isLetter(key: string, lang: Lang): boolean {
	return (lang === 'de' ? /^[a-zäöü]$/ : /^[a-z]$/).test(key.normalize('NFC'));
}

export const MARK_NAMES: Record<Mark, string> = {
	get g() {
		return tr('richtig', 'correct');
	},
	get y() {
		return tr('woanders im Wort', 'elsewhere in the word');
	},
	get b() {
		return tr('nicht im Wort', 'not in the word');
	}
};

const RANK: Record<Mark, number> = { b: 1, y: 2, g: 3 };

/** The best mark each letter has had so far (green beats yellow beats grey). */
export function letterStates(guesses: string[], marks: string[]): Record<string, Mark> {
	const states: Record<string, Mark> = {};
	guesses.forEach((word, row) => {
		[...word].forEach((letter, i) => {
			const mark = marks[row]?.[i] as Mark | undefined;
			if (mark && (!states[letter] || RANK[mark] > RANK[states[letter]])) states[letter] = mark;
		});
	});
	return states;
}
