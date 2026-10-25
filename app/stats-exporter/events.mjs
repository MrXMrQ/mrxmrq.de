// Event feed of a project: advancements (from the advancement files, with their date),
// deaths (from the server logs) and first joins. Newest first.

/** Minecraft's "2026-10-11 16:07:17 +0200" → ISO; ISO stays. */
export function mcDateToIso(value) {
	const m = value?.match(/^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}:\d{2}) ([+-]\d{2})(\d{2})$/);
	const date = new Date(m ? `${m[1]}T${m[2]}${m[3]}:${m[4]}` : value);
	return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

const key = (e) => `${e.type}|${e.at}|${e.uuid}|${e.id ?? ''}`;

/** Marks the first player who got each advancement. */
export function markFirsts(events) {
	const first = new Map();
	for (const e of events) {
		if (e.type !== 'advancement') continue;
		const best = first.get(e.id);
		if (!best || e.at < best.at) first.set(e.id, e);
	}
	for (const e of first.values()) e.first = true;
}

/**
 * Merges new events with the previously exported ones. Deaths only exist in the logs, so
 * earlier deaths are kept even after old log files were deleted.
 */
export function mergeEvents(current, previous = [], limit = 300) {
	const seen = new Set(current.map(key));
	const kept = previous.filter((e) => e.type === 'death' && !seen.has(key(e)));
	return [...current, ...kept].sort((a, b) => (a.at < b.at ? 1 : a.at > b.at ? -1 : 0)).slice(0, limit);
}

/** Does the event involve the player (as actor, victim or killer)? */
export const involves = (e, uuid) => e.uuid === uuid || e.killer?.uuid === uuid;
