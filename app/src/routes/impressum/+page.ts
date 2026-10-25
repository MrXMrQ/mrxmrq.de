import { error } from '@sveltejs/kit';
import { building, dev } from '$app/environment';
import { placeholders } from '$lib/legal';

// No production build with an incomplete Impressum (fill in src/lib/legal.ts).
export const load = () => {
	const missing = placeholders();
	if (building && !dev && missing.length) {
		error(500, `Impressum unvollständig, in src/lib/legal.ts fehlt noch: ${missing.join(', ')}`);
	}
};
