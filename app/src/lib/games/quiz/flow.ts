/**
 * What the question screen and the results say, from the state the server sends (it decides who
 * may answer; this only puts it into words). Plain functions, so node --test can check them.
 */

import type { QuizPlayer, QuizQuestion, QuizResult, QuizTimer, TimerStatus } from './types';
import { texts, tr } from '../../i18n.ts';

const nameIn = (players: QuizPlayer[]) => (id: string | null) => players.find((p) => p.id === id)?.name ?? '';

/** The picker holds the first right to answer (and hasn't passed it on). */
export const exclusive = (q: QuizQuestion) => q.revealed && q.mode === 'picker' && !!q.answering && q.answering === q.picker;

/** Who may answer: shown to everyone, before and after the reveal. */
export function modeLabel(q: QuizQuestion, players: QuizPlayer[]): string {
	const picker = nameIn(players)(q.picker);
	if (q.mode === 'picker' && picker)
		return q.revealed ? tr(`Antwortrecht: ${picker}`, `Right to answer: ${picker}`) : tr(`${picker} antwortet zuerst`, `${picker} answers first`);
	return tr('Buzzer für alle', 'Buzzer for everyone');
}

/** The line under the question; `hot` while the buzzer is free. */
export function statusLine(q: QuizQuestion, players: QuizPlayer[], you: string, host: boolean): { text: string; hot: boolean } {
	const name = nameIn(players);
	if (!q.revealed) return { text: tr('Die Frage wird gleich aufgedeckt.', 'The question will be revealed in a moment.'), hot: false };
	if (q.solved) return { text: tr('Frage geschlossen: die Lösung.', 'Question closed: the solution.'), hot: false };
	if (exclusive(q)) {
		if (q.answering === you) return { text: tr('Du bist zuerst dran: sag deine Antwort an!', 'You go first: say your answer!'), hot: false };
		return { text: tr(`${name(q.answering)} ist zuerst dran …`, `${name(q.answering)} goes first …`), hot: false };
	}
	if (q.answering)
		return { text: q.answering === you ? tr('Du antwortest!', 'You’re answering!') : tr(`${name(q.answering)} antwortet …`, `${name(q.answering)} is answering …`), hot: false };
	if (q.armed) return { text: tr('Buzzer frei!', 'Buzzer open!'), hot: true };
	return {
		text: host
			? tr('Keiner mehr übrig: Frage schließen, dann ist die Lösung zu sehen.', 'Nobody left: close the question, then the solution shows.')
			: tr('Keiner mehr übrig.', 'Nobody left.'),
		hot: false
	};
}

/** The small line on the buzzer: why it is (not) pressable. */
export function buzzerLabel(q: QuizQuestion, players: QuizPlayer[], you: string): string {
	if (q.answering === you) return tr('Du antwortest!', 'You’re answering!');
	if (q.locked.includes(you)) return tr('Für diese Frage gesperrt', 'Locked for this question');
	if (q.solved) return tr('Aufgelöst', 'Solved');
	if (q.armed) return tr('oder Leertaste', 'or Space');
	if (exclusive(q)) return tr(`${nameIn(players)(q.picker)} ist zuerst dran`, `${nameIn(players)(q.picker)} goes first`);
	return tr('Noch nicht', 'Not yet');
}

/** The places on the podium (1 to 3; equal points stand together on one step). */
export function podiumEntrants(results: QuizResult[]): { name: string; place: number; detail: string }[] {
	return results.filter((r) => r.place <= 3).map((r) => ({ name: r.name, place: r.place, detail: points(r.score) }));
}

/** The headline of the results. */
export function winnerLine(results: QuizResult[]): string {
	const winners = results.filter((r) => r.place === 1).map((r) => r.name);
	if (!winners.length) return tr('Spiel vorbei', 'Game over');
	if (winners.length === 1) return tr(`${winners[0]} gewinnt!`, `${winners[0]} wins!`);
	const names = `${winners.slice(0, -1).join(', ')} & ${winners.at(-1)}`;
	return tr(`${names} gewinnen!`, `${names} win!`);
}

export const points = (n: number) => `${n} ${Math.abs(n) === 1 ? tr('Punkt', 'point') : tr('Punkte', 'points')}`;

/** Whole seconds left on the countdown (rounded up: it shows 1 until the very end). */
export const secondsLeft = (ms: number) => Math.max(0, Math.ceil(ms / 1000));

/** Minutes and seconds left, as on a stopwatch (rounded up like `secondsLeft`). */
export function clock(ms: number): string {
	const s = secondsLeft(ms);
	return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`;
}

export const TIMER_LABELS: Record<TimerStatus, string> = texts({
	running: ['Läuft', 'Running'],
	paused: ['Pausiert', 'Paused'],
	ready: ['Bereit', 'Ready'],
	expired: ['Zeit um', 'Time’s up'],
	cancelled: ['Abgebrochen', 'Cancelled']
});

/** Which of the host's countdown buttons make sense now (the server refuses the others). */
export function timerControls(t: QuizTimer | null) {
	const status = t?.status;
	const full = !!t && t.remaining === t.seconds * 1000;
	return {
		start: status === 'paused' || status === 'ready' || status === 'cancelled',
		startLabel: status === 'paused' ? tr('Fortsetzen', 'Resume') : tr('Starten', 'Start'),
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
	if (!q.revealed) return { state: 'locked', text: tr('Gesperrt, bis die Frage aufgedeckt ist', 'Locked until the question is revealed') };
	if (q.solved) return { state: 'closed', text: tr('Aus: die Lösung ist zu sehen', 'Off: the solution shows') };
	if (exclusive(q)) return { state: 'locked', text: tr(`Gesperrt: ${name(q.picker)} antwortet zuerst`, `Locked: ${name(q.picker)} answers first`) };
	if (q.answering) return { state: 'claimed', text: tr(`${name(q.answering)} hat gebuzzert`, `${name(q.answering)} buzzed`) };
	if (q.armed) {
		const free = players.filter((p) => !q.locked.includes(p.id)).length;
		return { state: 'open', text: tr(`Frei für alle (${free} ${free === 1 ? 'darf' : 'dürfen'} noch)`, `Open to all (${free} still may)`) };
	}
	return { state: 'closed', text: tr('Keiner mehr übrig', 'Nobody left') };
}
