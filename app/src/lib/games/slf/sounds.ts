/** Stadt, Land, Fluss sounds (Web Audio through Beeper); muted separately from the other games. */

import { Beeper } from '../beep';

const beeper = new Beeper('slf:muted');
const tone = beeper.tone.bind(beeper);

export const isMuted = () => beeper.muted;

export const setMuted = (muted: boolean) => beeper.setMuted(muted);

export const sounds = {
	/** the letter spins past */
	reel: () => tone(520, 0.02, 0, 'square', 0.02),
	/** a new round: the letter lands */
	letter: () => [392, 587].forEach((f, i) => tone(f, 0.09, i * 0.08)),
	stop: () => [880, 660].forEach((f, i) => tone(f, 0.08, i * 0.08, 'square', 0.05)),
	/** the last seconds of a round */
	tick: () => tone(740, 0.04, 0, 'triangle', 0.05),
	voting: () => [523, 659].forEach((f, i) => tone(f, 0.08, i * 0.09, 'triangle')),
	vote: () => tone(660, 0.03, 0, 'square', 0.03),
	results: () => [523, 659, 784].forEach((f, i) => tone(f, 0.09, i * 0.08)),
	win: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12)),
	end: () => [523, 523, 659].forEach((f, i) => tone(f, 0.12, i * 0.12, 'triangle'))
};
