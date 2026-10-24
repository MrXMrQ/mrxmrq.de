import type { EventFeed, PlayerDetail, ProjectStatus, Summary } from './types';

const DATA = '/data';

async function getJson<T>(path: string): Promise<T> {
	const res = await fetch(`${DATA}/${path}`, { cache: 'no-cache' });
	if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
	return res.json();
}

export const loadProjects = () => getJson<ProjectStatus[]>('projects.json');

export const loadSummary = (slug: string) => getJson<Summary>(`${slug}/summary.json`);

export const loadEvents = (slug: string) => getJson<EventFeed>(`${slug}/events.json`);

export const loadPlayer = (slug: string, uuid: string) =>
	getJson<PlayerDetail>(`${slug}/players/${uuid}.json`);

export const headUrl = (uuid: string) => `${DATA}/heads/${uuid}.png`;

export const downloadUrl = (file: string) => `${DATA}/${file}`;

export const HEAD_FALLBACK = '/minecraft/head-fallback.svg';

export const projectHref = (slug: string) => `/minecraft/${slug}/`;

export const playerHref = (slug: string, name: string) =>
	`/minecraft/${slug}/spieler/?name=${encodeURIComponent(name)}`;
