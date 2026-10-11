import { error } from '@sveltejs/kit';
import { getProject, registry } from '$lib/minecraft/registry';
import type { EntryGenerator, PageLoad } from './$types';

// Prerendered shell per project; the player is chosen via ?name= or ?uuid= in the browser.
export const entries: EntryGenerator = () => registry.map((p) => ({ slug: p.slug }));

export const load: PageLoad = ({ params }) => {
	const project = getProject(params.slug);
	if (!project) error(404, 'Projekt nicht gefunden');
	return { project };
};
