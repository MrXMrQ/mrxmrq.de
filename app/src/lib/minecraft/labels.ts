import { prettyId } from './format';

/** Stat categories in the order they are shown, with German labels. */
export const CATEGORY_LABELS: Record<string, string> = {
	'minecraft:custom': 'Allgemein',
	'minecraft:mined': 'Abgebaut',
	'minecraft:killed': 'Getötet',
	'minecraft:killed_by': 'Getötet von',
	'minecraft:crafted': 'Hergestellt',
	'minecraft:used': 'Benutzt',
	'minecraft:broken': 'Verbraucht',
	'minecraft:picked_up': 'Aufgesammelt',
	'minecraft:dropped': 'Fallen gelassen'
};

const CUSTOM_LABELS: Record<string, string> = {
	animals_bred: 'Tiere gezüchtet',
	aviate_one_cm: 'Mit Elytren geflogen',
	bell_ring: 'Glocken geläutet',
	boat_one_cm: 'Boot gefahren',
	clean_armor: 'Rüstungen gewaschen',
	clean_banner: 'Banner gewaschen',
	clean_shulker_box: 'Shulkerkisten gewaschen',
	climb_one_cm: 'Geklettert',
	crouch_one_cm: 'Geschlichen',
	damage_absorbed: 'Schaden absorbiert',
	damage_blocked_by_shield: 'Schaden mit Schild geblockt',
	damage_dealt: 'Schaden verteilt',
	damage_dealt_absorbed: 'Schaden verteilt (absorbiert)',
	damage_dealt_resisted: 'Schaden verteilt (widerstanden)',
	damage_resisted: 'Schaden widerstanden',
	damage_taken: 'Schaden erlitten',
	deaths: 'Tode',
	drop: 'Gegenstände fallen gelassen',
	eat_cake_slice: 'Kuchenstücke gegessen',
	enchant_item: 'Gegenstände verzaubert',
	fall_one_cm: 'Gefallen',
	fill_cauldron: 'Kessel befüllt',
	fish_caught: 'Fische gefangen',
	fly_one_cm: 'Geflogen',
	happy_ghast_one_cm: 'Mit Glücklichem Ghast geflogen',
	horse_one_cm: 'Geritten',
	inspect_dispenser: 'Werfer durchsucht',
	inspect_dropper: 'Spender durchsucht',
	inspect_hopper: 'Trichter durchsucht',
	interact_with_anvil: 'Amboss benutzt',
	interact_with_beacon: 'Leuchtfeuer benutzt',
	interact_with_blast_furnace: 'Schmelzofen benutzt',
	interact_with_brewingstand: 'Braustand benutzt',
	interact_with_campfire: 'Lagerfeuer benutzt',
	interact_with_cartography_table: 'Kartentisch benutzt',
	interact_with_crafting_table: 'Werkbank benutzt',
	interact_with_furnace: 'Ofen benutzt',
	interact_with_grindstone: 'Schleifstein benutzt',
	interact_with_lectern: 'Lesepult benutzt',
	interact_with_loom: 'Webstuhl benutzt',
	interact_with_smithing_table: 'Schmiedetisch benutzt',
	interact_with_smoker: 'Räucherofen benutzt',
	interact_with_stonecutter: 'Steinsäge benutzt',
	jump: 'Sprünge',
	leave_game: 'Spiel verlassen',
	minecart_one_cm: 'Lore gefahren',
	mob_kills: 'Mobs getötet',
	open_barrel: 'Fässer geöffnet',
	open_chest: 'Truhen geöffnet',
	open_enderchest: 'Endertruhen geöffnet',
	open_shulker_box: 'Shulkerkisten geöffnet',
	pig_one_cm: 'Schwein geritten',
	play_noteblock: 'Notenblöcke gespielt',
	play_record: 'Schallplatten abgespielt',
	play_time: 'Spielzeit',
	player_kills: 'Spieler getötet',
	pot_flower: 'Pflanzen eingetopft',
	raid_trigger: 'Überfälle ausgelöst',
	raid_win: 'Überfälle gewonnen',
	sleep_in_bed: 'Im Bett geschlafen',
	sneak_time: 'Geschlichen (Zeit)',
	sprint_one_cm: 'Gesprintet',
	strider_one_cm: 'Schreiter geritten',
	swim_one_cm: 'Geschwommen',
	talked_to_villager: 'Mit Dorfbewohnern gesprochen',
	target_hit: 'Zielblöcke getroffen',
	time_since_death: 'Seit dem letzten Tod',
	time_since_rest: 'Seit dem letzten Schlaf',
	total_world_time: 'Zeit in der Welt',
	traded_with_villager: 'Mit Dorfbewohnern gehandelt',
	trigger_trapped_chest: 'Redstone-Truhen ausgelöst',
	tune_noteblock: 'Notenblöcke gestimmt',
	use_cauldron: 'Wasser aus Kessel entnommen',
	walk_on_water_one_cm: 'Auf Wasser gelaufen',
	walk_one_cm: 'Gelaufen',
	walk_under_water_one_cm: 'Unter Wasser gelaufen'
};

/** Custom stats of mods, by full id. */
const MOD_LABELS: Record<string, string> = {
	'cobblemon:battles_fled': 'Aus Kämpfen geflohen',
	'cobblemon:battles_total': 'Pokémon-Kämpfe',
	'cobblemon:battles_won': 'Pokémon-Kämpfe gewonnen',
	'cobblemon:captured': 'Pokémon gefangen',
	'cobblemon:dex_entries': 'Pokédex-Einträge',
	'cobblemon:evolved': 'Pokémon entwickelt',
	'cobblemon:hatched': 'Pokémon geschlüpft',
	'cobblemon:level_up': 'Level-ups',
	'cobblemon:released': 'Pokémon freigelassen',
	'cobblemon:traded': 'Pokémon getauscht'
};

export function categoryLabel(id: string): string {
	return CATEGORY_LABELS[id] ?? prettyId(id);
}

export function customLabel(id: string): string {
	const key = id.startsWith('minecraft:') ? id.slice('minecraft:'.length) : null;
	return (key && CUSTOM_LABELS[key]) || MOD_LABELS[id] || prettyId(id);
}
