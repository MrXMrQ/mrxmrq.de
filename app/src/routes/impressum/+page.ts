import { error } from '@sveltejs/kit';
import { building, dev } from '$app/environment';
import { missingDetails } from '$lib/legal';

// No production build with an incomplete Impressum (fill in the PUBLIC_IMPRESSUM_* entries in app/.env).
export const load = () => {
	const missing = missingDetails();
	if (building && !dev && missing.length) {
		const message = `Impressum unvollständig, in app/.env fehlt noch: ${missing.join(', ')}`;
		// the prerender error itself only shows the status code
		console.error(`\n${message}\n`);
		error(500, message);
	}
};
