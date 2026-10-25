import type { QuizEvent, QuizState } from './types';

/**
 * The WebSocket of one seat: sends the token first, keeps the latest state, passes events
 * (for sounds) and WebRTC signals on, and reconnects after a dropped connection. A ping every
 * 25 s keeps it open through Cloudflare, which closes silent WebSockets after about 100 s.
 */
export class QuizConnection {
	state = $state<QuizState | null>(null);
	status = $state<'connecting' | 'open' | 'reconnecting' | 'closed'>('connecting');
	/** why the lobby ended for this seat (closed, kicked); then no more reconnects */
	closed = $state<string | null>(null);
	/** the last refusal of the server, shown for a few seconds */
	error = $state<string | null>(null);

	onEvent: (event: QuizEvent) => void = () => {};
	onSignal: (from: string, data: Record<string, unknown>) => void = () => {};

	private socket: WebSocket | null = null;
	private attempts = 0;
	private stopped = false;
	private ping: ReturnType<typeof setInterval> | undefined;
	private errorTimer: ReturnType<typeof setTimeout> | undefined;

	constructor(
		readonly lobby: string,
		private readonly token: string
	) {}

	connect() {
		const protocol = location.protocol === 'https:' ? 'wss' : 'ws';
		const socket = new WebSocket(`${protocol}://${location.host}/api/quiz/ws/${encodeURIComponent(this.lobby)}`);
		this.socket = socket;
		socket.onopen = () => {
			socket.send(JSON.stringify({ token: this.token }));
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
			if (msg.type === 'state') this.state = msg as unknown as QuizState;
			else if (msg.type === 'event') this.onEvent(msg as unknown as QuizEvent);
			else if (msg.type === 'signal') this.onSignal(String(msg.from), msg.data as Record<string, unknown>);
			else if (msg.type === 'error') this.showError(String(msg.error));
			else if (msg.type === 'closed') this.stop(String(msg.reason));
			else if (msg.type === 'kicked') this.stop('Der Host hat dich aus der Lobby genommen.');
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

	private stop(reason: string) {
		this.closed = reason;
		this.stopped = true;
	}

	private showError(text: string) {
		this.error = text;
		clearTimeout(this.errorTimer);
		this.errorTimer = setTimeout(() => (this.error = null), 4000);
	}

	send(message: Record<string, unknown>) {
		if (this.socket?.readyState === WebSocket.OPEN) this.socket.send(JSON.stringify(message));
	}

	/** A host action: start, pick, reveal, hint, release, judge, close, next-round, end, kick. */
	action(action: string, extra: Record<string, unknown> = {}) {
		this.send({ type: 'action', action, ...extra });
	}

	disconnect() {
		this.stopped = true;
		clearInterval(this.ping);
		this.socket?.close();
	}
}
