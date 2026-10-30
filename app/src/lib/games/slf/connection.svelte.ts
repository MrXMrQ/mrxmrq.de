import { SeatStore } from '../seats';
import { GameSocket } from '../socket.svelte';
import type { GameView, LobbyView } from './types';
import { tr } from '$lib/i18n';

/** Seat tokens per room (guests and hosts); accounts also sit down by their session. */
export const slfSeats = new SeatStore<string>('slf:seats');

export const playHref = (room: string) => `/games/stadt-land-fluss/play/?game=${encodeURIComponent(room)}`;

/**
 * The WebSocket of one seat: the lobby before the start, then the game, and the lobby again after
 * "Nochmal spielen". `at` is when the last game state arrived, so the countdowns can run from there.
 */
export class SlfConnection extends GameSocket {
	game = $state<GameView | null>(null);
	lobby = $state<LobbyView | null>(null);
	at = $state(0);
	/** the room was closed (or this seat removed): the seat token is void */
	gone = $state(false);
	/** a lobby or game came over this connection (it was a seat, not a stranger) */
	seated = false;

	onGame: (game: GameView, previous: GameView | null) => void = () => {};

	constructor(
		readonly id: string,
		token: string | null
	) {
		super(`/api/slf/ws/${encodeURIComponent(id)}`, () => (token ? { token } : {}));
		this.onMessage = (msg) => {
			if (msg.type === 'lobby') {
				this.lobby = msg as unknown as LobbyView;
				this.game = null;
				this.seated = true;
			} else if (msg.type === 'state') {
				this.seated = true;
				const previous = this.game;
				this.game = msg.game as GameView;
				this.lobby = null;
				this.at = performance.now();
				this.onGame(this.game, previous);
			} else if (msg.type === 'closed') {
				this.lobby = null;
				if (msg.gone) this.gone = true;
			} else if (msg.type === 'kicked') {
				this.lobby = null;
				this.game = null;
				this.gone = true;
				this.end(tr('Der Host hat dich aus dem Spiel genommen.', 'The host removed you from the game.'));
			}
		};
	}
}
