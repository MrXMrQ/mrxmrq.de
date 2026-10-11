import { error } from '@sveltejs/kit';
import { getProject, registry } from '$lib/minecraft/registry';
import type { EntryGenerator, PageLoad } from './$types';

// One prerendered page per registered project; stats are fetched client-side.
export const entries: EntryGenerator = () => registry.map((p) => ({ slug: p.slug }));

export const load: PageLoad = ({ params }) => {
	const project = getProject(params.slug);
	if (!project) error(404, 'Projekt nicht gefunden');
	return { project };
};
