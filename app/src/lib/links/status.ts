/**
 * Pages for short links that lead nowhere. nginx shows them under the short link's own address
 * (/s/<code>) with the API's status code: 403 aus, 404 unbekannt, 410 abgelaufen, 429 zu-viele,
 * 5xx fehler (see nginx.conf). They are prerendered at /pixel-link/<id>/.
 */

import { texts } from '../i18n.ts';

export interface DeadLink {
	id: string;
	tone: string;
	eyebrow: string;
	title: string;
	lead: string;
	/** offer "Link prüfen" for the code */
	check: boolean;
}

// the texts follow the language (getters of texts(); Object.assign keeps them)
const dead = (id: string, tone: string, check: boolean, eyebrow: [string, string], title: [string, string], lead: [string, string]): DeadLink =>
	Object.assign(texts({ eyebrow, title, lead }), { id, tone, check });

export const DEAD_LINKS: DeadLink[] = [
	dead(
		'unbekannt',
		'diamond',
		false,
		['Kurzlink nicht gefunden', 'Short link not found'],
		['Kein Link hier', 'No link here'],
		[
			'Diesen Kurzlink gibt es nicht (mehr). Vielleicht hat er einen Tippfehler, oder er wurde gelöscht.',
			'This short link doesn’t exist (anymore). Maybe it has a typo, or it was deleted.'
		]
	),
	dead(
		'abgelaufen',
		'gold',
		true,
		['Kurzlink abgelaufen', 'Short link expired'],
		['Abgelaufen', 'Expired'],
		[
			'Dieser Kurzlink hatte ein Ablaufdatum, und das ist vorbei. Wer ihn erstellt hat, kann ihn verlängern.',
			'This short link had an expiry date, and it has passed. Whoever created it can extend it.'
		]
	),
	dead(
		'aus',
		'sky',
		true,
		['Kurzlink ausgeschaltet', 'Short link turned off'],
		['Link ist aus', 'Link is off'],
		[
			'Dieser Kurzlink leitet gerade nirgendwohin weiter: Er wurde ausgeschaltet oder wegen eines Verstoßes gesperrt.',
			'This short link doesn’t redirect anywhere right now: it was turned off or blocked for a violation.'
		]
	),
	dead(
		'zu-viele',
		'lava',
		false,
		['Kurz durchatmen', 'Take a breath'],
		['Zu viele Aufrufe', 'Too many requests'],
		[
			'Von deiner Verbindung kamen gerade sehr viele Anfragen an Kurzlinks. Warte ein paar Minuten und versuch es dann nochmal.',
			'Your connection just sent a lot of requests to short links. Wait a few minutes and then try again.'
		]
	),
	dead(
		'fehler',
		'redstone',
		false,
		['Technischer Fehler', 'Technical error'],
		['Hat nicht geklappt', 'That didn’t work'],
		['Der Kurzlink-Dienst ist gerade nicht erreichbar. Versuch es in einer Minute nochmal.', 'The short link service can’t be reached right now. Try again in a minute.']
	)
];

export const deadLink = (id: string) => DEAD_LINKS.find((d) => d.id === id);
