/** Wordle helpers for the page: keyboard colours. */

export type Mark = 'g' | 'y' | 'b';

export const KEY_ROWS = ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'];

export const MARK_NAMES: Record<Mark, string> = { g: 'richtig', y: 'woanders im Wort', b: 'nicht im Wort' };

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
