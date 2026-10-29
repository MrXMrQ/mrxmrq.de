import type { Playback } from './types';
import { tr } from '../../i18n.ts';

/**
 * The browser's estimate of the server's clock. Each sample is a round trip (sent and received on
 * the local clock, the server's time in between); the one with the shortest round trip is the
 * most exact (the server's time lies within it), so the offset comes from that one.
 */
export class Clock {
	offset = 0;
	private samples: { rtt: number; offset: number }[] = [];

	/** A first guess from any message with the server's time (off by the one-way delay). */
	guess(server: number, local = Date.now()) {
		if (!this.samples.length) this.offset = server - local;
	}

	sample(sent: number, received: number, server: number) {
		const rtt = received - sent;
		if (rtt < 0 || rtt > 10_000) return;
		this.samples = [...this.samples, { rtt, offset: server - (sent + received) / 2 }].slice(-8);
		this.offset = this.samples.reduce((best, s) => (s.rtt < best.rtt ? s : best)).offset;
	}

	now(local = Date.now()) {
		return local + this.offset;
	}
}

/** Where the video should be at `serverNow` (seconds), inside the video if its length is known. */
export function expectedPosition(pb: Playback, serverNow: number): number {
	const pos = pb.playing ? pb.position + (serverNow - pb.updated) / 1000 : pb.position;
	const duration = pb.video?.duration;
	return Math.max(0, duration ? Math.min(pos, duration) : pos);
}

/** Drift beyond which a player is moved: playing players drift a little all the time, a paused one should sit still. */
export const PLAYING_TOLERANCE = 1;
export const PAUSED_TOLERANCE = 0.3;
/** after a seek the player needs a moment (buffering, its clock settles) before it is judged again */
export const SEEK_COOLDOWN_MS = 3000;

/**
 * Whether the own player must be moved: only when it is too far off, never while it buffers and
 * not again right after a seek, so a slow connection isn't thrown back over and over.
 * `drift` is positive when the player is ahead.
 */
export function needsSeek(o: { expected: number; actual: number; playing: boolean; buffering: boolean; sinceSeek: number }): { drift: number; seek: boolean } {
	const drift = o.actual - o.expected;
	if (o.buffering || o.sinceSeek < SEEK_COOLDOWN_MS) return { drift, seek: false };
	return { drift, seek: Math.abs(drift) > (o.playing ? PLAYING_TOLERANCE : PAUSED_TOLERANCE) };
}

/** 83 → "1:23", 3723 → "1:02:03" */
export function timeText(seconds: number): string {
	const s = Math.max(0, Math.floor(seconds));
	const h = Math.floor(s / 3600);
	const m = Math.floor((s % 3600) / 60);
	const sec = String(s % 60).padStart(2, '0');
	return h ? `${h}:${String(m).padStart(2, '0')}:${sec}` : `${m}:${sec}`;
}

/** How the sync of a person reads in the list. */
export function syncText(player: string, drift: number | null, connected: boolean): { text: string; tone: string } {
	if (!connected) return { text: tr('getrennt', 'disconnected'), tone: 'dirt' };
	if (player === 'error') return { text: tr('Fehler', 'error'), tone: 'redstone' };
	if (player === 'consent') return { text: tr('YouTube aus', 'YouTube off'), tone: 'sky' };
	if (player === 'buffering' || player === 'loading') return { text: tr('lädt', 'loading'), tone: 'gold' };
	if (player === 'muted') return { text: tr('stumm', 'muted'), tone: 'gold' };
	if (drift !== null && Math.abs(drift) > PLAYING_TOLERANCE * 2) return { text: `${drift > 0 ? '+' : '−'}${Math.abs(drift).toFixed(1)} s`, tone: 'lava' };
	return { text: tr('synchron', 'in sync'), tone: 'grass' };
}
