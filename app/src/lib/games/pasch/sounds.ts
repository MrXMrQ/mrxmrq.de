/** Pixel-Pasch sounds (Web Audio through Beeper); muted separately from the other games. */

import './legacy';
import { Beeper } from '../beep';

const beeper = new Beeper('pasch:muted');
const tone = beeper.tone.bind(beeper);

export const isMuted = () => beeper.muted;

export const setMuted = (muted: boolean) => beeper.setMuted(muted);

export const sounds = {
	start: () => [523, 784].forEach((f, i) => tone(f, 0.1, i * 0.09)),
	/** dice rattling in the cup: short clicks */
	roll: () => [0, 0.05, 0.09, 0.15, 0.2, 0.27].forEach((at, i) => tone(180 + ((i * 97) % 220), 0.03, at, 'square', 0.05)),
	hold: () => tone(660, 0.03, 0, 'square', 0.04),
	/** one die stops (one by one): a knock, a little higher for each, the last one rings */
	land: (k: number, last: boolean) => {
		tone(150 + k * 30, 0.08, 0, 'square', 0.06);
		if (last) tone(660, 0.08, 0.04, 'triangle', 0.04);
	},
	score: () => [392, 523].forEach((f, i) => tone(f, 0.07, i * 0.06)),
	fiveKind: () => [523, 659, 784, 1047, 1319].forEach((f, i) => tone(f, 0.12, i * 0.08)),
	yourTurn: () => [740, 988].forEach((f, i) => tone(f, 0.07, i * 0.1, 'triangle')),
	/** the turn time runs out soon */
	hurry: () => tone(880, 0.05, 0, 'triangle', 0.05),
	out: () => tone(262, 0.18, 0, 'sawtooth', 0.05),
	win: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12)),
	end: () => [523, 523, 659].forEach((f, i) => tone(f, 0.12, i * 0.12, 'triangle')),
	loss: () => [330, 262, 196].forEach((f, i) => tone(f, 0.2, i * 0.16, 'sawtooth', 0.05))
};
