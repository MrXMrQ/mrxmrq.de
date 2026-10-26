import './legacy';
import { SeatStore } from '../seats';
import { GameSocket } from '../socket.svelte';
import type { GameView, LobbyView } from './types';

/** Seat tokens of lobbies and their games (guests and hosts); accounts also sit down by their session. */
export const paschSeats = new SeatStore<string>('pasch:seats');

export const playHref = (game: string) => `/games/pixel-pasch/play/?game=${encodeURIComponent(game)}`;
export const tournamentHref = (id: string) => `/games/pixel-pasch/tournament/?t=${encodeURIComponent(id)}`;

/**
 * The WebSocket of one Pixel-Pasch seat (or a tournament watcher): the lobby before the start, then
 * the game. `at` is when the last game state arrived, so countdowns can run from there.
 */
export class PaschConnection extends GameSocket {
	game = $state<GameView | null>(null);
	lobby = $state<LobbyView | null>(null);
	at = $state(0);
	/** the game is over and no longer kept live: it is shown from /api/pasch/games/<id> */
	finished = $state(false);

	onGame: (game: GameView, previous: GameView | null) => void = () => {};
	onRematch: (lobby: string) => void = () => {};

	constructor(
		readonly id: string,
		token: string | null
	) {
		super(`/api/pasch/ws/game/${encodeURIComponent(id)}`, () => (token ? { token } : {}));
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
				this.end('Der Host hat dich aus der Lobby genommen.');
			}
		};
	}

	/** Rolls the dice that are not held; names the version, so a double click is refused. */
	roll(held: boolean[]) {
		if (this.game) this.send({ type: 'roll', v: this.game.version, held });
	}

	score(box: string) {
		if (this.game) this.send({ type: 'score', v: this.game.version, box });
	}

	tiebreak() {
		if (this.game) this.send({ type: 'tiebreak', v: this.game.version });
	}
}
