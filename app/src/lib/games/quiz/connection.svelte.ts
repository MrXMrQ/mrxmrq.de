import { GameSocket } from '../socket.svelte';
import type { QuizEvent, QuizState } from './types';

/**
 * The WebSocket of one quiz seat: sends the token first, keeps the latest state and passes
 * events (for sounds) and WebRTC signals on. Reconnecting and the ping come from GameSocket.
 */
export class QuizConnection extends GameSocket {
	state = $state<QuizState | null>(null);

	onEvent: (event: QuizEvent) => void = () => {};
	onSignal: (from: string, data: Record<string, unknown>) => void = () => {};

	constructor(
		readonly lobby: string,
		token: string
	) {
		super(`/api/quiz/ws/${encodeURIComponent(lobby)}`, () => ({ token }));
		this.onMessage = (msg) => {
			if (msg.type === 'state') this.state = msg as unknown as QuizState;
			else if (msg.type === 'event') this.onEvent(msg as unknown as QuizEvent);
			else if (msg.type === 'signal') this.onSignal(String(msg.from), msg.data as Record<string, unknown>);
			else if (msg.type === 'kicked') this.end('Der Host hat dich aus der Lobby genommen.');
		};
	}

	/** A host action: start, pick, reveal, hint, release, judge, close, next-round, end, kick. */
	action(action: string, extra: Record<string, unknown> = {}) {
		this.send({ type: 'action', action, ...extra });
	}
}
