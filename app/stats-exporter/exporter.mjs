// Reads player stats of every registered Minecraft project from the worlds directory
// and writes static JSON files that the website fetches from /data/.
//
// ENV:
//   WORLDS_DIR     directory containing all server data dirs   (default /worlds)
//   OUT_DIR        output directory served under /data/         (default /out)
//   PROJECTS_FILE  project registry                             (default ../projects.json)
//   STATS_INTERVAL_MINUTES     minutes between runs                  (default 5)
//   STATS_HEAD_REFRESH_HOURS   re-download player heads after        (default 24)
//   STATS_WORLD_DOWNLOADS      0 = never build world zips            (default 1)
//   STATS_WORLD_DOWNLOAD_HOURS rebuild zips of running projects after (default 24)
//   ONCE=1                     run once and exit
//   PING_VIA_HOST=1            ping localhost:<server.hostPort> instead of the container (local dev)

import { mkdir, readdir, readFile, rename, rm, stat, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildDownload, downloadInfo, removeDownload } from './downloads.mjs';
import { computeMetric, publicMetric, resolveBoards, resolveMetrics } from './metrics.mjs';
import { ping } from './slp.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const WORLDS_DIR = process.env.WORLDS_DIR ?? '/worlds';
const OUT_DIR = resolve(process.env.OUT_DIR ?? '/out');
const PROJECTS_FILE = process.env.PROJECTS_FILE ?? join(here, '..', 'projects.json');
const INTERVAL_MIN = Number(process.env.STATS_INTERVAL_MINUTES) || 5;
const ONCE = process.env.ONCE === '1';
const PING_VIA_HOST = process.env.PING_VIA_HOST === '1';
const HEAD_URL = (uuid) => `https://mc-heads.net/avatar/${uuid}/64`;
const HEAD_MAX_AGE_MS = (Number(process.env.STATS_HEAD_REFRESH_HOURS) || 24) * 60 * 60 * 1000;
const WORLD_DOWNLOADS = process.env.STATS_WORLD_DOWNLOADS !== '0';
const DOWNLOAD_MAX_AGE_MS = (Number(process.env.STATS_WORLD_DOWNLOAD_HOURS) || 24) * 60 * 60 * 1000;

const UUID_FILE = /^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})\.json$/;

const log = (...args) => console.log(new Date().toISOString(), ...args);

async function readJson(path, fallback = undefined) {
	try {
		return JSON.parse(await readFile(path, 'utf8'));
	} catch (err) {
		if (fallback !== undefined) return fallback;
		throw err;
	}
}

async function writeJson(path, data) {
	await mkdir(dirname(path), { recursive: true });
	const tmp = `${path}.tmp`;
	await writeFile(tmp, JSON.stringify(data));
	await rename(tmp, path);
}

async function exists(path) {
	try {
		await stat(path);
		return true;
	} catch {
		return false;
	}
}

/** Level name from server.properties (`level-name`), default "world". */
async function levelName(serverDir) {
	try {
		const props = await readFile(join(serverDir, 'server.properties'), 'utf8');
		return props.match(/^level-name=(.+)$/m)?.[1].trim() || 'world';
	} catch {
		return 'world';
	}
}

/**
 * Stats/advancements dirs: 26.x uses world/players/*, older versions world/*.
 * A fresh world without any player yet has no stats dir; that is not an error.
 */
async function playerDirs(levelDir) {
	if (!(await exists(levelDir))) return null;
	for (const base of [join(levelDir, 'players'), levelDir]) {
		if (await exists(join(base, 'stats'))) {
			return { stats: join(base, 'stats'), advancements: join(base, 'advancements') };
		}
	}
	return { stats: join(levelDir, 'players', 'stats'), advancements: join(levelDir, 'players', 'advancements') };
}

/** uuid → name from usercache, whitelist and ops. */
async function playerNames(serverDir) {
	const names = new Map();
	for (const file of ['ops.json', 'whitelist.json', 'usercache.json']) {
		for (const entry of await readJson(join(serverDir, file), [])) {
			if (entry?.uuid && entry?.name) names.set(entry.uuid, entry.name);
		}
	}
	return names;
}

/** Completed advancements (recipe unlocks excluded) with the date they were finished. */
function parseAdvancements(raw) {
	const list = [];
	for (const [id, entry] of Object.entries(raw ?? {})) {
		if (id === 'DataVersion' || id.includes(':recipes/') || typeof entry !== 'object') continue;
		const dates = Object.values(entry.criteria ?? {}).sort();
		list.push({ id, done: entry.done === true, date: entry.done ? (dates.at(-1) ?? null) : null });
	}
	return list.sort((a, b) => (b.date ?? '').localeCompare(a.date ?? ''));
}

function serverStatus({ server }) {
	if (!server?.host) return { reachable: false, online: [], count: 0, max: 0 };
	return PING_VIA_HOST && server.hostPort
		? ping('127.0.0.1', server.hostPort)
		: ping(server.host, server.port ?? 25565);
}

/** Caches player heads under heads/<uuid>.png so visitors never hit third parties. */
async function cacheHeads(uuids) {
	let fetched = 0;
	for (const uuid of uuids) {
		const path = join(OUT_DIR, 'heads', `${uuid}.png`);
		const info = await stat(path).catch(() => null);
		if (info && Date.now() - info.mtimeMs < HEAD_MAX_AGE_MS) continue;
		try {
			const res = await fetch(HEAD_URL(uuid), { signal: AbortSignal.timeout(5000) });
			if (!res.ok || !res.headers.get('content-type')?.startsWith('image/png')) {
				throw new Error(`HTTP ${res.status}`);
			}
			await mkdir(dirname(path), { recursive: true });
			await writeFile(`${path}.tmp`, Buffer.from(await res.arrayBuffer()));
			await rename(`${path}.tmp`, path);
			fetched++;
		} catch (err) {
			log(`head ${uuid} not updated:`, err.message);
		}
	}
	if (fetched) log(`cached ${fetched} heads`);
}

async function exportProject(project, { ping = true } = {}) {
	const serverDir = join(WORLDS_DIR, project.world);
	const dirs = await playerDirs(join(serverDir, await levelName(serverDir)));
	if (!dirs) throw new Error(`world not found in ${serverDir}`);

	const [names, server] = await Promise.all([
		playerNames(serverDir),
		ping ? serverStatus(project) : { reachable: false, online: [], count: 0, max: 0 }
	]);
	const metrics = resolveMetrics(project);
	const outDir = join(OUT_DIR, project.slug);
	const players = [];

	for (const file of await readdir(dirs.stats).catch(() => [])) {
		const uuid = file.match(UUID_FILE)?.[1];
		if (!uuid) continue;

		const statsPath = join(dirs.stats, file);
		const [{ stats = {} }, advRaw, info] = await Promise.all([
			readJson(statsPath),
			readJson(join(dirs.advancements, file), {}),
			stat(statsPath)
		]);
		const advancements = parseAdvancements(advRaw);
		const done = advancements.filter((a) => a.done).map((a) => a.id);

		const player = {
			uuid,
			name: names.get(uuid) ?? uuid.slice(0, 8),
			lastSeen: info.mtime.toISOString(),
			values: Object.fromEntries(metrics.map((m) => [m.id, computeMetric(m, stats, done)]))
		};
		players.push(player);
		await writeJson(join(outDir, 'players', `${uuid}.json`), { ...player, stats, advancements });
	}

	// Drop detail files of players that no longer exist in the world.
	const keep = new Set(players.map((p) => `${p.uuid}.json`));
	for (const file of await readdir(join(outDir, 'players')).catch(() => [])) {
		if (!keep.has(file)) await rm(join(outDir, 'players', file), { force: true });
	}

	players.sort((a, b) => a.name.localeCompare(b.name, 'de'));
	const round = (value, decimals = 0) => Math.round(value * 10 ** decimals) / 10 ** decimals;
	const totals = Object.fromEntries(
		metrics.map((m) => [m.id, round(players.reduce((sum, p) => sum + p.values[m.id], 0), m.decimals)])
	);

	const summary = {
		slug: project.slug,
		name: project.name,
		updatedAt: new Date().toISOString(),
		server,
		totals: { players: players.length, ...totals },
		metrics: metrics.map(publicMetric),
		boards: resolveBoards(project, metrics),
		highlights: project.highlights ?? [],
		players
	};
	await writeJson(join(outDir, 'summary.json'), summary);
	return summary;
}

/**
 * Removes data of projects that are no longer listed in projects.json (archived and
 * inactive ones stay) and heads no remaining project uses.
 */
async function cleanup(listedSlugs, uuids) {
	for (const dir of await readdir(OUT_DIR, { withFileTypes: true }).catch(() => [])) {
		if (!dir.isDirectory() || dir.name === 'heads' || listedSlugs.has(dir.name)) continue;
		// only touch directories this exporter created
		if (!(await exists(join(OUT_DIR, dir.name, 'summary.json')))) continue;
		await rm(join(OUT_DIR, dir.name), { recursive: true, force: true });
		log(`removed data of unlisted project "${dir.name}"`);
	}
	for (const file of await readdir(join(OUT_DIR, 'heads')).catch(() => [])) {
		const uuid = file.replace(/\.png(\.tmp)?$/, '');
		if (!uuids.has(uuid)) await rm(join(OUT_DIR, 'heads', file), { force: true });
	}
}

async function run() {
	const started = Date.now();
	const registry = await readJson(PROJECTS_FILE);
	const all = Array.isArray(registry) ? registry : (registry.projects ?? []);
	const projects = all.filter((p) => p.active !== false);
	const index = [];
	const uuids = new Set();

	for (const project of projects) {
		const entry = {
			slug: project.slug,
			name: project.name,
			short: project.short,
			description: project.description,
			tone: project.tone,
			group: project.group ?? null,
			archived: project.archived === true
		};
		let previous = await readJson(join(OUT_DIR, project.slug, 'summary.json'), null);

		// Archived: keep the last export frozen, no ping. Only if nothing was ever exported,
		// read the world once so a project can be registered as archived right away.
		if (entry.archived) {
			if (!previous) {
				try {
					previous = await exportProject(project, { ping: false });
					log(`[${project.slug}] archived, exported once: ${previous.players.length} players`);
				} catch (err) {
					log(`[${project.slug}] archived, no data and world not readable:`, err.message);
				}
			}
			for (const p of previous?.players ?? []) uuids.add(p.uuid);
			index.push({
				...entry,
				ok: !!previous,
				updatedAt: previous?.updatedAt ?? null,
				players: previous?.players.length ?? 0,
				server: { reachable: false, online: 0, max: 0 }
			});
			continue;
		}

		try {
			const summary = await exportProject(project);
			for (const p of summary.players) uuids.add(p.uuid);
			index.push({
				...entry,
				ok: true,
				updatedAt: summary.updatedAt,
				players: summary.players.length,
				server: {
					reachable: summary.server.reachable,
					online: summary.server.count,
					max: summary.server.max
				}
			});
			log(`[${project.slug}] ${summary.players.length} players, online: ${summary.server.count}`);
		} catch (err) {
			for (const p of previous?.players ?? []) uuids.add(p.uuid);
			index.push({ ...entry, ok: false, updatedAt: new Date().toISOString() });
			log(`[${project.slug}] export failed:`, err.message);
		}
	}

	await writeDownloadInfo(projects, index);
	await cleanup(new Set(all.map((p) => p.slug)), uuids);
	await cacheHeads(uuids);
	log(`stats finished in ${Date.now() - started} ms`);

	// World zips last: they can take minutes and must not delay the stats.
	if (await updateDownloads(projects)) await writeDownloadInfo(projects, index);
}

/**
 * Adds download info to the project index and writes it. A project with "download": true
 * whose zip does not exist yet is marked as pending, so the site can show it right away.
 */
async function writeDownloadInfo(projects, index) {
	for (const entry of index) {
		const project = projects.find((p) => p.slug === entry.slug);
		if (!project?.download) {
			entry.download = null;
			continue;
		}
		const info = await downloadInfo(OUT_DIR, entry.slug);
		entry.download = { ...(info ?? { pending: true }), note: project.downloadNote ?? null };
	}
	await writeJson(join(OUT_DIR, 'projects.json'), index);
}

/** Builds missing/outdated world zips; removes zips of projects without "download". */
async function updateDownloads(projects) {
	let changed = false;
	for (const project of projects) {
		if (!project.download) {
			await removeDownload(OUT_DIR, project.slug);
			continue;
		}
		if (!WORLD_DOWNLOADS) continue;
		const serverDir = join(WORLDS_DIR, project.world);
		const started = Date.now();
		try {
			const built = await buildDownload({
				slug: project.slug,
				serverDir,
				level: await levelName(serverDir),
				outDir: OUT_DIR,
				maxAgeMs: DOWNLOAD_MAX_AGE_MS,
				frozen: project.archived === true
			});
			if (built) {
				const { size } = await downloadInfo(OUT_DIR, project.slug);
				log(`[${project.slug}] world zip built: ${(size / 1024 ** 2).toFixed(0)} MB in ${((Date.now() - started) / 1000).toFixed(0)} s`);
				changed = true;
			}
		} catch (err) {
			log(`[${project.slug}] world zip failed:`, err.message);
		}
	}
	return changed;
}

// Skip a tick while the previous run (e.g. a large world zip) is still busy.
let busy = false;
async function tick() {
	if (busy) return log('previous run still busy, skipping');
	busy = true;
	try {
		await run();
	} catch (err) {
		log('run failed:', err);
	} finally {
		busy = false;
	}
}

process.on('SIGTERM', () => process.exit(0));
process.on('SIGINT', () => process.exit(0));

await tick();
if (!ONCE) {
	log(`next runs every ${INTERVAL_MIN} min`);
	setInterval(tick, INTERVAL_MIN * 60 * 1000);
}
