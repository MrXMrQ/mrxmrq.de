// World downloads: packs a project's world into <OUT_DIR>/<slug>/<slug>-welt.zip.
// Player data (inventories, positions, stats, advancements), session.lock and the
// DistantHorizons LOD cache are left out. Requires the `zip` binary.

import { spawn } from 'node:child_process';
import { mkdir, rename, rm, stat } from 'node:fs/promises';
import { dirname, join } from 'node:path';

const fileName = (slug) => `${slug}-welt.zip`;

/** { file, size, updatedAt } of an existing download, or null. */
export async function downloadInfo(outDir, slug) {
	const info = await stat(join(outDir, slug, fileName(slug))).catch(() => null);
	return info ? { file: `${slug}/${fileName(slug)}`, size: info.size, updatedAt: info.mtime.toISOString() } : null;
}

export async function removeDownload(outDir, slug) {
	await rm(join(outDir, slug, fileName(slug)), { force: true });
}

function zip(args, cwd) {
	return new Promise((resolve, reject) => {
		const child = spawn('zip', args, { cwd, stdio: ['ignore', 'ignore', 'pipe'] });
		let stderr = '';
		child.stderr.on('data', (d) => (stderr += d));
		child.on('error', (err) =>
			reject(err.code === 'ENOENT' ? new Error('zip is not installed') : err)
		);
		child.on('close', (code) =>
			code === 0 ? resolve() : reject(new Error(`zip exited with ${code}: ${stderr.trim()}`))
		);
	});
}

const exists = (path) => stat(path).then(() => true, () => false);

/**
 * (Re)builds the world zip if it is missing or older than maxAgeMs. A frozen (archived)
 * project keeps an existing zip forever. Returns true if a new zip was written.
 */
export async function buildDownload({ slug, serverDir, level, outDir, maxAgeMs, frozen }) {
	const target = join(outDir, slug, fileName(slug));
	const info = await stat(target).catch(() => null);
	if (info && (frozen || Date.now() - info.mtimeMs < maxAgeMs)) return false;

	// Bukkit/Paper may keep nether and end next to the main world.
	const dirs = [];
	for (const dir of [level, `${level}_nether`, `${level}_the_end`]) {
		if (await exists(join(serverDir, dir))) dirs.push(dir);
	}
	if (!dirs.includes(level)) throw new Error(`world not found in ${serverDir}`);

	const exclude = [
		...dirs.flatMap((d) => [
			`${d}/players/*`,
			`${d}/playerdata/*`,
			`${d}/stats/*`,
			`${d}/advancements/*`,
			`${d}/session.lock`
		]),
		'*DistantHorizons.sqlite*'
	];

	const tmp = `${target}.tmp.zip`;
	await mkdir(dirname(target), { recursive: true });
	await rm(tmp, { force: true });
	try {
		// -1: region files are already compressed, favour speed
		await zip(['-r', '-q', '-1', '-X', tmp, ...dirs, '-x', ...exclude], serverDir);
		await rename(tmp, target);
	} finally {
		await rm(tmp, { force: true });
	}
	return true;
}
