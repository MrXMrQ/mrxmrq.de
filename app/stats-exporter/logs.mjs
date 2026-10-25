// Reads a server's logs (logs/latest.log and logs/*.log.gz) for deaths, joins and leaves.
//
// Only lines of the server thread are looked at, and only these messages are used:
//   "<name> joined the game", "<name> left the game", "Stopping the server",
//   vanilla death messages (see names.mjs) and "UUID of player <name> is <uuid>".
// Chat, commands and connection details (IP addresses) are never read into the result.
//
// Two line formats exist:
//   vanilla/Paper/Fabric  [20:12:43] [Server thread/INFO]: …            (date from the file name)
//   Forge/NeoForge        [09May2026 20:12:43.743] [Server thread/INFO] [logger/]: …

import { readdir, readFile, stat } from 'node:fs/promises';
import { join } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { parseDeath } from './names.mjs';

const SHORT = /^\[(\d{2}):(\d{2}):(\d{2})\] \[([^\]]+)\/INFO\]: (.*)$/;
const LONG = /^\[(\d{2})([A-Z][a-z]{2})(\d{4}) (\d{2}):(\d{2}):(\d{2})(?:\.\d+)?\] \[([^\]]+)\/INFO\] \[[^\]]*\]: (.*)$/;
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const ARCHIVE = /^(\d{4})-(\d{2})-(\d{2})-(\d+)\.log\.gz$/;
const DAY = 86_400_000;

const JOIN = /^(\S{1,16}) joined the game$/;
const LEAVE = /^(\S{1,16}) left the game$/;
const STOP = /^(?:\[[^\]]*: )?Stopping (?:the )?server\]?$/;
const UUID = /^UUID of player (\S{1,16}) is ([0-9a-f-]{36})$/;

// ----- Time zones -----

/** Offset of `tz` from UTC at the given instant, in ms. */
function tzOffset(utcMs, tz) {
	const parts = Object.fromEntries(
		new Intl.DateTimeFormat('en-US', {
			timeZone: tz,
			hourCycle: 'h23',
			year: 'numeric',
			month: 'numeric',
			day: 'numeric',
			hour: 'numeric',
			minute: 'numeric',
			second: 'numeric'
		})
			.formatToParts(new Date(utcMs))
			.map((p) => [p.type, Number(p.value)])
	);
	return Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second) - utcMs;
}

/** Local wall-clock time (as if it were UTC) → real UTC ms. */
export function localToUtc(localMs, tz) {
	const guess = localMs - tzOffset(localMs, tz);
	return localMs - tzOffset(guess, tz);
}

/** Start of the local day of an instant, as local wall-clock ms. */
const localDay = (utcMs, tz) => {
	const local = utcMs + tzOffset(utcMs, tz);
	return local - (local % DAY);
};

// ----- Parsing one file -----

/**
 * Relevant records of one log file with local wall-clock times.
 * @returns {{ t: number, kind: 'join'|'leave'|'stop'|'uuid'|'msg', name?: string, uuid?: string, text?: string }[]}
 */
function parseLines(text, startDay) {
	const records = [];
	let day = startDay;
	let lastTod = -1;
	for (const line of text.split('\n')) {
		let t;
		let thread;
		let msg;
		const long = LONG.exec(line);
		if (long) {
			const month = MONTHS.indexOf(long[2]);
			t = Date.UTC(Number(long[3]), month, Number(long[1]), Number(long[4]), Number(long[5]), Number(long[6]));
			[thread, msg] = [long[7], long[8]];
		} else {
			const short = SHORT.exec(line);
			if (!short) continue;
			const tod = (Number(short[1]) * 3600 + Number(short[2]) * 60 + Number(short[3])) * 1000;
			if (tod < lastTod) day += DAY; // past midnight
			lastTod = tod;
			t = day + tod;
			[thread, msg] = [short[4], short[5]];
		}

		if (thread.startsWith('User Authenticator')) {
			const m = UUID.exec(msg);
			if (m) records.push({ t, kind: 'uuid', name: m[1], uuid: m[2] });
			continue;
		}
		if (thread !== 'Server thread') continue;
		if (msg.startsWith('System chat: ')) msg = msg.slice('System chat: '.length);

		let m;
		if ((m = JOIN.exec(msg))) records.push({ t, kind: 'join', name: m[1] });
		else if ((m = LEAVE.exec(msg))) records.push({ t, kind: 'leave', name: m[1] });
		else if (STOP.test(msg)) records.push({ t, kind: 'stop' });
		// possible death message: starts with a name, no chat/plugin prefix
		else if (/^[A-Za-z0-9_]{1,16} /.test(msg)) records.push({ t, kind: 'msg', text: msg });
	}
	return records;
}

/** How many times the time of day goes backwards (midnights) in a short-format log. */
function midnights(text) {
	let count = 0;
	let last = -1;
	for (const line of text.split('\n')) {
		const m = SHORT.exec(line);
		if (!m) continue;
		const tod = Number(m[1]) * 3600 + Number(m[2]) * 60 + Number(m[3]);
		if (tod < last) count++;
		last = tod;
	}
	return count;
}

// Archived logs never change: parse them once per exporter process.
const cache = new Map();

async function logFiles(dir) {
	const names = await readdir(dir).catch(() => []);
	const archives = names
		.map((name) => ({ name, m: ARCHIVE.exec(name) }))
		.filter((f) => f.m)
		.sort((a, b) => a.m.slice(1, 4).join('').localeCompare(b.m.slice(1, 4).join('')) || a.m[4] - b.m[4])
		.map(({ name, m }) => ({ path: join(dir, name), day: Date.UTC(m[1], m[2] - 1, m[3]), gz: true }));
	if (names.includes('latest.log')) archives.push({ path: join(dir, 'latest.log'), gz: false });
	return archives;
}

async function readLog(file, tz) {
	const info = await stat(file.path);
	const key = `${file.path}:${info.size}:${info.mtimeMs}`;
	if (file.gz && cache.has(key)) return cache.get(key);

	const raw = await readFile(file.path);
	const text = (file.gz ? gunzipSync(raw) : raw).toString('utf8');
	let day = file.day;
	if (!file.gz) {
		// latest.log: count back from the day it was last written
		day = localDay(info.mtimeMs, tz) - midnights(text) * DAY;
	}
	const result = { records: parseLines(text, day), end: file.gz ? null : info.mtimeMs };
	if (file.gz) cache.set(key, result);
	return result;
}

// ----- Aggregation -----

const hoursArray = () => Array.from({ length: 24 }, () => 0);

/** Adds a session (local wall-clock ms) to minutes-per-hour buckets. */
function addSession(stats, from, to) {
	if (to <= from) return;
	stats.sessions++;
	stats.longest = Math.max(stats.longest, Math.round((to - from) / 60000));
	for (let t = from; t < to; ) {
		const hourEnd = t - (t % 3_600_000) + 3_600_000;
		const end = Math.min(hourEnd, to);
		stats.hours[new Date(t).getUTCHours()] += (end - t) / 60000;
		t = end;
	}
}

/**
 * Reads all logs of a server.
 * @param {string} serverDir
 * @param {Map<string, string>} names uuid → current name
 * @param {string} tz time zone of the server's log timestamps
 */
export async function readLogs(serverDir, names, tz) {
	const files = await logFiles(join(serverDir, 'logs'));
	const parsed = [];
	for (const file of files) {
		try {
			parsed.push(await readLog(file, tz));
		} catch {
			// unreadable or truncated archive: skip it
		}
	}

	// name → uuid: current names plus every name a uuid ever logged in with
	const byName = new Map([...names].map(([uuid, name]) => [name, uuid]));
	for (const { records } of parsed) {
		for (const r of records) if (r.kind === 'uuid' && !byName.has(r.name)) byName.set(r.name, r.uuid);
	}
	const nameOf = (uuid) => names.get(uuid) ?? [...byName].find(([, u]) => u === uuid)?.[0] ?? uuid.slice(0, 8);

	const deaths = [];
	const firstJoin = new Map();
	const lastJoin = new Map();
	const play = new Map();
	const statsOf = (uuid) => {
		if (!play.has(uuid)) play.set(uuid, { hours: hoursArray(), sessions: 0, longest: 0 });
		return play.get(uuid);
	};
	const toIso = (local) => new Date(localToUtc(local, tz)).toISOString();

	for (const { records, end } of parsed) {
		const open = new Map(); // uuid → join time
		const closeAll = (t) => {
			for (const [uuid, from] of open) addSession(statsOf(uuid), from, t);
			open.clear();
		};
		let last = null;
		for (const r of records) {
			last = r.t;
			const uuid = r.name ? byName.get(r.name) : null;
			if (r.kind === 'join' && uuid) {
				if (!firstJoin.has(uuid)) firstJoin.set(uuid, r.t);
				lastJoin.set(uuid, r.t);
				if (!open.has(uuid)) open.set(uuid, r.t);
			} else if (r.kind === 'leave' && uuid && open.has(uuid)) {
				addSession(statsOf(uuid), open.get(uuid), r.t);
				open.delete(uuid);
			} else if (r.kind === 'stop') {
				closeAll(r.t);
			} else if (r.kind === 'msg') {
				const death = parseDeath(r.text, byName);
				if (!death) continue;
				const victim = byName.get(death.victim);
				const killer = death.killer ? byName.get(death.killer) : null;
				deaths.push({
					type: 'death',
					at: toIso(r.t),
					uuid: victim,
					name: nameOf(victim),
					killer: killer ? { uuid: killer, name: nameOf(killer) } : null,
					message: death.message
				});
			}
		}
		// end of file: a crash or the current, still running log
		if (last !== null) closeAll(end ? Math.max(last, end + tzOffset(end, tz)) : last);
	}

	const iso = (map) => new Map([...map].map(([uuid, t]) => [uuid, toIso(t)]));
	for (const s of play.values()) s.hours = s.hours.map((m) => Math.round(m));
	return { deaths, firstJoin: iso(firstJoin), lastJoin: iso(lastJoin), play };
}
