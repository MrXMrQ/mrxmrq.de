import { i18n } from './i18n.ts';
import { SERVER_EN, SERVER_PATTERNS } from './server-text-en.ts';

/**
 * Texts that come from the API (error messages, leaderboard titles and columns, guest names, …)
 * are German. In English they are looked up in server-text-en.ts: first the whole text, then the
 * patterns of texts with values in them; anything unknown stays German. The API itself is
 * unchanged. A new message in app/api needs its English line there.
 */
export function st(text: string): string;
export function st(text: string | null | undefined): string | null | undefined;
export function st(text: string | null | undefined) {
	if (!text || i18n.lang !== 'en') return text;
	const exact = SERVER_EN[text];
	if (exact !== undefined) return exact;
	for (const [pattern, english] of SERVER_PATTERNS) {
		const match = text.match(pattern);
		if (match) return typeof english === 'string' ? text.replace(pattern, english) : english(...match.slice(1));
	}
	return text;
}
