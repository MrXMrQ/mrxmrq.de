import { error } from '@sveltejs/kit';
import { DEAD_LINKS, deadLink } from '$lib/links/status';
import type { EntryGenerator, PageServerLoad } from './$types';

// The pages nginx shows for short links that lead nowhere (see src/lib/links/status.ts).
export const entries: EntryGenerator = () => DEAD_LINKS.map((d) => ({ status: d.id }));

// A server load on purpose: its result is baked into the prerendered page and not run again in
// the browser, where the address is /s/<code> and there is no `status` to read.
export const load: PageServerLoad = ({ params }) => {
	const dead = deadLink(params.status);
	if (!dead) error(404, 'Seite nicht gefunden');
	return { dead };
};
