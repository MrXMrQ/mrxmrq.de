/** Pixel-Link in the browser: types of the API's answers and pure helpers (no Svelte, no fetch). */

import { i18n, locale, texts, tr } from '../i18n.ts';

export type LinkState = 'active' | 'disabled' | 'expired' | 'blocked';

export interface Link {
	id: number;
	code: string;
	/** /s/<code> */
	path: string;
	target: string;
	custom: boolean;
	state: LinkState;
	enabled: boolean;
	blocked: boolean;
	expiresAt: string | null;
	createdAt: string;
	updatedAt: string;
	/** redirects without known bots and without repeats of the same visitor within 30 s */
	clicks: number;
	/** redirects requested by crawlers, link previews and scripts */
	bots: number;
	lastClickAt: string | null;
}

export interface Quota {
	perDay: number;
	max: number;
	today: number;
	total: number;
}

export interface LinkList {
	links: Link[];
	quota: Quota;
	canCreate: boolean;
}

export interface DayCount {
	day: string;
	clicks: number;
}

export interface LinkStats {
	since: string;
	today: string;
	days: DayCount[];
	/** host "" = no referrer sent */
	referrers: { host: string; clicks: number }[];
	link: Link;
}

export interface CheckResult {
	code: string;
	state: LinkState;
	/** only while the link works */
	target: string | null;
}

// Object.assign keeps the getters of texts() (a spread would freeze the language)
const state = (tone: string, label: [string, string], hint: [string, string]) => Object.assign(texts({ label, hint }), { tone });

export const STATES: Record<LinkState, { label: string; tone: string; hint: string }> = {
	active: state('grass', ['Aktiv', 'Active'], ['leitet weiter', 'redirects']),
	disabled: state('sky', ['Aus', 'Off'], ['von dir ausgeschaltet', 'turned off by you']),
	expired: state('gold', ['Abgelaufen', 'Expired'], ['Ablaufdatum erreicht', 'expiry date reached']),
	blocked: state('redstone', ['Gesperrt', 'Blocked'], ['wegen eines Verstoßes gesperrt', 'blocked for a violation'])
};

export type Filter = 'all' | LinkState;

export const FILTERS: { id: Filter; label: string }[] = [
	Object.assign(texts({ label: ['Alle', 'All'] }), { id: 'all' as Filter }),
	Object.assign(texts({ label: ['Aktiv', 'Active'] }), { id: 'active' as Filter }),
	Object.assign(texts({ label: ['Aus', 'Off'] }), { id: 'disabled' as Filter }),
	Object.assign(texts({ label: ['Abgelaufen', 'Expired'] }), { id: 'expired' as Filter }),
	Object.assign(texts({ label: ['Gesperrt', 'Blocked'] }), { id: 'blocked' as Filter })
];

export type Sort = 'new' | 'clicks' | 'recent';

/** Links matching the search (code or destination, without case) and the state filter. */
export function filterLinks(links: Link[], query: string, filter: Filter, sort: Sort = 'new'): Link[] {
	const q = query.trim().toLowerCase().replace(/^https?:\/\//, '');
	const found = links.filter(
		(l) =>
			(filter === 'all' || l.state === filter) &&
			(!q || l.code.toLowerCase().includes(q) || displayUrl(l.target).toLowerCase().includes(q))
	);
	if (sort === 'clicks') return found.toSorted((a, b) => b.clicks - a.clicks || b.id - a.id);
	if (sort === 'recent') return found.toSorted((a, b) => (b.lastClickAt ?? '').localeCompare(a.lastClickAt ?? '') || b.id - a.id);
	return found;
}

/** How many links there are per state (for the filter chips). */
export function countStates(links: Link[]): Record<Filter, number> {
	const counts: Record<Filter, number> = { all: links.length, active: 0, disabled: 0, expired: 0, blocked: 0 };
	for (const l of links) counts[l.state]++;
	return counts;
}

/** A destination for reading: without https://, without a lone trailing slash, umlauts readable
 * in path and query. Internationalised domains stay in their xn-- form, so a look-alike domain
 * (Cyrillic а for Latin a) cannot pass as the real one. */
export function displayUrl(target: string): string {
	const text = target.replace(/^https:\/\//, '').replace(/^([^/?#]+)\/$/, '$1');
	try {
		return decodeURI(text);
	} catch {
		return text;
	}
}

/** The short link as it is shared: https://mrxmrq.de/s/<code> (origin of the page it is shown on). */
export const shortUrl = (origin: string, link: Pick<Link, 'path'>) => `${origin}${link.path}`;

/** Every day from `since` to `today`, with 0 where nobody clicked. */
export function fillDays(since: string, today: string, days: DayCount[]): DayCount[] {
	const counts = new Map(days.map((d) => [d.day, d.clicks]));
	const out: DayCount[] = [];
	for (let day = since; day <= today; day = nextDay(day)) out.push({ day, clicks: counts.get(day) ?? 0 });
	return out;
}

function nextDay(day: string): string {
	const d = new Date(`${day}T12:00:00Z`);
	d.setUTCDate(d.getUTCDate() + 1);
	return d.toISOString().slice(0, 10);
}

/** value of an <input type="datetime-local"> (local time) for an ISO time, and back. */
export function toLocalInput(iso: string): string {
	const d = new Date(iso);
	const pad = (n: number) => String(n).padStart(2, '0');
	return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function fromLocalInput(value: string): string | null {
	if (!value) return null;
	const d = new Date(value);
	return Number.isNaN(d.getTime()) ? null : d.toISOString();
}

/** "vor 5 Minuten", "gestern", "in 3 Tagen" ("5 minutes ago" …) */
export function relative(iso: string, now = Date.now()): string {
	const seconds = (new Date(iso).getTime() - now) / 1000;
	const abs = Math.abs(seconds);
	if (abs < 45) return seconds < 0 ? tr('gerade eben', 'just now') : tr('gleich', 'in a moment');
	const [unit, size]: [Intl.RelativeTimeFormatUnit, number] =
		abs < 3600 ? ['minute', 60]
		: abs < 86400 ? ['hour', 3600]
		: abs < 30 * 86400 ? ['day', 86400]
		: abs < 365 * 86400 ? ['month', 30 * 86400]
		: ['year', 365 * 86400];
	return new Intl.RelativeTimeFormat(i18n.lang, { numeric: 'auto' }).format(Math.round(seconds / size), unit);
}

export const dateText = (iso: string) =>
	new Date(iso).toLocaleString(locale(), { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit' });

export const dayText = (day: string) =>
	new Date(`${day}T12:00:00Z`).toLocaleDateString(locale(), { weekday: 'short', day: 'numeric', month: 'short', timeZone: 'UTC' });

/** A code typed or pasted into "Link prüfen": a bare code, /s/<code> or the whole short link. */
export function codeFrom(text: string): string {
	const match = text.trim().match(/(?:^|\/s\/)([A-Za-z0-9_-]{1,32})\/?(?:[?#].*)?$/);
	return match ? match[1] : '';
}
