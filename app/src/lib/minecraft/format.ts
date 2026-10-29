import type { ExtraDef, MetricDef } from './types';
import { i18n, locale, tr } from '$lib/i18n';

const numberFormats = new Map<string, Intl.NumberFormat>();

export function fmtNumber(value: number, decimals = 0): string {
	const key = `${locale()}:${decimals}`;
	let nf = numberFormats.get(key);
	if (!nf) {
		nf = new Intl.NumberFormat(locale(), {
			minimumFractionDigits: decimals,
			maximumFractionDigits: decimals
		});
		numberFormats.set(key, nf);
	}
	return nf.format(value);
}

export function fmtMetric(value: number, metric: MetricDef): string {
	const n = fmtNumber(value, metric.decimals ?? 0);
	return metric.unit ? `${n} ${metric.unit}` : n;
}

export function timeAgo(iso: string, now = Date.now()): string {
	const sec = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
	if (sec < 60) return tr('gerade eben', 'just now');
	const min = Math.round(sec / 60);
	if (min < 60) return tr(`vor ${min} Min.`, `${min} min ago`);
	const h = Math.round(min / 60);
	if (h < 24) return tr(`vor ${h} Std.`, `${h} h ago`);
	const d = Math.round(h / 24);
	return d === 1 ? tr('vor 1 Tag', '1 day ago') : tr(`vor ${d} Tagen`, `${d} days ago`);
}

/** Parses ISO dates and Minecraft's "2026-10-11 16:07:17 +0200" format. */
export function parseDate(value: string): Date {
	const mc = value.match(/^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}) ([+-]\d{2})(\d{2})$/);
	return new Date(mc ? `${mc[1]}T${mc[2]}${mc[3]}:${mc[4]}` : value);
}

export function fmtDate(value: string): string {
	return parseDate(value).toLocaleString(locale(), {
		dateStyle: 'medium',
		timeStyle: 'short'
	});
}

/** "minecraft:deepslate_diamond_ore" → "Deepslate Diamond Ore" */
export function prettyId(id: string): string {
	const name = id.includes(':') ? id.slice(id.indexOf(':') + 1) : id;
	return name
		.split(/[_/]/)
		.filter(Boolean)
		.map((w) => w[0].toUpperCase() + w.slice(1))
		.join(' ');
}

export function fmtBytes(bytes: number): string {
	const units = ['B', 'KB', 'MB', 'GB', 'TB'];
	let i = 0;
	while (bytes >= 1024 && i < units.length - 1) {
		bytes /= 1024;
		i++;
	}
	return `${fmtNumber(bytes, i >= 3 ? 1 : 0)} ${units[i]}`;
}

/** Duration from game ticks (20 per second). */
export const fmtTicks = (ticks: number): string => fmtDuration(ticks / 20);

/** Distance from centimetres. */
export function fmtDistance(cm: number): string {
	const m = cm / 100;
	return m >= 1000 ? `${fmtNumber(m / 1000, 2)} km` : `${fmtNumber(m)} m`;
}

const TIME_STATS = new Set([
	'minecraft:play_time',
	'minecraft:total_world_time',
	'minecraft:time_since_death',
	'minecraft:time_since_rest',
	'minecraft:sneak_time'
]);

export type CustomKind = 'distance' | 'time' | 'damage' | 'count';

/** Unit kind of a minecraft:custom stat; values are only comparable within a kind. */
export function customKind(key: string): CustomKind {
	if (key.endsWith('_one_cm')) return 'distance';
	if (TIME_STATS.has(key)) return 'time';
	if (key.startsWith('minecraft:damage_')) return 'damage';
	return 'count';
}

/** Formats a value of the minecraft:custom category according to its unit. */
export function fmtCustom(key: string, value: number): string {
	switch (customKind(key)) {
		case 'distance':
			return fmtDistance(value);
		case 'time':
			return fmtTicks(value);
		case 'damage':
			// stored in tenths of a health point (half heart)
			return `${fmtNumber(value / 20, 1)} ♥`;
		default:
			return fmtNumber(value);
	}
}

/** Duration from seconds: "3 T 4 Std", "2 Std 5 Min", "45 Min", "30 Sek" ("3 d 4 h", "2 h 5 min" …). */
export function fmtDuration(seconds: number): string {
	const s = Math.max(0, Math.round(seconds));
	const d = Math.floor(s / 86400);
	const h = Math.floor((s % 86400) / 3600);
	const m = Math.floor((s % 3600) / 60);
	const [D, H, M, S] = i18n.lang === 'en' ? ['d', 'h', 'min', 's'] : ['T', 'Std', 'Min', 'Sek'];
	if (d > 0) return h ? `${d} ${D} ${h} ${H}` : `${d} ${D}`;
	if (h > 0) return m ? `${h} ${H} ${m} ${M}` : `${h} ${H}`;
	if (m > 0) return `${m} ${M}`;
	return `${s} ${S}`;
}

/** Formats a raw extra value according to its kind. */
export function fmtExtra(value: number, def: Pick<ExtraDef, 'kind'>): string {
	switch (def.kind) {
		case 'distance':
			return fmtDistance(value);
		case 'time':
			return fmtDuration(value / 20);
		case 'damage':
			return `${fmtNumber(value / 20)} ♥`;
		default:
			return fmtNumber(value);
	}
}

const dayFormat = () => new Intl.DateTimeFormat(locale(), { day: 'numeric', month: 'long', year: 'numeric' });
const eventFormat = () =>
	new Intl.DateTimeFormat(locale(), {
		weekday: 'short',
		day: '2-digit',
		month: '2-digit',
		hour: '2-digit',
		minute: '2-digit'
	});
const clockFormat = () => new Intl.DateTimeFormat(locale(), { hour: '2-digit', minute: '2-digit' });

/** "11. Oktober 2026" */
export const fmtDay = (value: string) => dayFormat().format(parseDate(value));

/** "14:03" */
export const fmtClock = (value: string) => clockFormat().format(parseDate(value));

/** Relative for the last 12 hours, otherwise "Mo., 20.10., 14:03". */
export function fmtEventTime(value: string, now = Date.now()): string {
	const date = parseDate(value);
	return now - date.getTime() < 12 * 3600_000 ? timeAgo(value, now) : eventFormat().format(date);
}
