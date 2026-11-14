import { GameSocket } from '$lib/games/socket.svelte';
import { tr } from '$lib/i18n';
import type { RlState } from '../types';

export const tableHref = (id: string) => `/gamecenter/roulette/tisch/?t=${encodeURIComponent(id)}`;

/**
 * The WebSocket of one seat at a Pixel-Roulette table (accounts only: the session says who it is).
 * `at` is when the last state arrived, so the countdown runs from there.
 */
export class RouletteConnection extends GameSocket {
	state = $state<RlState | null>(null);
	at = $state(0);
	/** the table was closed or this seat left: back to the hub */
	gone = $state(false);

	onState: (state: RlState, previous: RlState | null) => void = () => {};
	/** the server refused something (bets over the balance, too late): the table takes its bets back */
	onRefused: () => void = () => {};

	constructor(readonly id: string) {
		super(`/api/roulette/ws/${encodeURIComponent(id)}`, null);
		this.onMessage = (msg) => {
			if (msg.type === 'state') {
				const previous = this.state;
				this.state = msg as unknown as RlState;
				this.at = performance.now();
				this.onState(this.state, previous);
			} else if (msg.type === 'error') {
				this.onRefused();
			} else if (msg.type === 'closed') {
				if (msg.gone) this.gone = true;
			} else if (msg.type === 'kicked') {
				this.gone = true;
				this.end(tr('Der Host hat dich vom Tisch genommen.', 'The host removed you from the table.'));
			}
		};
	}
}
