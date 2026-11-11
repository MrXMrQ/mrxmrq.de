/**
 * The WebSocket of a multiplayer game (Pixel-Quiz, Schach): sends a hello first (who this is),
 * hands every message on, and reconnects after a dropped connection with growing pauses. A ping
 * every 25 s keeps it open through Cloudflare, which closes silent WebSockets after about 100 s.
 * A `closed` message from the server (or `end()`) stops it for good: no more reconnects.
 * The server's German refusals and reasons are translated on arrival (st).
 */

import { st } from '$lib/server-text';

export class GameSocket {
	status = $state<'connecting' | 'open' | 'reconnecting' | 'closed'>('connecting');
	/** why the room ended for this connection; then no more reconnects */
	closed = $state<string | null>(null);
	/** the last refusal of the server, shown for a few seconds */
	error = $state<string | null>(null);

	onMessage: (msg: Record<string, unknown>) => void = () => {};

	private socket: WebSocket | null = null;
	private attempts = 0;
	private stopped = false;
	private ping: ReturnType<typeof setInterval> | undefined;
	private errorTimer: ReturnType<typeof setTimeout> | undefined;
	/** the game's end was seen: the Gamecenter has been told once (coins, quests) */
	private ended = false;

	constructor(
		private readonly path: string,
		private readonly hello: (() => Record<string, unknown>) | null = null
	) {}

	connect() {
		const protocol = location.protocol === 'https:' ? 'wss' : 'ws';
		const socket = new WebSocket(`${protocol}://${location.host}${this.path}`);
		this.socket = socket;
		socket.onopen = () => {
			if (this.hello) socket.send(JSON.stringify(this.hello()));
			this.status = 'open';
			this.attempts = 0;
			clearInterval(this.ping);
			this.ping = setInterval(() => this.send({ type: 'ping' }), 25_000);
		};
		socket.onmessage = (message) => {
			let msg: Record<string, unknown>;
			try {
				msg = JSON.parse(message.data);
			} catch {
				return;
			}
			if (msg.type === 'pong') return;
			// a finished match pays coins and may complete quests: the Gamecenter looks (store.svelte.ts)
			if (!this.ended && /"status":\s*"finished"/.test(message.data)) {
				this.ended = true;
				dispatchEvent(new CustomEvent('gc:refresh'));
			}
			if (msg.type === 'error') this.showError(st(String(msg.error)));
			else if (msg.type === 'closed') this.end(st(String(msg.reason)));
			this.onMessage(msg);
		};
		socket.onclose = () => {
			clearInterval(this.ping);
			if (this.socket !== socket) return;
			if (this.stopped) {
				this.status = 'closed';
				return;
			}
			this.status = 'reconnecting';
			setTimeout(() => !this.stopped && this.connect(), Math.min(10_000, 500 * 2 ** this.attempts++));
		};
	}

	/** Ends the connection for good, with the reason to show. */
	end(reason: string) {
		this.closed = reason;
		this.stopped = true;
	}

	showError(text: string) {
		this.error = text;
		clearTimeout(this.errorTimer);
		this.errorTimer = setTimeout(() => (this.error = null), 4000);
	}

	send(message: Record<string, unknown>) {
		if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message));
	}

	disconnect() {
		this.stopped = true;
		clearInterval(this.ping);
		this.socket?.close();
	}
}
