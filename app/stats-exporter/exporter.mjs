// Reads player stats of every registered Minecraft project from the worlds directory
// and writes static JSON files that the website fetches from /data/.
//
// ENV:
//   WORLDS_DIR     directory containing all server data dirs   (default /worlds)
//   OUT_DIR        output directory served under /data/         (default /out)
//   PROJECTS_FILE  project registry                             (default ../projects.json)
//   INTERVAL_SEC   seconds between runs                         (default 300)
//   ONCE=1         run once and exit

import { mkdir, readdir, readFile, rename, rm, stat, writeFile } from 'node:fs/promises';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { computeMetric, publicMetric, resolveMetrics } from './metrics.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const WORLDS_DIR = process.env.WORLDS_DIR ?? '/worlds';
const OUT_DIR = resolve(process.env.OUT_DIR ?? '/out');
const PROJECTS_FILE = process.env.PROJECTS_FILE ?? join(here, '..', 'projects.json');
const INTERVAL_SEC = Number(process.env.INTERVAL_SEC ?? 300);
const ONCE = process.env.ONCE === '1';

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

/** Stats/advancements dirs: 26.x uses world/players/*, older versions world/*. */
async function playerDirs(levelDir) {
	for (const base of [join(levelDir, 'players'), levelDir]) {
		if (await exists(join(base, 'stats'))) {
			return { stats: join(base, 'stats'), advancements: join(base, 'advancements') };
		}
	}
	return null;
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

async function serverStatus(_project) {
	return { reachable: false, online: [], max: 0 };
}

async function exportProject(project) {
	const serverDir = join(WORLDS_DIR, project.world);
	const dirs = await playerDirs(join(serverDir, await levelName(serverDir)));
	if (!dirs) throw new Error(`no stats directory found in ${serverDir}`);

	const [names, server] = await Promise.all([playerNames(serverDir), serverStatus(project)]);
	const metrics = resolveMetrics(project);
	const outDir = join(OUT_DIR, project.slug);
	const players = [];

	for (const file of await readdir(dirs.stats)) {
		const uuid = file.match(UUID_FILE)?.[1];
		if (!uuid) continue;

		const statsPath = join(dirs.stats, file);
		const [{ stats = {} }, advRaw, info] = await Promise.all([
			readJson(statsPath),
			readJson(join(dirs.advancements, file), {}),
			stat(statsPath)
		]);
		const advancements = parseAdvancements(advRaw);
		const done = advancements.filter((a) => a.done).length;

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
	const totals = Object.fromEntries(
		metrics.map((m) => [m.id, players.reduce((sum, p) => sum + p.values[m.id], 0)])
	);

	const summary = {
		slug: project.slug,
		name: project.name,
		updatedAt: new Date().toISOString(),
		server,
		totals: { players: players.length, ...totals },
		metrics: metrics.map(publicMetric),
		boards: project.boards ?? metrics.filter((m) => m.board).map((m) => m.id),
		highlights: project.highlights ?? [],
		players
	};
	await writeJson(join(outDir, 'summary.json'), summary);
	return summary;
}

async function run() {
	const started = Date.now();
	const projects = (await readJson(PROJECTS_FILE)).filter((p) => p.active !== false);
	const index = [];

	for (const project of projects) {
		const entry = {
			slug: project.slug,
			name: project.name,
			short: project.short,
			description: project.description,
			tone: project.tone
		};
		try {
			const summary = await exportProject(project);
			index.push({
				...entry,
				ok: true,
				updatedAt: summary.updatedAt,
				players: summary.players.length,
				server: {
					reachable: summary.server.reachable,
					online: summary.server.online.length,
					max: summary.server.max
				}
			});
			log(`[${project.slug}] ${summary.players.length} players, online: ${summary.server.online.length}`);
		} catch (err) {
			index.push({ ...entry, ok: false, updatedAt: new Date().toISOString() });
			log(`[${project.slug}] export failed:`, err.message);
		}
	}

	await writeJson(join(OUT_DIR, 'projects.json'), index);
	log(`run finished in ${Date.now() - started} ms`);
}

process.on('SIGTERM', () => process.exit(0));
process.on('SIGINT', () => process.exit(0));

await run().catch((err) => log('run failed:', err));
if (!ONCE) {
	setInterval(() => run().catch((err) => log('run failed:', err)), INTERVAL_SEC * 1000);
}
