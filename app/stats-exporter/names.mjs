// German names of blocks, items, entities and advancements, plus translation of the
// English death messages servers write into their logs. Data: minecraft-de.json, generated
// by scripts/build-mc-lang.mjs.

import { readFileSync } from 'node:fs';

const lang = JSON.parse(readFileSync(new URL('./minecraft-de.json', import.meta.url), 'utf8'));

const bare = (id) => (id.startsWith('minecraft:') ? id.slice('minecraft:'.length) : id);

/** "create:andesite_alloy" → "Andesite Alloy" for ids without a translation (mods). */
export function prettyId(id) {
	const name = id.includes(':') ? id.slice(id.indexOf(':') + 1) : id;
	return name
		.split(/[_/]/)
		.filter(Boolean)
		.map((w) => w[0].toUpperCase() + w.slice(1))
		.join(' ');
}

/** Name of a block (mined stats use block ids). */
export const blockName = (id) => lang.blocks[bare(id)] ?? lang.items[bare(id)] ?? prettyId(id);

/** Name of an item (crafted, used, picked up, …); blocks as items use the block name. */
export const itemName = (id) => lang.items[bare(id)] ?? lang.blocks[bare(id)] ?? prettyId(id);

export const entityName = (id) => lang.entities[bare(id)] ?? prettyId(id);

/** Name for a key of a stat category. */
export function statName(category, key) {
	if (category === 'minecraft:mined') return blockName(key);
	if (category === 'minecraft:killed' || category === 'minecraft:killed_by') return entityName(key);
	return itemName(key);
}

/** Advancement display info, or null if it is not announced in chat (roots, recipes, mods). */
export function advancementInfo(id) {
	return id.startsWith('minecraft:') ? (lang.advancements[bare(id)] ?? null) : null;
}

/** Ids that count as placeable blocks for "Blöcke gesetzt". */
export const PLACEABLE = new Set(lang.placeable.map((id) => `minecraft:${id}`));

// ----- Death messages -----

const escape = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

/**
 * Templates as regexes, the most specific (most literal text) first, so
 * "%1$s was slain by %2$s using %3$s" wins over "%1$s was slain by %2$s".
 */
const DEATHS = lang.deaths
	.map(([en, de]) => {
		const slots = [];
		const source = en
			.split(/(%\d\$s)/)
			.map((part) => {
				const slot = part.match(/^%(\d)\$s$/);
				if (!slot) return escape(part);
				slots.push(Number(slot[1]));
				return '(.+?)';
			})
			.join('');
		return { re: new RegExp(`^${source}$`), slots, de, literal: en.replace(/%\d\$s/g, '').length };
	})
	.sort((a, b) => b.literal - a.literal);

/** Mob name from a death message ("Skeleton") → German; players and named mobs stay. */
function translateKiller(name) {
	const id = lang.entityIds[name];
	return id ? (lang.entities[id] ?? name) : name;
}

/** "[Diamond Sword]" → "[Diamantschwert]"; renamed items stay as they are. */
function translateItem(text) {
	const inner = text.match(/^\[(.+)\]$/)?.[1];
	const id = inner && lang.itemIds[inner];
	return id ? `[${lang.items[id] ?? lang.blocks[id] ?? inner}]` : text;
}

/**
 * Parses an English death message. Returns null unless it matches a vanilla template whose
 * victim is a known player (so chat lines and mod messages are never picked up).
 *
 * @param {string} message e.g. "DunkleMelone was slain by Zombie"
 * @param {Map<string, string>} players player name → uuid
 * @returns {{ victim: string, killer: string | null, message: string } | null}
 */
export function parseDeath(message, players) {
	for (const t of DEATHS) {
		const m = message.match(t.re);
		if (!m) continue;
		const args = {};
		t.slots.forEach((slot, i) => (args[slot] = m[i + 1]));
		if (!players.has(args[1])) continue;
		const killer = args[2] ?? null;
		const de = t.de.replace(/%(\d)\$s/g, (_, n) => {
			const value = args[n] ?? '';
			if (n === '2' && !players.has(value)) return translateKiller(value);
			if (n === '3') return translateItem(value);
			return value;
		});
		return { victim: args[1], killer: killer && players.has(killer) ? killer : null, message: de };
	}
	return null;
}
