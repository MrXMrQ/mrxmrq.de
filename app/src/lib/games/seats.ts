/**
 * Seat tokens of this browser per room (local storage), so a refresh keeps the place. Each game
 * keeps its own store (`quiz:seats`, `chess:seats`).
 */
export class SeatStore<T> {
	constructor(private readonly key: string) {}

	private read(): Record<string, T> {
		try {
			return JSON.parse(localStorage.getItem(this.key) ?? '{}');
		} catch {
			return {};
		}
	}

	get(room: string): T | null {
		return this.read()[room] ?? null;
	}

	keep(room: string, seat: T | null) {
		try {
			const all = this.read();
			if (seat) all[room] = seat;
			else delete all[room];
			localStorage.setItem(this.key, JSON.stringify(all));
		} catch {
			// no storage: the seat lasts as long as this page
		}
	}
}
