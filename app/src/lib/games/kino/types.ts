/** What the Pixel-Kino server sends (kinoroutes.py, kino.py). Times are ms since the epoch on the server's clock. */

export interface Video {
	provider: 'youtube';
	id: string;
	/** as the host's player knows it; null until then */
	title: string | null;
	/** seconds; null until the host's player knows it */
	duration: number | null;
}

/** The authoritative playback state: `position` was true at `updated`; `server` is when it was sent. */
export interface Playback {
	video: Video | null;
	playing: boolean;
	position: number;
	updated: number;
	version: number;
	server: number;
}

export type PlayerState = 'consent' | 'loading' | 'ready' | 'playing' | 'paused' | 'buffering' | 'muted' | 'error';

export interface Person {
	id: string;
	name: string;
	guest: boolean;
	host: boolean;
	connected: boolean;
	player: PlayerState;
	error: string | null;
	/** seconds ahead (+) or behind (−) the room, as last reported */
	drift: number | null;
}

export interface ChatMessage {
	id: number;
	from: string;
	name: string;
	text: string;
	at: number;
}

export type RoomStatus = 'waiting' | 'active' | 'closed';

export interface RoomState {
	you: string;
	host: string;
	room: { id: string; name: string; status: RoomStatus; max: number };
	people: Person[];
}

/** What an invitation shows before joining. */
export interface RoomInfo {
	id: string;
	name: string;
	host: string | null;
	count: number;
	max: number;
	status: RoomStatus;
}

export type FeedItem =
	| ({ kind: 'chat'; key: string } & ChatMessage)
	| { kind: 'notice'; key: string; text: string; at: number };
