/**
 * German and English. German is the site's language: every page is prerendered in German, and the
 * browser switches to English after hydration when that is the visitor's choice (`lang` in
 * localStorage; without one English, unless the browser prefers German). The header button
 * switches and stores it. Texts stay where they are used, both languages side by side:
 *
 *   tr('Spiel starten', 'Start game')
 *
 * `tr` reads the language state, so templates, `$derived` values and getters update on a switch;
 * a string computed once (module level, a stored message) keeps the language it was made in.
 * A plain module (a SvelteMap holds the state, no runes), so the node tests can import the
 * modules that use it.
 */
import { SvelteMap } from 'svelte/reactivity';

export type Lang = 'de' | 'en';

export const LANG_KEY = 'lang';

const state = new SvelteMap<'lang', Lang>([['lang', 'de']]);

export const i18n = {
	get lang(): Lang {
		return state.get('lang') ?? 'de';
	}
};

export const tr = (de: string, en: string): string => (i18n.lang === 'en' ? en : de);

/**
 * A table of texts that follows the language: texts({ left: ['ist gegangen', 'left'] }).left.
 * The values are getters, so read them where they are shown (not once at module level).
 */
export function texts<K extends string>(pairs: Record<K, [string, string]>): Record<K, string> {
	const out = {} as Record<K, string>;
	for (const key in pairs) Object.defineProperty(out, key, { enumerable: true, get: () => tr(pairs[key][0], pairs[key][1]) });
	return out;
}

/** Fixed fields plus texts that follow the language: withTexts({ id: 'a' }, { label: ['…', '…'] }). */
export function withTexts<T extends object, K extends string>(fixed: T, pairs: Record<K, [string, string]>): T & Record<K, string> {
	return Object.assign(texts(pairs), fixed);
}

/** the Intl locale of dates and numbers */
export const locale = (): string => (i18n.lang === 'en' ? 'en-GB' : 'de-DE');

/** The stored choice, else the browser's languages (the same rule as the inline script in app.html). */
export function preferredLang(): Lang {
	try {
		const saved = localStorage.getItem(LANG_KEY);
		if (saved === 'de' || saved === 'en') return saved;
	} catch {
		// private mode: fall back to the browser
	}
	return navigator.languages.some((l) => l.toLowerCase().startsWith('de')) ? 'de' : 'en';
}

export function setLang(lang: Lang, store = true) {
	state.set('lang', lang);
	document.documentElement.lang = lang;
	if (!store) return;
	try {
		localStorage.setItem(LANG_KEY, lang);
	} catch {
		// private mode: the language still applies for this page view
	}
}
