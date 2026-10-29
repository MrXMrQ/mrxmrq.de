import { GameSocket } from '../socket.svelte';
import type { QuizEvent, QuizState } from './types';
import { tr } from '$lib/i18n';

/**
 * The WebSocket of one quiz seat: sends the token first, keeps the latest state and passes
 * events (for sounds) and WebRTC signals on. Reconnecting and the ping come from GameSocket.
 */
export class QuizConnection extends GameSocket {
	state = $state<QuizState | null>(null);
	/** a host action is on its way: its buttons wait for the next state (or a refusal) */
	pending = $state(false);
	private pendingTimer: ReturnType<typeof setTimeout> | undefined;

	onEvent: (event: QuizEvent) => void = () => {};
	onSignal: (from: string, data: Record<string, unknown>) => void = () => {};

	constructor(
		readonly lobby: string,
		token: string
	) {
		super(`/api/quiz/ws/${encodeURIComponent(lobby)}`, () => ({ token }));
		this.onMessage = (msg) => {
			if (msg.type === 'state' || msg.type === 'error') this.settle();
			if (msg.type === 'state') this.state = msg as unknown as QuizState;
			else if (msg.type === 'event') this.onEvent(msg as unknown as QuizEvent);
			else if (msg.type === 'signal') this.onSignal(String(msg.from), msg.data as Record<string, unknown>);
			else if (msg.type === 'kicked') this.end(tr('Der Host hat dich aus der Lobby genommen.', 'The host removed you from the lobby.'));
		};
	}

	/** A host action: start, pick, reveal, hint, release, judge, countdown, close, next-round, end, kick. */
	action(action: string, extra: Record<string, unknown> = {}) {
		this.send({ type: 'action', action, ...extra });
		// a click that changes nothing gets no answer: then the buttons free themselves
		this.pending = true;
		clearTimeout(this.pendingTimer);
		this.pendingTimer = setTimeout(() => this.settle(), 1500);
	}

	private settle() {
		this.pending = false;
		clearTimeout(this.pendingTimer);
	}
}
