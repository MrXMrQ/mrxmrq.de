/**
 * English for the German texts of the API (see server-text.ts), by the exact German text, then
 * patterns for texts with values (names, numbers, times) in them.
 */
export const SERVER_EN: Record<string, string> = {};

/** [German pattern, English replacement ($1 …) or a function of the captured values] */
export const SERVER_PATTERNS: [RegExp, string | ((...values: string[]) => string)][] = [
	[/^Gast · (.+)$/, 'Guest · $1']
];
