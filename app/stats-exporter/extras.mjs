// "Noch mehr Zahlen" and favourites of a player. Unlike metrics (projects.json), these are
// fixed: they feed the player page and the fun facts. Values stay raw (ticks, cm, tenths of
// a heart point); `kind` tells the frontend how to format them.

import { PLACEABLE, statName } from './names.mjs';

const ns = (ids) => new Set(ids.map((id) => `minecraft:${id}`));

/** Passive and neutral creatures. */
const ANIMALS = ns([
	'allay', 'armadillo', 'axolotl', 'bat', 'bee', 'camel', 'cat', 'chicken', 'cod', 'cow', 'dolphin',
	'donkey', 'fox', 'frog', 'glow_squid', 'goat', 'happy_ghast', 'horse', 'llama', 'mooshroom',
	'mule', 'nautilus', 'ocelot', 'panda', 'parrot', 'pig', 'polar_bear', 'pufferfish', 'rabbit',
	'salmon', 'sheep', 'skeleton_horse', 'sniffer', 'squid', 'strider', 'tadpole', 'trader_llama',
	'tropical_fish', 'turtle', 'wolf', 'zombie_horse'
]);

/** Neither monster nor animal. */
const OTHERS = ns(['player', 'villager', 'wandering_trader', 'iron_golem', 'snow_golem', 'copper_golem']);

const isMonster = (id) => !ANIMALS.has(id) && !OTHERS.has(id);

/** Sum of a category, optionally only keys passing `test`. */
function sum(stats, category, test = () => true) {
	let total = 0;
	for (const [key, value] of Object.entries(stats[`minecraft:${category}`] ?? {})) {
		if (test(key)) total += value;
	}
	return total;
}

const custom = (...keys) => (stats) => keys.reduce((s, k) => s + (stats['minecraft:custom']?.[`minecraft:${k}`] ?? 0), 0);
const only = (category, ...keys) => {
	const set = ns(keys);
	return (stats) => sum(stats, category, (k) => set.has(k));
};

/** @type {{ id: string, label: string, kind: 'count'|'distance'|'time'|'damage', tone: string, value: (stats: object) => number }[]} */
export const EXTRAS = [
	{ id: 'placed', label: 'Blöcke gesetzt', kind: 'count', tone: 'gold', value: (s) => sum(s, 'used', (k) => PLACEABLE.has(k)) },
	{ id: 'animals', label: 'Tiere erledigt', kind: 'count', tone: 'grass', value: (s) => sum(s, 'killed', (k) => ANIMALS.has(k)) },
	{ id: 'crafted', label: 'Items hergestellt', kind: 'count', tone: 'lava', value: (s) => sum(s, 'crafted') },
	{ id: 'pickedUp', label: 'Items aufgehoben', kind: 'count', tone: 'diamond', value: (s) => sum(s, 'picked_up') },
	{ id: 'dropped', label: 'Items weggeworfen', kind: 'count', tone: 'dirt', value: (s) => sum(s, 'dropped') },
	{ id: 'broken', label: 'Werkzeuge verschlissen', kind: 'count', tone: 'redstone', value: (s) => sum(s, 'broken') },
	{ id: 'fish', label: 'Fische geangelt', kind: 'count', tone: 'sky', value: custom('fish_caught') },
	{ id: 'damageTaken', label: 'Schaden kassiert', kind: 'damage', tone: 'redstone', value: custom('damage_taken') },
	{ id: 'bred', label: 'Tiere gezüchtet', kind: 'count', tone: 'pink', value: custom('animals_bred') },
	{ id: 'trades', label: 'Handel mit Dorfbewohnern', kind: 'count', tone: 'emerald', value: custom('traded_with_villager') },
	{ id: 'raids', label: 'Raids gewonnen', kind: 'count', tone: 'lapis', value: custom('raid_win') },
	{ id: 'chests', label: 'Kisten geöffnet', kind: 'count', tone: 'dirt', value: custom('open_chest', 'open_barrel', 'open_shulker_box', 'open_enderchest') },
	{ id: 'enchanted', label: 'Items verzaubert', kind: 'count', tone: 'amethyst', value: custom('enchant_item') },
	{ id: 'sleep', label: 'Im Bett geschlafen', kind: 'count', tone: 'sky', value: custom('sleep_in_bed') },
	{ id: 'bells', label: 'Glocke geläutet', kind: 'count', tone: 'gold', value: custom('bell_ring') },
	{ id: 'cake', label: 'Kuchenstücke gegessen', kind: 'count', tone: 'pink', value: custom('eat_cake_slice') },
	{ id: 'noteblocks', label: 'Notenblöcke gespielt', kind: 'count', tone: 'amethyst', value: custom('play_noteblock') },
	{ id: 'pearls', label: 'Enderperlen geworfen', kind: 'count', tone: 'ender', value: only('used', 'ender_pearl') },
	{ id: 'fireworks', label: 'Raketen gezündet', kind: 'count', tone: 'redstone', value: only('used', 'firework_rocket') },
	{ id: 'debris', label: 'Antiken Schrott gefunden', kind: 'count', tone: 'dirt', value: only('mined', 'ancient_debris') },
	{ id: 'emeralds', label: 'Smaragderz abgebaut', kind: 'count', tone: 'emerald', value: only('mined', 'emerald_ore', 'deepslate_emerald_ore') },
	{ id: 'walked', label: 'Zu Fuß', kind: 'distance', tone: 'grass', value: custom('walk_one_cm', 'sprint_one_cm', 'crouch_one_cm') },
	{ id: 'swum', label: 'Geschwommen', kind: 'distance', tone: 'diamond', value: custom('swim_one_cm', 'walk_under_water_one_cm') },
	{ id: 'flown', label: 'Mit Elytren geflogen', kind: 'distance', tone: 'sky', value: custom('aviate_one_cm') },
	{ id: 'ridden', label: 'Geritten & gefahren', kind: 'distance', tone: 'lava', value: custom('horse_one_cm', 'boat_one_cm', 'minecart_one_cm', 'pig_one_cm', 'strider_one_cm', 'happy_ghast_one_cm') },
	{ id: 'fallen', label: 'Tiefe gefallen', kind: 'distance', tone: 'redstone', value: custom('fall_one_cm') },
	{ id: 'climbed', label: 'Geklettert', kind: 'distance', tone: 'grass', value: custom('climb_one_cm') },
	{ id: 'sneak', label: 'Geschlichen', kind: 'time', tone: 'ender', value: custom('sneak_time') },
	{ id: 'alive', label: 'Seit dem letzten Tod', kind: 'time', tone: 'gold', value: custom('time_since_death') }
];

/** Extra values of one player. */
export const extraValues = (stats) => Object.fromEntries(EXTRAS.map((e) => [e.id, e.value(stats)]));

/** Extra definitions as exposed to the frontend. */
export const publicExtras = () => EXTRAS.map(({ id, label, kind, tone }) => ({ id, label, kind, tone }));

const FAVOURITES = [
	{ id: 'mined', category: 'mined', test: () => true },
	{ id: 'placed', category: 'used', test: (k) => PLACEABLE.has(k) },
	{ id: 'killed', category: 'killed', test: isMonster },
	{ id: 'animals', category: 'killed', test: (k) => ANIMALS.has(k) },
	{ id: 'crafted', category: 'crafted', test: () => true },
	{ id: 'killedBy', category: 'killed_by', test: () => true }
];

/** Top entries per favourite list: { mined: [{ key, name, count }], … } */
export function favourites(stats, limit = 10) {
	return Object.fromEntries(
		FAVOURITES.map(({ id, category, test }) => {
			const full = `minecraft:${category}`;
			const top = Object.entries(stats[full] ?? {})
				.filter(([key, count]) => count > 0 && test(key))
				.sort((a, b) => b[1] - a[1])
				.slice(0, limit)
				.map(([key, count]) => ({ key, name: statName(full, key), count }));
			return [id, top];
		})
	);
}

/** German names for every key in a player's stats, per category. */
export function statNames(stats) {
	return Object.fromEntries(
		Object.entries(stats)
			.filter(([category]) => category !== 'minecraft:custom')
			.map(([category, values]) => [
				category,
				Object.fromEntries(Object.keys(values).map((key) => [key, statName(category, key)]))
			])
	);
}
