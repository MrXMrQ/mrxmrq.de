/**
 * What happened in a Pixel-Ships game, in words and as changes between two states of the server:
 * the log line of an event, and which cells are new (they animate once), which sounds play and
 * whether it just became the own turn. Pure functions, tested in rules.test.ts.
 */

import { ABILITIES, label, shipName } from './rules.ts';
import type { GameView, LogEvent } from './types';
import { tr } from '../../i18n.ts';

export const OUT_TEXT = {
	get left() {
		return tr('hat aufgegeben', 'gave up');
	},
	get abandoned() {
		return tr('war zu lange nicht verbunden', 'was disconnected for too long');
	},
	get timeout() {
		return tr('hat die Zugzeit überschritten', 'ran out of turn time');
	}
};

const list = (cells: number[]) => cells.map(label).join(', ');

const segments = (n: number) => (n === 1 ? tr('1 Schiffsteil', '1 ship part') : tr(`${n} Schiffsteile`, `${n} ship parts`));

/** The own last action hit: the turn goes on (the server keeps it after every hit). */
export const again = (view: Pick<GameView, 'you' | 'turn' | 'log'>) => {
	const last = view.log.at(-1);
	return view.turn === view.you && !!last && last.seat === view.you && !!last.again;
};

/** The log line of an event, from the point of view of `you`. */
export function describe(e: LogEvent, view: Pick<GameView, 'you' | 'players'>): string {
	const mine = e.seat === view.you;
	const name_ = view.players[e.seat]?.name ?? '?';
	const who = mine ? tr('Du', 'You') : name_;
	// English verbs: "You fire", "Mia fires"
	const verb = (de: string, you: string, they: string) => tr(de, mine ? you : they);
	if (e.kind === 'out') return `${name_} ${OUT_TEXT[e.out ?? 'left']}.`;
	const sunk =
		(e.sunk?.length ? ` ${e.sunk.map(shipName).join(tr(' und ', ' and '))} ${tr('versenkt!', 'sunk!')}` : '') +
		(e.again ? tr(' Noch ein Zug.', ' Another turn.') : '');
	if (e.kind === 'shot') {
		const cell = e.cells?.[0] ?? 0;
		const result = e.hits?.length ? tr('Treffer!', 'Hit!') : tr('Wasser.', 'Water.');
		return `${who} ${verb('schießt auf', 'fire at', 'fires at')} ${label(cell)}: ${result}${sunk}`;
	}
	const a = e.ability ? ABILITIES[e.ability] : null;
	const name = a?.name ?? tr('Fähigkeit', 'ability');
	const uses = (what: string) => tr(`${who} setzt ${what} ein`, `${who} ${mine ? 'use' : 'uses'} ${what}`);
	if (a?.attack) {
		const hits = e.hits?.length ?? 0;
		return `${uses(name)}: ${hits ? tr(`${hits} Treffer`, hits === 1 ? '1 hit' : `${hits} hits`) : tr('nur Wasser', 'only water')}.${sunk}`;
	}
	if (e.ability === 'chart') return `${uses(tr('die Lagekarte', 'the sea chart'))}: ${tr('Schiffsteile je Zeile und Spalte.', 'ship parts per row and column.')}`;
	const found = e.found?.length ?? 0;
	const where = mine && found ? ` (${list(e.found ?? [])})` : '';
	return `${uses(name)}: ${found ? `${segments(found)} ${tr('gesichtet', 'sighted')}${where}` : tr('kein Schiffsteil gesichtet', 'no ship part sighted')}.`;
}

export interface Changes {
	/** the game began with this state */
	start: boolean;
	/** cells of the opponent's sea (sea) and of the own sea (own) that just changed */
	sea: number[];
	own: number[];
	/** sounds to play, in this order */
	sounds: ('fire' | 'hit' | 'miss' | 'sunk' | 'scan' | 'energy')[];
	/** energy the own new actions brought */
	energy: number;
	yourTurn: boolean;
	end: boolean;
}

/** What changed from `prev` to `next` (prev null: the first state of this page). */
export function compare(prev: GameView | null, next: GameView): Changes {
	const result: Changes = { start: false, sea: [], own: [], sounds: [], energy: 0, yourTurn: false, end: false };
	if (!prev || prev.id !== next.id) {
		result.start = next.turns === 0 && next.status === 'active';
		result.yourTurn = result.start && next.turn === next.you;
		return result;
	}
	const fresh = next.log.filter((e) => e.turn > prev.turns || (e.kind === 'out' && !prev.log.some((p) => p.kind === 'out')));
	for (const e of fresh) {
		if (e.kind === 'out') continue;
		const mine = e.seat === next.you;
		const cells = e.cells ?? [];
		(mine ? result.sea : result.own).push(...cells);
		const attack = e.kind === 'shot' || (e.ability ? ABILITIES[e.ability].attack : false);
		if (attack) {
			result.sounds.push('fire', e.hits?.length ? 'hit' : 'miss');
			if (e.sunk?.length) result.sounds.push('sunk');
		} else {
			result.sounds.push('scan');
		}
		if (mine && e.energy) {
			result.energy += e.energy;
			if (next.mode === 'tactics') result.sounds.push('energy');
		}
	}
	result.yourTurn = next.status === 'active' && next.turn === next.you && prev.turn !== next.you;
	result.end = prev.status === 'active' && next.status !== 'active';
	return result;
}
