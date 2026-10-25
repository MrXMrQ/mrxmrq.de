/**
 * Short pixel sounds made in the browser (Web Audio, square and saw waves): no files, nothing to
 * license. Muting is remembered in local storage.
 */

const KEY = 'quiz:muted';
let context: AudioContext | null = null;

export function isMuted(): boolean {
	try {
		return localStorage.getItem(KEY) === '1';
	} catch {
		return false;
	}
}

export function setMuted(muted: boolean) {
	try {
		localStorage.setItem(KEY, muted ? '1' : '0');
	} catch {
		// not remembered, still muted for this page
	}
	mutedNow = muted;
}

let mutedNow = typeof localStorage === 'undefined' ? false : isMuted();

function tone(frequency: number, duration: number, at = 0, type: OscillatorType = 'square', volume = 0.06) {
	if (mutedNow || typeof AudioContext === 'undefined') return;
	context ??= new AudioContext();
	if (context.state === 'suspended') context.resume().catch(() => {});
	const start = context.currentTime + at;
	const osc = context.createOscillator();
	const gain = context.createGain();
	osc.type = type;
	osc.frequency.setValueAtTime(frequency, start);
	gain.gain.setValueAtTime(volume, start);
	gain.gain.exponentialRampToValueAtTime(0.0001, start + duration);
	osc.connect(gain).connect(context.destination);
	osc.start(start);
	osc.stop(start + duration + 0.02);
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
	end: () => [523, 659, 784, 1047].forEach((f, i) => tone(f, 0.16, i * 0.12))
};
