/**
 * What the question screen and the results say, from the state the server sends (it decides who
 * may answer; this only puts it into words). Plain functions, so node --test can check them.
 */

import type { QuizPlayer, QuizQuestion, QuizResult, QuizTimer, TimerStatus } from './types';

const nameIn = (players: QuizPlayer[]) => (id: string | null) => players.find((p) => p.id === id)?.name ?? '';

/** The picker holds the first right to answer (and hasn't passed it on). */
export const exclusive = (q: QuizQuestion) => q.revealed && q.mode === 'picker' && !!q.answering && q.answering === q.picker;

/** Who may answer: shown to everyone, before and after the reveal. */
export function modeLabel(q: QuizQuestion, players: QuizPlayer[]): string {
	const picker = nameIn(players)(q.picker);
	if (q.mode === 'picker' && picker) return q.revealed ? `Antwortrecht: ${picker}` : `${picker} antwortet zuerst`;
	return 'Buzzer für alle';
}

/** The line under the question; `hot` while the buzzer is free. */
export function statusLine(q: QuizQuestion, players: QuizPlayer[], you: string, host: boolean): { text: string; hot: boolean } {
	const name = nameIn(players);
	if (!q.revealed) return { text: 'Die Frage wird gleich aufgedeckt.', hot: false };
	if (q.solved) return { text: 'Frage geschlossen: die Lösung.', hot: false };
	if (exclusive(q)) {
		if (q.answering === you) return { text: 'Du bist zuerst dran: sag deine Antwort an!', hot: false };
		return { text: `${name(q.answering)} ist zuerst dran …`, hot: false };
	}
	if (q.answering) return { text: q.answering === you ? 'Du antwortest!' : `${name(q.answering)} antwortet …`, hot: false };
	if (q.armed) return { text: 'Buzzer frei!', hot: true };
	return { text: host ? 'Keiner mehr übrig: Frage schließen, dann ist die Lösung zu sehen.' : 'Keiner mehr übrig.', hot: false };
}

/** The small line on the buzzer: why it is (not) pressable. */
export function buzzerLabel(q: QuizQuestion, players: QuizPlayer[], you: string): string {
	if (q.answering === you) return 'Du antwortest!';
	if (q.locked.includes(you)) return 'Für diese Frage gesperrt';
	if (q.solved) return 'Aufgelöst';
	if (q.armed) return 'oder Leertaste';
	if (exclusive(q)) return `${nameIn(players)(q.picker)} ist zuerst dran`;
	return 'Noch nicht';
}

/** The places on the podium (1 to 3; equal points stand together on one step). */
export function podiumEntrants(results: QuizResult[]): { name: string; place: number; detail: string }[] {
	return results.filter((r) => r.place <= 3).map((r) => ({ name: r.name, place: r.place, detail: points(r.score) }));
}

/** The headline of the results. */
export function winnerLine(results: QuizResult[]): string {
	const winners = results.filter((r) => r.place === 1).map((r) => r.name);
	if (!winners.length) return 'Spiel vorbei';
	if (winners.length === 1) return `${winners[0]} gewinnt!`;
	return `${winners.slice(0, -1).join(', ')} & ${winners.at(-1)} gewinnen!`;
}

export const points = (n: number) => `${n} ${Math.abs(n) === 1 ? 'Punkt' : 'Punkte'}`;

/** Whole seconds left on the countdown (rounded up: it shows 1 until the very end). */
export const secondsLeft = (ms: number) => Math.max(0, Math.ceil(ms / 1000));

/** Minutes and seconds left, as on a stopwatch (rounded up like `secondsLeft`). */
export function clock(ms: number): string {
	const s = secondsLeft(ms);
	return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

export const TIMER_LABELS: Record<TimerStatus, string> = {
	running: 'Läuft',
	paused: 'Pausiert',
	ready: 'Bereit',
	expired: 'Zeit um',
	cancelled: 'Abgebrochen'
};

/** Which of the host's countdown buttons make sense now (the server refuses the others). */
export function timerControls(t: QuizTimer | null) {
	const status = t?.status;
	const full = !!t && t.remaining === t.seconds * 1000;
	return {
		start: status === 'paused' || status === 'ready' || status === 'cancelled',
		startLabel: status === 'paused' ? 'Fortsetzen' : 'Starten',
		pause: status === 'running',
		reset: !!t && status !== 'ready' && !(status === 'paused' && full),
		cancel: !!t && status !== 'cancelled'
	};
}

/** The buzzer as the host sees it: who may press it right now. */
export function buzzerStatus(
	q: QuizQuestion,
	players: QuizPlayer[]
): { state: 'locked' | 'open' | 'claimed' | 'closed'; text: string } {
	const name = nameIn(players);
	if (!q.revealed) return { state: 'locked', text: 'Gesperrt, bis die Frage aufgedeckt ist' };
	if (q.solved) return { state: 'closed', text: 'Aus: die Lösung ist zu sehen' };
	if (exclusive(q)) return { state: 'locked', text: `Gesperrt: ${name(q.picker)} antwortet zuerst` };
	if (q.answering) return { state: 'claimed', text: `${name(q.answering)} hat gebuzzert` };
	if (q.armed) {
		const free = players.filter((p) => !q.locked.includes(p.id)).length;
		return { state: 'open', text: `Frei für alle (${free} ${free === 1 ? 'darf' : 'dürfen'} noch)` };
	}
	return { state: 'closed', text: 'Keiner mehr übrig' };
}
