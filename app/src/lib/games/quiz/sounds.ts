/** The quiz show's sounds (Web Audio through Beeper); muting is remembered per game. */

import { Beeper } from '../beep';

const beeper = new Beeper('quiz:muted');
const tone = beeper.tone.bind(beeper);

export const isMuted = () => beeper.muted;

export const setMuted = (muted: boolean) => beeper.setMuted(muted);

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
	end: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12))
};
