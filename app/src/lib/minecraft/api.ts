import { st } from '$lib/server-text';
import type { EventFeed, PlayerDetail, ProjectStatus, Summary } from './types';

const DATA = '/data';

async function getJson<T>(path: string): Promise<T> {
	const res = await fetch(`${DATA}/${path}`, { cache: 'no-cache' });
	if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
	return res.json();
}

export const loadProjects = () => getJson<ProjectStatus[]>('projects.json');

/** a German text of the exporter becomes a getter that follows the language (st) */
function follow(obj: object | undefined, key: string) {
	if (!obj) return;
	const german = (obj as Record<string, unknown>)[key];
	if (typeof german === 'string') Object.defineProperty(obj, key, { enumerable: true, get: () => st(german) });
}

/** The exporter writes the names of metrics, boards and extras in German; make them bilingual. */
function localize(summary: Summary): Summary {
	for (const m of summary.metrics) {
		follow(m, 'label');
		follow(m.board, 'title');
		follow(m.board, 'subtitle');
	}
	for (const x of summary.extras ?? []) follow(x, 'label');
	return summary;
}

export const loadSummary = (slug: string) => getJson<Summary>(`${slug}/summary.json`).then(localize);

export const loadEvents = (slug: string) => getJson<EventFeed>(`${slug}/events.json`);

export const loadPlayer = (slug: string, uuid: string) =>
	getJson<PlayerDetail>(`${slug}/players/${uuid}.json`);

export const headUrl = (uuid: string) => `${DATA}/heads/${uuid}.png`;

export const downloadUrl = (file: string) => `${DATA}/${file}`;

export const HEAD_FALLBACK = '/minecraft/head-fallback.svg';

export const projectHref = (slug: string) => `/minecraft/${slug}/`;

export const playerHref = (slug: string, name: string) =>
	`/minecraft/${slug}/spieler/?name=${encodeURIComponent(name)}`;
