/**
 * Short pixel sounds made in the browser (Web Audio, square and saw waves): no files, nothing to
 * license. Each game has its own Beeper, so muting one doesn't mute the others; muting is
 * remembered in local storage.
 */

let context: AudioContext | null = null;

export class Beeper {
	private mutedNow: boolean;

	constructor(private readonly key: string) {
		this.mutedNow = typeof localStorage === 'undefined' ? false : this.stored();
	}

	private stored(): boolean {
		try {
			return localStorage.getItem(this.key) === '1';
		} catch {
			return false;
		}
	}

	get muted(): boolean {
		return this.mutedNow;
	}

	setMuted(muted: boolean) {
		try {
			localStorage.setItem(this.key, muted ? '1' : '0');
		} catch {
			// not remembered, still muted for this page
		}
		this.mutedNow = muted;
	}

	tone(frequency: number, duration: number, at = 0, type: OscillatorType = 'square', volume = 0.06) {
		if (this.mutedNow || typeof AudioContext === 'undefined') return;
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
}
