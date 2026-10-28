/** The quiz show's sounds (Web Audio through Beeper); muting is remembered per game. */

import { audioAllowed, Beeper } from '../beep';

const beeper = new Beeper('quiz:muted');
const tone = beeper.tone.bind(beeper);

export const isMuted = () => beeper.muted;

export const setMuted = (muted: boolean) => beeper.setMuted(muted);

/** Whether the jingle could be heard: muted here, or held back by the browser (no tap yet). */
export async function canHear(): Promise<'ok' | 'muted' | 'blocked'> {
	if (beeper.muted) return 'muted';
	return (await audioAllowed()) ? 'ok' : 'blocked';
}

// the start jingle (about 2 s): a rising fanfare over a bass, then a bright chord
const JINGLE: [number, number, number, OscillatorType?, number?][] = [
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
	jingle: () => JINGLE.forEach(([f, d, at, type, volume]) => tone(f, d, at, type, volume)),
	end: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12))
};
