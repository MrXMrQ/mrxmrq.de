/** Texts of the Gamecenter that several parts share, in both languages. */

import { GAMES } from '$lib/games';
import { i18n, locale, tr } from '$lib/i18n';
import type { Quest, Rarity } from './types';

/** A quest's own text ([German, English] from the API) in the current language. */
export const pick = (pair: [string, string] | string[]) => (i18n.lang === 'en' ? pair[1] : pair[0]);

export const coins = (n: number) => n.toLocaleString(locale());

/**
 * At most five characters, for places with a fixed width (the header): 9.999, then 16,1k, 125k,
 * 1,2M. The full number goes in the title.
 */
export function coinsShort(n: number): string {
	const one = (x: number) => x.toLocaleString(locale(), { maximumFractionDigits: 1 });
	if (n < 10_000) return coins(n);
	if (n < 100_000) return `${one(Math.floor(n / 100) / 10)}k`;
	if (n < 1_000_000) return `${Math.floor(n / 1000)}k`;
	if (n < 10_000_000) return `${one(Math.floor(n / 100_000) / 10)}M`;
	return `${Math.floor(n / 1_000_000)}M`;
}

/** "12 Coins", "1 Coin" */
export const coinsLabel = (n: number) => `${coins(n)} ${Math.abs(n) === 1 ? 'Coin' : 'Coins'}`;

export const RARITY_TONE: Record<Rarity, string> = {
	common: 'grass',
	rare: 'diamond',
	epic: 'amethyst',
	legendary: 'gold'
};

export function rarityName(rarity: Rarity): string {
	return {
		common: tr('Gewöhnlich', 'Common'),
		rare: tr('Selten', 'Rare'),
		epic: tr('Episch', 'Epic'),
		legendary: tr('Legendär', 'Legendary')
	}[rarity];
}

/** What a line of a reward is for. */
export function lineName(id: string): string {
	const names: Record<string, [string, string]> = {
		base: ['Gelöst', 'Solved'],
		played: ['Bis zum Ende gespielt', 'Played to the end'],
		speed: ['Tempo-Bonus', 'Speed bonus'],
		clean: ['Ohne Fehler und Hilfe', 'No mistakes, no help'],
		tries: ['Wenige Versuche', 'Few guesses'],
		score: ['Punkte', 'Points'],
		best: ['Neuer persönlicher Rekord', 'New personal best'],
		match: ['Match gespielt', 'Match played'],
		win: ['Sieg', 'Win'],
		draw: ['Remis', 'Draw'],
		limit: ['Tageslimit erreicht', 'Daily limit reached'],
		place1: ['Turniersieg', 'Tournament win'],
		place2: ['Turnier: Platz 2', 'Tournament: 2nd place']
	};
	const pair = names[id];
	return pair ? tr(pair[0], pair[1]) : id;
}

/** Name, tone and icon of a quest group (a game, multiplayer, general). */
export function groupInfo(group: string): { name: string; tone: string; icon: string } {
	const game = GAMES.find((g) => g.id === group);
	if (game) return { name: game.name, tone: game.tone, icon: game.icon };
	if (group === 'multiplayer') return { name: tr('Mehrspieler', 'Multiplayer'), tone: 'emerald', icon: 'controller' };
	return { name: tr('Allgemein', 'General'), tone: 'gold', icon: 'star' };
}

export const GROUP_ORDER = ['general', 'wordle', 'sudoku', 'puzzles', 'pixelsweeper', 'snake', 'multiplayer', 'chess', 'pixel-pasch', 'pixel-ships'];

/** What a booking was for, in one line. */
export function bookingName(kind: string, detail: Record<string, any>, quest?: Quest): string {
	if (kind.startsWith('play:')) {
		const game = GAMES.find((g) => g.id === kind.slice(5));
		return game ? game.name : kind.slice(5);
	}
	if (kind === 'quest') return quest ? pick(quest.name) : tr('Quest', 'Quest');
	if (kind === 'tournament') return tr(`Turnier: Platz ${detail.place}`, `Tournament: place ${detail.place}`);
	const game = GAMES.find((g) => g.id === detail.game)?.name ?? detail.game;
	if (kind === 'stake') return tr(`${game}: Einsatz`, `${game}: stake`);
	if (kind === 'pot') return tr(`${game}: Pot gewonnen`, `${game}: pot won`);
	if (kind === 'stake-back') return tr(`${game}: Einsatz zurück`, `${game}: stake back`);
	if (kind === 'slot-bet') return 'Pixel-Bandit: ' + tr('Einsatz', 'bet');
	if (kind === 'slot-win') return 'Pixel-Bandit: ' + tr('Gewinn', 'win');
	if (kind === 'pasch-roll') return tr('Pixel-Pasch gewürfelt', 'Pixel-Pasch rolled');
	if (kind === 'daily') return tr(`Daily Coins, Tag ${detail.streak}`, `Daily Coins, day ${detail.streak}`);
	if (kind === 'giga-bet') return 'Giga Pixel-Bandit: ' + tr('Einsatz', 'bet');
	if (kind === 'giga-win') return 'Giga Pixel-Bandit: ' + (detail.free ? tr(`Gewinn mit ${detail.free} Freispielen`, `win with ${detail.free} free spins`) : tr('Gewinn', 'win'));
	if (kind === 'giga-risk') return 'Giga Pixel-Bandit: ' + tr('riskiert', 'risked');
	if (kind === 'giga-double') return 'Giga Pixel-Bandit: ' + tr('verdoppelt', 'doubled');
	if (kind === 'rl-bet') return tr(`Pixel-Roulette: Einsatz (Zahl ${detail.number})`, `Pixel-Roulette: bet (number ${detail.number})`);
	if (kind === 'rl-win') return tr(`Pixel-Roulette: Gewinn auf ${detail.number}`, `Pixel-Roulette: win on ${detail.number}`);
	if (kind === 'bj-bet') {
		const what: Record<string, [string, string]> = {
			double: ['Pixel-Jack: verdoppelt', 'Pixel-Jack: doubled'],
			split: ['Pixel-Jack: geteilt', 'Pixel-Jack: split'],
			insure: ['Pixel-Jack: Versicherung', 'Pixel-Jack: insurance']
		};
		const pair = what[detail.what] ?? ['Pixel-Jack: Einsatz', 'Pixel-Jack: bet'];
		return tr(pair[0], pair[1]);
	}
	if (kind === 'bj-win') {
		if (detail.label === 'blackjack') return 'Pixel-Jack: Blackjack!';
		if (detail.label === 'push') return tr('Pixel-Jack: Einsatz zurück', 'Pixel-Jack: bet back');
		return tr('Pixel-Jack: Gewinn', 'Pixel-Jack: win');
	}
	return kind;
}

/** "vor 3 Min." / "3 min ago", then the date */
export function ago(ms: number, now = Date.now()): string {
	const s = Math.max(0, Math.round((now - ms) / 1000));
	if (s < 60) return tr('gerade eben', 'just now');
	const m = Math.round(s / 60);
	if (m < 60) return tr(`vor ${m} Min.`, `${m} min ago`);
	const h = Math.round(m / 60);
	if (h < 24) return tr(`vor ${h} Std.`, `${h} h ago`);
	return new Date(ms).toLocaleDateString(locale(), { day: 'numeric', month: 'short' });
}

export const fmtDate = (ms: number) => new Date(ms).toLocaleDateString(locale(), { day: 'numeric', month: 'short', year: 'numeric' });
