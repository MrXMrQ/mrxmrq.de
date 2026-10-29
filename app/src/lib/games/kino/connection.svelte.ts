import { SeatStore } from '../seats';
import { GameSocket } from '../socket.svelte';
import { Clock } from './sync';
import type { ChatMessage, FeedItem, Playback, PlayerState, RoomState } from './types';
import { tr } from '$lib/i18n';

/** Seat tokens of rooms (guests and hosts); accounts also sit down by their session. */
export const kinoSeats = new SeatStore<string>('kino:seats');

export const KINO_HREF = '/pixel-kino/';
export const roomHref = (id: string) => `/pixel-kino/room/?r=${encodeURIComponent(id)}`;

/**
 * The WebSocket of one seat in a Pixel-Kino room: the room (people, host, status), the
 * authoritative playback state, chat and notices, and the clock sync with the server. Commands
 * name the playback version they were made on; the server refuses outdated ones.
 */
export class KinoConnection extends GameSocket {
	room = $state<RoomState | null>(null);
	playback = $state<Playback | null>(null);
	feed = $state<FeedItem[]>([]);
	/** the server doesn't know this browser in the room (no seat): show the invitation */
	noSeat = $state(false);
	/** the server's clock as this browser estimates it */
	clock = new Clock();

	private syncTimer: ReturnType<typeof setInterval> | undefined;

	constructor(
		readonly id: string,
		token: string | null
	) {
		super(`/api/kino/ws/${encodeURIComponent(id)}`, () => (token ? { token } : {}));
		this.onMessage = (msg) => {
			switch (msg.type) {
				case 'state': {
					const { playback, chat, ...room } = msg as unknown as RoomState & { playback: Playback; chat: ChatMessage[] };
					this.room = room;
					this.setPlayback(playback);
					this.feed = chat.map((c) => ({ kind: 'chat', key: `c${c.id}`, ...c }));
					this.syncBurst();
					break;
				}
				case 'playback':
					this.setPlayback(msg as unknown as Playback);
					break;
				case 'people':
					if (this.room) {
						this.room = {
							...this.room,
							host: String(msg.host),
							people: msg.people as RoomState['people'],
							room: { ...this.room.room, status: msg.status as RoomState['room']['status'] }
						};
					}
					break;
				case 'chat': {
					const c = msg.message as ChatMessage;
					this.feed = [...this.feed, { kind: 'chat' as const, key: `c${c.id}`, ...c }].slice(-80);
					break;
				}
				case 'notice':
					this.feed = [...this.feed, { kind: 'notice' as const, key: `n${msg.at}${this.feed.length}`, text: String(msg.text), at: Number(msg.at) }].slice(-80);
					break;
				case 'time':
					this.clock.sample(Number(msg.t), Date.now(), Number(msg.server));
					break;
				case 'closed':
					if (msg.seat === false) this.noSeat = true;
					break;
				case 'kicked':
					this.end(tr('Der Host hat dich aus dem Raum genommen.', 'The host removed you from the room.'));
					break;
			}
		};
	}

	private setPlayback(pb: Playback) {
		this.clock.guess(pb.server);
		this.playback = pb;
	}

	/** a few round trips right after (re)connecting, then one every half minute */
	private syncBurst() {
		for (let i = 0; i < 5; i++) setTimeout(() => this.send({ type: 'time', t: Date.now() }), 150 + i * 300);
		clearInterval(this.syncTimer);
		this.syncTimer = setInterval(() => this.send({ type: 'time', t: Date.now() }), 30_000);
	}

	get isHost() {
		return !!this.room && this.room.you === this.room.host;
	}

	/** play, pause or seek: made on the playback version this browser knows */
	control(action: 'play' | 'pause' | 'seek', position?: number) {
		if (!this.playback) return;
		this.send({ type: 'control', action, v: this.playback.version, ...(position === undefined ? {} : { position }) });
	}

	video(url: string) {
		this.send({ type: 'video', url });
	}

	describe(video: string, title: string, duration: number) {
		this.send({ type: 'describe', video, title, duration });
	}

	report(state: PlayerState, error: string | null, drift: number | null) {
		this.send({ type: 'player', state, error, drift: drift === null ? null : Math.round(drift * 10) / 10 });
	}

	chat(text: string) {
		this.send({ type: 'chat', text });
	}

	disconnect() {
		clearInterval(this.syncTimer);
		super.disconnect();
	}
}
