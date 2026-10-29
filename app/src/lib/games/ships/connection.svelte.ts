import { SeatStore } from '../seats';
import { GameSocket } from '../socket.svelte';
import type { AbilityId, CharacterId, Placed, Target } from './rules';
import type { GameView, LobbyView } from './types';
import { tr } from '$lib/i18n';

/** Seat tokens of lobbies and their games (guests and hosts); accounts also sit down by their session. */
export const shipsSeats = new SeatStore<string>('ships:seats');

export const playHref = (game: string) => `/games/pixel-ships/play/?game=${encodeURIComponent(game)}`;

/**
 * The WebSocket of one Pixel-Ships seat: the lobby before the start, then the game. `at` is when
 * the last game state arrived, so the reconnect countdown can run from there.
 */
export class ShipsConnection extends GameSocket {
	game = $state<GameView | null>(null);
	lobby = $state<LobbyView | null>(null);
	at = $state(0);
	/** the game is over and no longer kept live: it is shown from /api/ships/games/<id> */
	finished = $state(false);

	onGame: (game: GameView, previous: GameView | null) => void = () => {};
	onRematch: (lobby: string) => void = () => {};

	constructor(
		readonly id: string,
		token: string | null
	) {
		super(`/api/ships/ws/game/${encodeURIComponent(id)}`, () => (token ? { token } : {}));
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

	/** The guest's fleet and commander, ready to play (or not ready any more). */
	ready(ready: boolean, fleet: Placed[] | null, character: CharacterId | null) {
		this.send(ready ? { type: 'ready', ready, fleet, character } : { type: 'ready', ready });
	}

	start(fleet: Placed[], character: CharacterId | null) {
		this.send({ type: 'start', fleet, character });
	}

	/** One shot; names the version, so a double click is refused. */
	fire(cell: number) {
		if (this.game) this.send({ type: 'fire', v: this.game.version, cell });
	}

	ability(ability: AbilityId, target: Target) {
		if (this.game) this.send({ type: 'ability', v: this.game.version, ability, target });
	}
}
