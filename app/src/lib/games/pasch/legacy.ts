/**
 * The game was called Kniffel for its first day (renamed: "Kniffel" is a trademark). Seats, the
 * guest name and muting stored under the old keys move to the new ones once, so nobody loses a
 * running game. Imported for its side effect before anything reads local storage.
 */
if (typeof localStorage !== 'undefined') {
	try {
		for (const key of ['seats', 'name', 'muted']) {
			const old = localStorage.getItem(`kniffel:${key}`);
			if (old === null) continue;
			if (localStorage.getItem(`pasch:${key}`) === null) localStorage.setItem(`pasch:${key}`, old);
			localStorage.removeItem(`kniffel:${key}`);
		}
	} catch {
		// no storage: nothing to move
	}
}
