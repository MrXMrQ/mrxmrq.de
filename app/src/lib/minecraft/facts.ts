// Fun facts ("Wusstest du?"). Each fact is a small recipe: it says which player it is about
// (the most extreme one or a random one that qualifies) and how the sentence reads.
//
// Nothing is computed up front: the engine draws a random recipe, computes it for exactly
// one player and only falls back to the next recipe if nobody qualifies. A shuffled bag
// makes sure every fact shows up once before any fact repeats.

import { fmtDistance, fmtDuration, fmtNumber } from './format';
import type { PlayerSummary, Summary } from './types';

/** A computed fact: `text` contains `{name}` where the player's name goes. */
export interface Fact {
	key: string;
	player: PlayerSummary;
	text: string;
}

interface Recipe {
	key: string;
	/** max: highest value wins, min: lowest wins, random: any player with a value */
	pick: 'max' | 'min' | 'random';
	/** the value for one player, or null if the fact does not apply to them */
	value: (p: PlayerSummary, ctx: Context) => number | null;
	text: (value: number, p: PlayerSummary, ctx: Context) => string;
	/** only if at least this many players have a value (comparisons need company) */
	minPlayers?: number;
}

interface Context {
	players: PlayerSummary[];
	total: (metric: string) => number;
}

// ----- helpers -----

const v = (p: PlayerSummary, id: string) => p.values[id] ?? 0;
const x = (p: PlayerSummary, id: string) => p.extra?.[id] ?? 0;
/** play time in seconds */
const secs = (p: PlayerSummary) => v(p, 'playtime') * 3600;
const n = (value: number) => fmtNumber(Math.round(value));
const times = (value: number) => (Math.round(value) === 1 ? 'einmal' : `${n(value)} Mal`);
/** only players with at least `hours` play time count for rates */
const played = (p: PlayerSummary, hours = 1) => v(p, 'playtime') >= hours;
const minutesIn = (p: PlayerSummary, from: number, to: number) =>
	(p.play?.hours ?? []).slice(from, to).reduce((a, b) => a + b, 0);
const minutesTotal = (p: PlayerSummary) => minutesIn(p, 0, 24);
/** the counted value, if it is at least `min` */
const atLeast = (value: number, min = 1) => (value >= min ? value : null);

const RECIPES: Recipe[] = [
	{
		key: 'deaths-often',
		pick: 'min',
		value: (p) => (v(p, 'deaths') >= 3 && played(p) ? secs(p) / v(p, 'deaths') : null),
		text: (s) => `{name} stirbt im Schnitt alle ${fmtDuration(s)}.`
	},
	{
		key: 'deaths-rare',
		pick: 'max',
		value: (p) => (v(p, 'deaths') >= 1 && played(p, 3) ? secs(p) / v(p, 'deaths') : null),
		text: (s) => `{name} überlebt zwischen zwei Toden im Schnitt ${fmtDuration(s)}.`
	},
	{
		key: 'deaths-none',
		pick: 'max',
		value: (p) => (v(p, 'deaths') === 0 && played(p) ? secs(p) : null),
		text: (s) => `{name} ist in ${fmtDuration(s)} Spielzeit noch kein einziges Mal gestorben.`
	},
	{
		key: 'diamonds-share',
		pick: 'max',
		minPlayers: 2,
		value: (p, c) => (c.total('diamonds') >= 10 && v(p, 'diamonds') > 0 ? v(p, 'diamonds') / c.total('diamonds') : null),
		text: (share) => `{name} hat ${Math.round(share * 100)} % aller Diamanten auf dem Server abgebaut.`
	},
	{
		key: 'builder',
		pick: 'max',
		value: (p) => (x(p, 'placed') > v(p, 'blocks') && x(p, 'placed') >= 100 ? x(p, 'placed') / Math.max(1, v(p, 'blocks')) : null),
		text: (_, p) => `{name} hat mehr Blöcke gesetzt als abgebaut: ${n(x(p, 'placed'))} zu ${n(v(p, 'blocks'))}.`
	},
	{
		key: 'digger',
		pick: 'max',
		value: (p) => (played(p) && v(p, 'blocks') > 0 ? v(p, 'blocks') / v(p, 'playtime') : null),
		text: (perHour) => `{name} baut im Schnitt ${n(perHour)} Blöcke pro Stunde ab.`
	},
	{
		key: 'jumpy',
		pick: 'min',
		value: (p) => (played(p) && v(p, 'jumps') >= 100 ? secs(p) / v(p, 'jumps') : null),
		text: (s) => `{name} springt im Schnitt alle ${fmtDuration(s)}. Boing.`
	},
	{
		key: 'hungry',
		pick: 'min',
		value: (p) => (played(p) && v(p, 'food') >= 10 ? secs(p) / v(p, 'food') : null),
		text: (s) => `{name} isst im Schnitt alle ${fmtDuration(s)} etwas.`
	},
	{
		key: 'fish-most',
		pick: 'max',
		minPlayers: 2,
		value: (p) => atLeast(x(p, 'fish'), 5),
		text: (count) => `{name} hat ${n(count)} Fische geangelt, mehr als alle anderen.`
	},
	{
		key: 'fish-none',
		pick: 'max',
		value: (p) => (x(p, 'fish') === 0 && played(p, 5) ? secs(p) : null),
		text: (s) => `{name} hat in ${fmtDuration(s)} Spielzeit noch keinen einzigen Fisch geangelt.`
	},
	{
		key: 'tank',
		pick: 'max',
		value: (p) => (v(p, 'deaths') >= 2 ? x(p, 'damageTaken') / 20 / v(p, 'deaths') : null),
		text: (hearts) => `{name} steckt pro Tod im Schnitt ${n(hearts)} Herzen Schaden ein.`
	},
	{
		key: 'totems',
		pick: 'max',
		value: (p) => atLeast(v(p, 'totems')),
		text: (count, p) =>
			v(p, 'deaths') > 0
				? `{name} hat ${n(count)} ${count === 1 ? 'Totem' : 'Totems'} verbraucht und ist trotzdem ${times(v(p, 'deaths'))} gestorben.`
				: `{name} hat ${n(count)} ${count === 1 ? 'Totem' : 'Totems'} verbraucht und ist noch nie gestorben.`
	},
	{
		key: 'animals-over-mobs',
		pick: 'max',
		value: (p) => (x(p, 'animals') > v(p, 'mobkills') - x(p, 'animals') && x(p, 'animals') >= 10 ? x(p, 'animals') : null),
		text: (count, p) => `{name} hat mehr Tiere als Monster erledigt: ${n(count)} zu ${n(v(p, 'mobkills') - count)}.`
	},
	{
		key: 'litterbug',
		pick: 'max',
		minPlayers: 2,
		value: (p) => atLeast(x(p, 'dropped'), 50),
		text: (count) => `{name} hat ${n(count)} Items weggeworfen, mehr als alle anderen.`
	},
	{
		key: 'collector',
		pick: 'max',
		value: (p) => atLeast(x(p, 'pickedUp'), 100),
		text: (count) => `{name} hat ${n(count)} Items aufgehoben. Alles meins.`
	},
	{
		key: 'crafter',
		pick: 'max',
		value: (p) => (played(p) && x(p, 'crafted') >= 50 ? x(p, 'crafted') / v(p, 'playtime') : null),
		text: (perHour) => `{name} stellt im Schnitt ${n(perHour)} Items pro Stunde her.`
	},
	{
		key: 'runner',
		pick: 'max',
		value: (p) => (v(p, 'deaths') >= 1 && v(p, 'distance') >= 1 ? (v(p, 'distance') * 100000) / v(p, 'deaths') : null),
		text: (cm) => `{name} schafft zwischen zwei Toden im Schnitt ${fmtDistance(cm)}.`
	},
	{
		key: 'raids',
		pick: 'max',
		value: (p) => atLeast(x(p, 'raids')),
		text: (count) => `{name} hat ${count === 1 ? 'einen Raid' : `${n(count)} Raids`} gewonnen. Das Dorf sagt danke.`
	},
	{
		key: 'top-block',
		pick: 'random',
		value: (p) => atLeast(p.fav?.mined?.count ?? 0, 50),
		text: (count, p) => `{name} hat allein ${n(count)} Mal ${p.fav!.mined!.name} abgebaut.`
	},
	{
		key: 'top-placed',
		pick: 'random',
		value: (p) => atLeast(p.fav?.placed?.count ?? 0, 50),
		text: (count, p) => `Lieblingsbaustoff von {name}: ${p.fav!.placed!.name}, schon ${n(count)} Mal gesetzt.`
	},
	{
		key: 'top-mob',
		pick: 'random',
		value: (p) => atLeast(p.fav?.killed?.count ?? 0, 10),
		text: (count, p) => `Lieblingsgegner von {name}: ${p.fav!.killed!.name}, ${n(count)} Mal erledigt.`
	},
	{
		key: 'top-animal',
		pick: 'random',
		value: (p) => atLeast(p.fav?.animals?.count ?? 0, 5),
		text: (count, p) => `{name} hat ${n(count)} Mal ${p.fav!.animals!.name} erledigt. Das Tierreich wird sich erinnern.`
	},
	{
		key: 'nemesis',
		pick: 'random',
		value: (p) => atLeast(p.fav?.killedBy?.count ?? 0, 2),
		text: (count, p) => `Erzfeind von {name}: ${p.fav!.killedBy!.name}. ${times(count)} hat er gewonnen.`
	},
	{
		key: 'top-crafted',
		pick: 'random',
		value: (p) => atLeast(p.fav?.crafted?.count ?? 0, 64),
		text: (count, p) => `{name} hat schon ${n(count)} Mal ${p.fav!.crafted!.name} hergestellt.`
	},
	{
		key: 'sneak',
		pick: 'max',
		value: (p) => atLeast(x(p, 'sneak') / 20, 600),
		text: (s) => `{name} ist insgesamt ${fmtDuration(s)} geschlichen. Unauffällig.`
	},
	{
		key: 'fallen',
		pick: 'max',
		value: (p) => atLeast(x(p, 'fallen'), 10000),
		text: (cm) => `{name} ist insgesamt ${fmtDistance(cm)} tief gefallen.`
	},
	{
		key: 'bells',
		pick: 'max',
		value: (p) => atLeast(x(p, 'bells'), 10),
		text: (count) => `{name} hat ${n(count)} Mal die Glocke geläutet. Die Dorfbewohner sind genervt.`
	},
	{
		key: 'chests',
		pick: 'min',
		value: (p) => (played(p) && x(p, 'chests') >= 20 ? secs(p) / x(p, 'chests') : null),
		text: (s) => `{name} öffnet im Schnitt alle ${fmtDuration(s)} eine Kiste.`
	},
	{
		key: 'trades',
		pick: 'max',
		value: (p) => atLeast(x(p, 'trades'), 10),
		text: (count) => `{name} hat ${n(count)} Mal mit Dorfbewohnern gehandelt.`
	},
	{
		key: 'enchanter',
		pick: 'max',
		value: (p) => atLeast(x(p, 'enchanted'), 5),
		text: (count) => `{name} hat ${n(count)} Items verzaubert. Hokuspokus.`
	},
	{
		key: 'breeder',
		pick: 'max',
		value: (p) => atLeast(x(p, 'bred'), 10),
		text: (count) => `{name} hat ${n(count)} Tiere gezüchtet. Die Farm läuft.`
	},
	{
		key: 'elytra',
		pick: 'max',
		value: (p) => atLeast(x(p, 'flown'), 100000),
		text: (cm) => `{name} ist ${fmtDistance(cm)} mit Elytren geflogen.`
	},
	{
		key: 'swimmer',
		pick: 'max',
		value: (p) => atLeast(x(p, 'swum'), 50000),
		text: (cm) => `{name} ist ${fmtDistance(cm)} geschwommen. Fast ein Fisch.`
	},
	{
		key: 'fireworks',
		pick: 'max',
		value: (p) => atLeast(x(p, 'fireworks'), 20),
		text: (count) => `{name} hat ${n(count)} Raketen gezündet.`
	},
	{
		key: 'debris',
		pick: 'max',
		value: (p) => atLeast(x(p, 'debris'), 4),
		text: (count) => `{name} hat ${n(count)} Antiken Schrott aus dem Nether gekratzt.`
	},
	{
		key: 'alive',
		pick: 'max',
		value: (p) => (v(p, 'deaths') > 0 ? atLeast(x(p, 'alive') / 20, 3600) : null),
		text: (s) => `{name} lebt seit ${fmtDuration(s)} Spielzeit, ohne zu sterben.`
	},
	{
		key: 'sleeper',
		pick: 'max',
		value: (p) => atLeast(x(p, 'sleep'), 10),
		text: (count) => `{name} hat ${n(count)} Mal im Bett geschlafen. Gute Nacht!`
	},
	{
		key: 'pvp',
		pick: 'max',
		value: (p) => atLeast(v(p, 'playerkills')),
		text: (count) => `{name} hat ${count === 1 ? 'schon einen Spieler' : `${n(count)} Spieler`} besiegt. Vorsicht!`
	},
	{
		key: 'advancements',
		pick: 'max',
		value: (p) => atLeast(v(p, 'advancements'), 10),
		text: (count) => `{name} hat schon ${n(count)} Fortschritte gesammelt.`
	},
	{
		key: 'playtime-share',
		pick: 'max',
		minPlayers: 2,
		value: (p, c) => (c.total('playtime') > 0 && v(p, 'playtime') > 0 ? v(p, 'playtime') / c.total('playtime') : null),
		text: (share) => `${Math.round(share * 100)} % der gesamten Spielzeit auf dem Server gehen auf das Konto von {name}.`
	},
	{
		key: 'night-owl',
		pick: 'max',
		value: (p) => {
			const total = minutesTotal(p);
			const night = minutesIn(p, 0, 6);
			return total >= 120 && night / total >= 0.1 ? night / total : null;
		},
		text: (share) => `{name} ist eine Nachteule: ${Math.round(share * 100)} % der Spielzeit liegen zwischen Mitternacht und 6 Uhr.`
	},
	{
		key: 'early-bird',
		pick: 'max',
		value: (p) => {
			const total = minutesTotal(p);
			const morning = minutesIn(p, 5, 10);
			return total >= 120 && morning / total >= 0.1 ? morning / total : null;
		},
		text: (share) => `{name} ist Frühaufsteher: ${Math.round(share * 100)} % der Spielzeit liegen vor 10 Uhr.`
	},
	{
		key: 'fav-hour',
		pick: 'random',
		value: (p) => {
			const hours = p.play?.hours ?? [];
			const best = Math.max(...hours, 0);
			return minutesTotal(p) >= 120 && best > 0 ? hours.indexOf(best) : null;
		},
		text: (hour) => `{name} zockt am liebsten zwischen ${hour} und ${(hour + 1) % 24} Uhr.`
	},
	{
		key: 'marathon',
		pick: 'max',
		value: (p) => atLeast(p.play?.longest ?? 0, 60),
		text: (min) => `Längste Session von {name}: ${fmtDuration(min * 60)} am Stück.`
	},
	{
		key: 'sessions',
		pick: 'random',
		value: (p) => atLeast(p.play?.sessions ?? 0, 5),
		text: (count, p) =>
			`{name} war schon ${n(count)} Mal auf dem Server, im Schnitt ${fmtDuration(minutesTotal(p) * 60 / count)} pro Besuch.`
	},
	{
		key: 'veteran',
		pick: 'min',
		minPlayers: 2,
		value: (p) => (p.firstSeen ? new Date(p.firstSeen).getTime() : null),
		text: (t) => `{name} war als Erstes auf dem Server: am ${new Date(t).toLocaleDateString('de-DE', { day: 'numeric', month: 'long' })}.`
	}
];

function compute(recipe: Recipe, ctx: Context): Fact | null {
	const candidates: [PlayerSummary, number][] = [];
	for (const p of ctx.players) {
		const value = recipe.value(p, ctx);
		if (value !== null && Number.isFinite(value)) candidates.push([p, value]);
	}
	if (!candidates.length || candidates.length < (recipe.minPlayers ?? 1)) return null;
	let chosen = candidates[0];
	if (recipe.pick === 'random') chosen = candidates[Math.floor(Math.random() * candidates.length)];
	else {
		for (const c of candidates) {
			if (recipe.pick === 'max' ? c[1] > chosen[1] : c[1] < chosen[1]) chosen = c;
		}
	}
	const [player, value] = chosen;
	return { key: recipe.key, player, text: recipe.text(value, player, ctx) };
}

function shuffled<T>(list: T[]): T[] {
	const copy = [...list];
	for (let i = copy.length - 1; i > 0; i--) {
		const j = Math.floor(Math.random() * (i + 1));
		[copy[i], copy[j]] = [copy[j], copy[i]];
	}
	return copy;
}

/**
 * Draws fun facts one at a time. `next()` returns a new fact (or null if no recipe applies
 * at all); `refresh()` recomputes the current fact with new data, keeping the same recipe.
 */
export class FactDeck {
	#bag: Recipe[] = [];
	#ctx: Context;
	#current: Recipe | null = null;
	#player: string | null = null;

	constructor(summary: Summary) {
		this.#ctx = FactDeck.context(summary);
	}

	static context(summary: Summary): Context {
		const totals = new Map<string, number>();
		return {
			players: summary.players,
			total: (metric) => {
				if (!totals.has(metric)) totals.set(metric, summary.players.reduce((s, p) => s + v(p, metric), 0));
				return totals.get(metric)!;
			}
		};
	}

	/**
	 * Swaps in fresh data (after a refresh) and recomputes the current fact for the same
	 * player, so the sentence only changes its numbers. Null if it no longer applies.
	 */
	update(summary: Summary): Fact | null {
		this.#ctx = FactDeck.context(summary);
		const recipe = this.#current;
		const player = summary.players.find((p) => p.uuid === this.#player);
		if (!recipe || !player) return null;
		const value = recipe.value(player, this.#ctx);
		if (value === null || !Number.isFinite(value)) return null;
		return { key: recipe.key, player, text: recipe.text(value, player, this.#ctx) };
	}

	next(): Fact | null {
		// at most one full round through all recipes
		for (let tries = 0; tries < RECIPES.length; tries++) {
			if (!this.#bag.length) {
				this.#bag = shuffled(RECIPES);
				// never the same recipe twice in a row across rounds
				if (this.#bag.length > 1 && this.#bag.at(-1) === this.#current) this.#bag.unshift(this.#bag.pop()!);
			}
			const recipe = this.#bag.pop()!;
			const fact = compute(recipe, this.#ctx);
			if (fact) {
				this.#current = recipe;
				this.#player = fact.player.uuid;
				return fact;
			}
		}
		return null;
	}
}
