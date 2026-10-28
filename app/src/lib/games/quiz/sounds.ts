/** The quiz show's sounds (Web Audio through Beeper); muting is remembered per game. */

import { audioAllowed, Beeper } from '../beep';
import { JINGLE, JINGLE_MS, LAST } from './jingle';

const beeper = new Beeper('quiz:muted');
const tone = beeper.tone.bind(beeper);

export const isMuted = () => beeper.muted;

export const setMuted = (muted: boolean) => beeper.setMuted(muted);

/** Whether the jingle could be heard: muted here, or held back by the browser (no tap yet). */
export async function canHear(): Promise<'ok' | 'muted' | 'blocked'> {
	if (beeper.muted) return 'muted';
	return (await audioAllowed()) ? 'ok' : 'blocked';
}

export const sounds = {
	/** a question opens */
	open: () => [523, 659, 784].forEach((f, i) => tone(f, 0.09, i * 0.08)),
	reveal: () => tone(880, 0.06),
	/** the buzzer is free */
	release: () => [988, 1319].forEach((f, i) => tone(f, 0.07, i * 0.07)),
	buzz: () => tone(196, 0.32, 0, 'sawtooth', 0.08),
	correct: () => [659, 880, 1047].forEach((f, i) => tone(f, 0.12, i * 0.09)),
	wrong: () => [220, 165].forEach((f, i) => tone(f, 0.22, i * 0.18, 'sawtooth', 0.07)),
	close: () => tone(330, 0.15, 0, 'triangle'),
	/** the host shows the solution */
	solve: () => [784, 1047].forEach((f, i) => tone(f, 0.14, i * 0.1, 'triangle', 0.1)),
	countdown: () => tone(660, 0.08),
	/** one of the last seconds of the countdown */
	tick: () => tone(1200, 0.03, 0, 'square', 0.04),
	/** time is up */
	timeout: () => [440, 330, 220].forEach((f, i) => tone(f, 0.16, i * 0.14, 'sawtooth', 0.07)),
	/**
	 * The start jingle; resolves when it is over: when its last note ended, or after its length if
	 * nothing could sound here (muted, no audio; the others still hear it that long). If the browser
	 * holds sound back, the notes never end: then a second after its length at the latest.
	 */
	jingle: () =>
		new Promise<void>((done) => {
			let last: OscillatorNode | null = null;
			try {
				const notes = JINGLE.map(([f, d, at, type, volume]) => tone(f, d, at, type, volume));
				last = notes[LAST];
			} catch {
				last = null; // no audio here
			}
			const fallback = setTimeout(done, JINGLE_MS + (last ? 1000 : 0));
			last?.addEventListener('ended', () => (clearTimeout(fallback), done()), { once: true });
		}),
	end: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12))
};
