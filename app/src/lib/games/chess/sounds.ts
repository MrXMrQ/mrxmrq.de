/** Chess sounds (Web Audio through Beeper); muted separately from the other games. */

import { Beeper } from '../beep';

const beeper = new Beeper('chess:muted');
const tone = beeper.tone.bind(beeper);

export const isMuted = () => beeper.muted;

export const setMuted = (muted: boolean) => beeper.setMuted(muted);

export const sounds = {
	start: () => [523, 784].forEach((f, i) => tone(f, 0.1, i * 0.09)),
	move: () => tone(392, 0.05, 0, 'square', 0.05),
	capture: () => [330, 196].forEach((f, i) => tone(f, 0.06, i * 0.05, 'square', 0.06)),
	check: () => [659, 988].forEach((f, i) => tone(f, 0.08, i * 0.07)),
	/** a draw offer or a rematch request */
	offer: () => [740, 740].forEach((f, i) => tone(f, 0.06, i * 0.12, 'triangle')),
	found: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.09, i * 0.07)),
	win: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12)),
	draw: () => [523, 523, 659].forEach((f, i) => tone(f, 0.12, i * 0.12, 'triangle')),
	loss: () => [330, 262, 196].forEach((f, i) => tone(f, 0.2, i * 0.16, 'sawtooth', 0.05))
};
