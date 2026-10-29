import { SeatStore } from '../seats';
import { GameSocket } from '../socket.svelte';
import type { GameView, LobbyView } from './types';
import { tr } from '$lib/i18n';

/** Seat tokens of private games (guests and lobby hosts); accounts also sit down by their session. */
export const chessSeats = new SeatStore<string>('chess:seats');

export const playHref = (game: string) => `/games/chess/play/?game=${encodeURIComponent(game)}`;
export const tournamentHref = (id: string) => `/games/chess/tournament/?t=${encodeURIComponent(id)}`;
export const profileHref = (name: string) => `/games/chess/player/?name=${encodeURIComponent(name)}`;

/**
 * The WebSocket of one chess seat (or a tournament watcher): the lobby before the start, then the
 * game. `at` is when the last game state arrived, so the clocks can count down from there.
 */
export class ChessConnection extends GameSocket {
	game = $state<GameView | null>(null);
	lobby = $state<LobbyView | null>(null);
	at = $state(0);
	/** the game is over and no longer kept live: it is shown from /api/chess/games/<id> */
	finished = $state(false);

	onGame: (game: GameView, previous: GameView | null) => void = () => {};
	onRematch: (game: string) => void = () => {};

	constructor(
		readonly id: string,
		token: string | null
	) {
		super(`/api/chess/ws/game/${encodeURIComponent(id)}`, () => (token ? { token } : {}));
		this.onMessage = (msg) => {
			if (msg.type === 'lobby') {
				this.lobby = msg as unknown as LobbyView;
			} else if (msg.type === 'state') {
				const previous = this.game;
				this.game = msg.game as GameView;
				this.lobby = null;
				this.at = performance.now();
				this.onGame(this.game, previous);
			} else if (msg.type === 'rematch') {
				this.onRematch(String(msg.game));
			} else if (msg.type === 'closed' && msg.finished) {
				this.finished = true;
			} else if (msg.type === 'kicked') {
				this.end(tr('Der Host hat dich aus der Lobby genommen.', 'The host removed you from the lobby.'));
			}
		};
	}

	move(uci: string) {
		if (this.game) this.send({ type: 'move', uci, ply: this.game.position.ply });
	}
}
