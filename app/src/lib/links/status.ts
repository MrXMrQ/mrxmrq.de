/**
 * Pages for short links that lead nowhere. nginx shows them under the short link's own address
 * (/s/<code>) with the API's status code: 403 aus, 404 unbekannt, 410 abgelaufen, 429 zu-viele,
 * 5xx fehler (see nginx.conf). They are prerendered at /pixel-link/<id>/.
 */
export interface DeadLink {
	id: string;
	tone: string;
	eyebrow: string;
	title: string;
	lead: string;
	/** offer "Link prüfen" for the code */
	check: boolean;
}

export const DEAD_LINKS: DeadLink[] = [
	{
		id: 'unbekannt',
		tone: 'diamond',
		eyebrow: 'Kurzlink nicht gefunden',
		title: 'Kein Link hier',
		lead: 'Diesen Kurzlink gibt es nicht (mehr). Vielleicht hat er einen Tippfehler, oder er wurde gelöscht.',
		check: false
	},
	{
		id: 'abgelaufen',
		tone: 'gold',
		eyebrow: 'Kurzlink abgelaufen',
		title: 'Abgelaufen',
		lead: 'Dieser Kurzlink hatte ein Ablaufdatum, und das ist vorbei. Wer ihn erstellt hat, kann ihn verlängern.',
		check: true
	},
	{
		id: 'aus',
		tone: 'sky',
		eyebrow: 'Kurzlink ausgeschaltet',
		title: 'Link ist aus',
		lead: 'Dieser Kurzlink leitet gerade nirgendwohin weiter: Er wurde ausgeschaltet oder wegen eines Verstoßes gesperrt.',
		check: true
	},
	{
		id: 'zu-viele',
		tone: 'lava',
		eyebrow: 'Kurz durchatmen',
		title: 'Zu viele Aufrufe',
		lead: 'Von deiner Verbindung kamen gerade sehr viele Anfragen an Kurzlinks. Warte ein paar Minuten und versuch es dann nochmal.',
		check: false
	},
	{
		id: 'fehler',
		tone: 'redstone',
		eyebrow: 'Technischer Fehler',
		title: 'Hat nicht geklappt',
		lead: 'Der Kurzlink-Dienst ist gerade nicht erreichbar. Versuch es in einer Minute nochmal.',
		check: false
	}
];

export const deadLink = (id: string) => DEAD_LINKS.find((d) => d.id === id);
