import { tr } from '$lib/i18n';
import { prettyId } from './format';

/** Stat categories in the order they are shown, with [German, English] labels. */
const CATEGORY_LABELS: Record<string, [string, string]> = {
	'minecraft:custom': ['Allgemein', 'General'],
	'minecraft:mined': ['Abgebaut', 'Mined'],
	'minecraft:killed': ['Getötet', 'Killed'],
	'minecraft:killed_by': ['Getötet von', 'Killed by'],
	'minecraft:crafted': ['Hergestellt', 'Crafted'],
	'minecraft:used': ['Benutzt', 'Used'],
	'minecraft:broken': ['Verbraucht', 'Broken'],
	'minecraft:picked_up': ['Aufgesammelt', 'Picked up'],
	'minecraft:dropped': ['Fallen gelassen', 'Dropped']
};

const CUSTOM_LABELS: Record<string, [string, string]> = {
	animals_bred: ['Tiere gezüchtet', 'Animals bred'],
	aviate_one_cm: ['Mit Elytren geflogen', 'Distance by elytra'],
	bell_ring: ['Glocken geläutet', 'Bells rung'],
	boat_one_cm: ['Boot gefahren', 'Distance by boat'],
	clean_armor: ['Rüstungen gewaschen', 'Armour pieces cleaned'],
	clean_banner: ['Banner gewaschen', 'Banners cleaned'],
	clean_shulker_box: ['Shulkerkisten gewaschen', 'Shulker boxes cleaned'],
	climb_one_cm: ['Geklettert', 'Distance climbed'],
	crouch_one_cm: ['Geschlichen', 'Distance crouched'],
	damage_absorbed: ['Schaden absorbiert', 'Damage absorbed'],
	damage_blocked_by_shield: ['Schaden mit Schild geblockt', 'Damage blocked by shield'],
	damage_dealt: ['Schaden verteilt', 'Damage dealt'],
	damage_dealt_absorbed: ['Schaden verteilt (absorbiert)', 'Damage dealt (absorbed)'],
	damage_dealt_resisted: ['Schaden verteilt (widerstanden)', 'Damage dealt (resisted)'],
	damage_resisted: ['Schaden widerstanden', 'Damage resisted'],
	damage_taken: ['Schaden erlitten', 'Damage taken'],
	deaths: ['Tode', 'Deaths'],
	drop: ['Gegenstände fallen gelassen', 'Items dropped'],
	eat_cake_slice: ['Kuchenstücke gegessen', 'Cake slices eaten'],
	enchant_item: ['Gegenstände verzaubert', 'Items enchanted'],
	fall_one_cm: ['Gefallen', 'Distance fallen'],
	fill_cauldron: ['Kessel befüllt', 'Cauldrons filled'],
	fish_caught: ['Fische gefangen', 'Fish caught'],
	fly_one_cm: ['Geflogen', 'Distance flown'],
	happy_ghast_one_cm: ['Mit Glücklichem Ghast geflogen', 'Distance by happy ghast'],
	horse_one_cm: ['Geritten', 'Distance by horse'],
	inspect_dispenser: ['Werfer durchsucht', 'Dispensers searched'],
	inspect_dropper: ['Spender durchsucht', 'Droppers searched'],
	inspect_hopper: ['Trichter durchsucht', 'Hoppers searched'],
	interact_with_anvil: ['Amboss benutzt', 'Interactions with anvil'],
	interact_with_beacon: ['Leuchtfeuer benutzt', 'Interactions with beacon'],
	interact_with_blast_furnace: ['Schmelzofen benutzt', 'Interactions with blast furnace'],
	interact_with_brewingstand: ['Braustand benutzt', 'Interactions with brewing stand'],
	interact_with_campfire: ['Lagerfeuer benutzt', 'Interactions with campfire'],
	interact_with_cartography_table: ['Kartentisch benutzt', 'Interactions with cartography table'],
	interact_with_crafting_table: ['Werkbank benutzt', 'Interactions with crafting table'],
	interact_with_furnace: ['Ofen benutzt', 'Interactions with furnace'],
	interact_with_grindstone: ['Schleifstein benutzt', 'Interactions with grindstone'],
	interact_with_lectern: ['Lesepult benutzt', 'Interactions with lectern'],
	interact_with_loom: ['Webstuhl benutzt', 'Interactions with loom'],
	interact_with_smithing_table: ['Schmiedetisch benutzt', 'Interactions with smithing table'],
	interact_with_smoker: ['Räucherofen benutzt', 'Interactions with smoker'],
	interact_with_stonecutter: ['Steinsäge benutzt', 'Interactions with stonecutter'],
	jump: ['Sprünge', 'Jumps'],
	leave_game: ['Spiel verlassen', 'Games quit'],
	minecart_one_cm: ['Lore gefahren', 'Distance by minecart'],
	mob_kills: ['Mobs getötet', 'Mob kills'],
	open_barrel: ['Fässer geöffnet', 'Barrels opened'],
	open_chest: ['Truhen geöffnet', 'Chests opened'],
	open_enderchest: ['Endertruhen geöffnet', 'Ender chests opened'],
	open_shulker_box: ['Shulkerkisten geöffnet', 'Shulker boxes opened'],
	pig_one_cm: ['Schwein geritten', 'Distance by pig'],
	play_noteblock: ['Notenblöcke gespielt', 'Note blocks played'],
	play_record: ['Schallplatten abgespielt', 'Music discs played'],
	play_time: ['Spielzeit', 'Time played'],
	player_kills: ['Spieler getötet', 'Player kills'],
	pot_flower: ['Pflanzen eingetopft', 'Plants potted'],
	raid_trigger: ['Überfälle ausgelöst', 'Raids triggered'],
	raid_win: ['Überfälle gewonnen', 'Raids won'],
	sleep_in_bed: ['Im Bett geschlafen', 'Times slept in a bed'],
	sneak_time: ['Geschlichen (Zeit)', 'Sneak time'],
	sprint_one_cm: ['Gesprintet', 'Distance sprinted'],
	strider_one_cm: ['Schreiter geritten', 'Distance by strider'],
	swim_one_cm: ['Geschwommen', 'Distance swum'],
	talked_to_villager: ['Mit Dorfbewohnern gesprochen', 'Talked to villagers'],
	target_hit: ['Zielblöcke getroffen', 'Targets hit'],
	time_since_death: ['Seit dem letzten Tod', 'Since last death'],
	time_since_rest: ['Seit dem letzten Schlaf', 'Since last rest'],
	total_world_time: ['Zeit in der Welt', 'Time with world open'],
	traded_with_villager: ['Mit Dorfbewohnern gehandelt', 'Traded with villagers'],
	trigger_trapped_chest: ['Redstone-Truhen ausgelöst', 'Trapped chests triggered'],
	tune_noteblock: ['Notenblöcke gestimmt', 'Note blocks tuned'],
	use_cauldron: ['Wasser aus Kessel entnommen', 'Water taken from cauldron'],
	walk_on_water_one_cm: ['Auf Wasser gelaufen', 'Distance walked on water'],
	walk_one_cm: ['Gelaufen', 'Distance walked'],
	walk_under_water_one_cm: ['Unter Wasser gelaufen', 'Distance walked under water']
};

/** Custom stats of mods, by full id. */
const MOD_LABELS: Record<string, [string, string]> = {
	'cobblemon:battles_fled': ['Aus Kämpfen geflohen', 'Battles fled'],
	'cobblemon:battles_total': ['Pokémon-Kämpfe', 'Pokémon battles'],
	'cobblemon:battles_won': ['Pokémon-Kämpfe gewonnen', 'Pokémon battles won'],
	'cobblemon:captured': ['Pokémon gefangen', 'Pokémon caught'],
	'cobblemon:dex_entries': ['Pokédex-Einträge', 'Pokédex entries'],
	'cobblemon:evolved': ['Pokémon entwickelt', 'Pokémon evolved'],
	'cobblemon:hatched': ['Pokémon geschlüpft', 'Pokémon hatched'],
	'cobblemon:level_up': ['Level-ups', 'Level-ups'],
	'cobblemon:released': ['Pokémon freigelassen', 'Pokémon released'],
	'cobblemon:traded': ['Pokémon getauscht', 'Pokémon traded']
};

const both = (pair: [string, string] | undefined) => (pair ? tr(pair[0], pair[1]) : undefined);

export function categoryLabel(id: string): string {
	return both(CATEGORY_LABELS[id]) ?? prettyId(id);
}

export function customLabel(id: string): string {
	const key = id.startsWith('minecraft:') ? id.slice('minecraft:'.length) : null;
	return (key && both(CUSTOM_LABELS[key])) || both(MOD_LABELS[id]) || prettyId(id);
}
