/**
 * The start jingle of the Pixel-Quiz: its notes, how long it lasts, and whether it plays right
 * now. Plain code without the browser's audio, so node --test can check it (sounds.ts plays it).
 */

/** frequency (Hz), duration (s), start (s), wave, volume */
export type Note = [number, number, number, OscillatorType?, number?];

// about 2 s: a rising fanfare over a bass, then a bright chord
export const JINGLE: Note[] = [
	[392, 0.12, 0],
	[523, 0.12, 0.14],
	[659, 0.12, 0.28],
	[784, 0.24, 0.42],
	[659, 0.12, 0.72],
	[784, 0.42, 0.86],
	[131, 0.38, 0, 'triangle', 0.12],
	[196, 0.38, 0.42, 'triangle', 0.12],
	[262, 0.5, 0.86, 'triangle', 0.12],
	[523, 0.7, 1.4, 'triangle', 0.08],
	[659, 0.7, 1.4, 'triangle', 0.08],
	[784, 0.7, 1.4, 'triangle', 0.08],
	[1047, 0.5, 1.4]
];

const end = ([, duration, at]: Note) => at + duration;

/** The note that ends last: its end is the end of the jingle. */
export const LAST = JINGLE.reduce((best, note, i) => (end(note) > end(JINGLE[best]) ? i : best), 0);

/**
 * How long it lasts (ms). The server refuses a new jingle for a little less (JINGLE_GAP in
 * app/api/quizroutes.py), so a click right after the end always plays.
 */
export const JINGLE_MS = Math.round(end(JINGLE[LAST]) * 1000);

/**
 * Whether a jingle plays on this screen: from its event until its sound has ended. Every
 * playback has the server's id; an id seen before doesn't play again (the same event twice), and
 * only the newest playback may end the state, so a late end of an older one can't stop a newer.
 */
export class JinglePlayback {
	playing = false;
	private current = 0;
	private readonly onchange: (playing: boolean) => void;

	constructor(onchange: (playing: boolean) => void = () => {}) {
		this.onchange = onchange;
	}

	/** Plays (`play` returns when the sound is over) unless this id was played already. */
	start(id: number, play: () => Promise<unknown>): boolean {
		if (id <= this.current) return false;
		this.current = id;
		this.set(true);
		let done: Promise<unknown>;
		try {
			done = play();
		} catch (err) {
			done = Promise.reject(err);
		}
		// ended, failed or cut off: either way it no longer plays
		done.catch(() => {}).then(() => {
			if (this.current === id) this.set(false);
		});
		return true;
	}

	private set(playing: boolean) {
		this.playing = playing;
		this.onchange(playing);
	}
}
