/** Pixel-Ships sounds (Web Audio through Beeper); muted separately from the other games. */

import { Beeper } from '../beep';

const beeper = new Beeper('ships:muted');
const tone = beeper.tone.bind(beeper);

export const isMuted = () => beeper.muted;

export const setMuted = (muted: boolean) => beeper.setMuted(muted);

export const sounds = {
	start: () => [392, 523, 659].forEach((f, i) => tone(f, 0.1, i * 0.09)),
	/** a shot leaves the barrel */
	fire: () => tone(140, 0.08, 0, 'sawtooth', 0.05),
	/** water splashes */
	miss: () => [520, 430].forEach((f, i) => tone(f, 0.06, 0.12 + i * 0.05, 'triangle', 0.04)),
	/** a pixel explosion */
	hit: () => [0, 0.03, 0.07].forEach((at, i) => tone(110 - i * 20, 0.12, 0.1 + at, 'sawtooth', 0.07)),
	sunk: () => [262, 196, 147, 98].forEach((f, i) => tone(f, 0.18, 0.2 + i * 0.11, 'sawtooth', 0.06)),
	/** a sonar ping for scans */
	scan: () => [1175, 1175].forEach((f, i) => tone(f, 0.16, i * 0.32, 'triangle', 0.05)),
	energy: () => [880, 1320].forEach((f, i) => tone(f, 0.05, i * 0.05, 'square', 0.03)),
	yourTurn: () => [740, 988].forEach((f, i) => tone(f, 0.07, i * 0.1, 'triangle')),
	place: () => tone(330, 0.04, 0, 'square', 0.04),
	win: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12)),
	loss: () => [330, 262, 196].forEach((f, i) => tone(f, 0.2, i * 0.16, 'sawtooth', 0.05)),
	end: () => [523, 523, 659].forEach((f, i) => tone(f, 0.12, i * 0.12, 'triangle'))
};
