/** Seat tokens of this browser per quiz lobby (local storage), so a refresh keeps the place. */

import { SeatStore } from '../seats';

export interface Seat {
	id: string;
	token: string;
}

const store = new SeatStore<Seat>('quiz:seats');

export const seatFor = (lobby: string): Seat | null => store.get(lobby);

export const keepSeat = (lobby: string, seat: Seat | null) => store.keep(lobby, seat);

export const playHref = (lobby: string) => `/games/pixel-quiz/play/?lobby=${encodeURIComponent(lobby)}`;
