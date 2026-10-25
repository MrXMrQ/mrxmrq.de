/** Seat tokens of this browser per lobby (local storage), so a refresh keeps the place. */

const STORE = 'quiz:seats';

export interface Seat {
	id: string;
	token: string;
}

function read(): Record<string, Seat> {
	try {
		return JSON.parse(localStorage.getItem(STORE) ?? '{}');
	} catch {
		return {};
	}
}

export function seatFor(lobby: string): Seat | null {
	return read()[lobby] ?? null;
}

export function keepSeat(lobby: string, seat: Seat | null) {
	try {
		const all = read();
		if (seat) all[lobby] = seat;
		else delete all[lobby];
		localStorage.setItem(STORE, JSON.stringify(all));
	} catch {
		// no storage: the seat lasts as long as this page
	}
}

export const playHref = (lobby: string) => `/games/pixel-quiz/play/?lobby=${encodeURIComponent(lobby)}`;
