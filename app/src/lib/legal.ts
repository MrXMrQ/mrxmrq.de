import {
	PUBLIC_DATENSCHUTZ_BEHOERDE,
	PUBLIC_DATENSCHUTZ_BEHOERDE_URL,
	PUBLIC_IMPRESSUM_CITY,
	PUBLIC_IMPRESSUM_EMAIL,
	PUBLIC_IMPRESSUM_NAME,
	PUBLIC_IMPRESSUM_STREET
} from '$env/static/public';

/**
 * Who runs the site, for the Impressum (§ 5 DDG, § 18 Abs. 2 MStV) and the Datenschutzerklärung
 * (Art. 13 DSGVO). The details come from app/.env (never committed; passed to the Docker build
 * as build args) and end up in the prerendered pages. The production build stops while one is
 * empty (src/routes/impressum/+page.ts).
 */
export const OPERATOR = {
	name: PUBLIC_IMPRESSUM_NAME,
	street: PUBLIC_IMPRESSUM_STREET,
	city: PUBLIC_IMPRESSUM_CITY,
	email: PUBLIC_IMPRESSUM_EMAIL
};

/** Data protection authority of the operator's federal state (Art. 77 DSGVO). */
export const AUTHORITY = {
	name: PUBLIC_DATENSCHUTZ_BEHOERDE,
	url: PUBLIC_DATENSCHUTZ_BEHOERDE_URL
};

/** Date of the current Datenschutzerklärung. */
export const PRIVACY_UPDATED = '14. November 2026';

const ENV_NAMES: Record<string, string> = {
	name: 'PUBLIC_IMPRESSUM_NAME',
	street: 'PUBLIC_IMPRESSUM_STREET',
	city: 'PUBLIC_IMPRESSUM_CITY',
	email: 'PUBLIC_IMPRESSUM_EMAIL'
};

/** Names of the .env entries that are still empty. */
export function missingDetails(): string[] {
	const missing = Object.entries(OPERATOR)
		.filter(([, value]) => !value?.trim())
		.map(([key]) => ENV_NAMES[key]);
	if (!AUTHORITY.name?.trim()) missing.push('PUBLIC_DATENSCHUTZ_BEHOERDE');
	if (!AUTHORITY.url?.startsWith('https://')) missing.push('PUBLIC_DATENSCHUTZ_BEHOERDE_URL');
	return missing;
}
