import { GameSocket } from '../socket.svelte';
import { st } from '$lib/server-text';

/**
 * Looking for a ranked game over /api/chess/ws/queue: searching (with the server's figures), an
 * offer to accept within a few seconds, then the game. Closing the page leaves the queue.
 */
export class RankedQueue {
	phase = $state<'idle' | 'searching' | 'offer' | 'accepted' | 'matched' | 'closed'>('idle');
	/** the server's figures and when they arrived (performance.now()) */
	status = $state<{ rating: number; waited: number; range: number; players: number; at: number } | null>(null);
	offer = $state<{ opponent: { name: string; rating: number }; until: number } | null>(null);
	/** why the search ended or started again (shown once) */
	notice = $state<string | null>(null);
	/** the new game, or a running one that keeps the account from searching */
	game = $state<string | null>(null);
	onFound: () => void = () => {};
	onMatched: (game: string) => void = () => {};

	private socket: GameSocket | null = null;

	get reconnecting() {
		return this.socket?.status === 'reconnecting';
	}

	start() {
		this.stop();
		this.phase = 'searching';
		this.notice = null;
		this.game = null;
		const socket = new GameSocket('/api/chess/ws/queue');
		socket.onMessage = (msg) => {
			if (msg.type === 'queue') {
				this.status = { ...(msg as unknown as { rating: number; waited: number; range: number; players: number }), at: performance.now() };
				if (this.phase !== 'offer' && this.phase !== 'accepted') this.phase = 'searching';
			} else if (msg.type === 'offer') {
				this.offer = { opponent: msg.opponent as { name: string; rating: number }, until: performance.now() + Number(msg.deadline) };
				this.phase = 'offer';
				this.onFound();
			} else if (msg.type === 'accepted') {
				this.phase = 'accepted';
			} else if (msg.type === 'requeued') {
				this.offer = null;
				this.phase = 'searching';
				this.notice = st(String(msg.reason));
			} else if (msg.type === 'matched') {
				socket.end('matched');
				this.game = String(msg.game);
				this.phase = 'matched';
				this.onMatched(this.game);
			} else if (msg.type === 'closed') {
				this.offer = null;
				this.phase = 'closed';
				this.notice = st(String(msg.reason));
				this.game = msg.game ? String(msg.game) : null;
			}
		};
		socket.connect();
		this.socket = socket;
	}

	accept() {
		this.socket?.send({ type: 'accept' });
	}

	decline() {
		this.socket?.send({ type: 'decline' });
	}

	stop() {
		this.socket?.disconnect();
		this.socket = null;
		this.phase = 'idle';
		this.offer = null;
		this.status = null;
	}
}
