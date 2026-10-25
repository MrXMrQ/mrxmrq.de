/**
 * Who runs the site, for the Impressum (§ 5 DDG, § 18 Abs. 2 MStV) and the Datenschutzerklärung
 * (Art. 13 DSGVO). Everything in [brackets] is a placeholder: the production build stops while
 * one is left (src/routes/impressum/+page.ts), so the site never goes live without them.
 */
export const OPERATOR = {
	name: '[Vorname Nachname]',
	street: '[Straße Hausnummer]',
	city: '[PLZ Ort]',
	email: '[kontakt@mrxmrq.de]'
};

/** Data protection authority of the operator's federal state (Art. 77 DSGVO). */
export const AUTHORITY = {
	name: '[Landesbeauftragte/r für Datenschutz und Informationsfreiheit]',
	url: '[https://…]'
};

/** Date of the current Datenschutzerklärung. */
export const PRIVACY_UPDATED = '25. Oktober 2026';

export const placeholders = () =>
	[...Object.values(OPERATOR), ...Object.values(AUTHORITY)].filter((v) => v.startsWith('['));
