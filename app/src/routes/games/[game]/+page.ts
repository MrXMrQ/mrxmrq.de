import { error } from '@sveltejs/kit';
import { GAMES, getGame } from '$lib/games';
import type { EntryGenerator, PageLoad } from './$types';

// "Kommt bald" page for every planned game; a finished game gets its own route instead.
export const entries: EntryGenerator = () => GAMES.filter((g) => g.planned).map((g) => ({ game: g.id }));

export const load: PageLoad = ({ params }) => {
	const game = getGame(params.game);
	if (!game?.planned) error(404, 'Spiel nicht gefunden');
	return { game };
};
