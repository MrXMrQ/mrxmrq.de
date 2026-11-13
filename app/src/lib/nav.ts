import { GAMES, gameHref } from './games';
import { tr } from './i18n';
import { projectHref } from './minecraft/api';
import { localized, registry } from './minecraft/registry';

/**
 * Site navigation, shared by the header, the footer and the hub pages. A new page gets one
 * entry here (or in `GAMES`) and shows up everywhere it belongs. Texts in two languages are
 * getters (`get label() { return tr(…) }`), so they follow the language switch; copy entries by
 * reference, never with a spread (that would freeze the language).
 */
export interface NavLink {
	href: string;
	label: string;
	/** one line for menus */
	description?: string;
	/** PixelIcon name */
	icon?: string;
	tone?: string;
	/** placeholder page, marked "bald" */
	planned?: boolean;
	/** running Minecraft server, marked "live" */
	live?: boolean;
	/** starts a new group in the header menu (a line above it) */
	separate?: boolean;
}

export interface NavSection extends NavLink {
	id: string;
	/** pages made of full-width bands that run straight into the footer band */
	banded?: boolean;
	/** submenu in the header and the section's footer column */
	items?: NavLink[];
	/** last link of the submenu, e.g. "Alle Projekte" */
	all?: NavLink;
	/** further paths that belong to the section (Pixel-Link's short links under /s/) */
	also?: string[];
}

/** at most this many projects in the menus; the rest are one click away on /minecraft/ */
const PROJECT_LIMIT = 5;

// running projects first, then archived ones, in registry order
const projects = [...registry.filter((p) => !p.archived), ...registry.filter((p) => p.archived)];

export const SECTIONS: NavSection[] = [
	{ id: 'portfolio', href: '/', label: 'Portfolio', tone: 'gold', icon: 'star', banded: true },
	{
		id: 'games',
		href: '/games/',
		label: 'Games',
		tone: 'amethyst',
		icon: 'controller',
		banded: true,
		items: [
			...GAMES.map((g) => ({
				href: gameHref(g.id),
				get label() {
					return g.name;
				},
				get description() {
					return g.tagline;
				},
				icon: g.icon,
				tone: g.tone,
				planned: g.planned
			})),
			// coins, quests, badges and the players (the coins in the header lead there too)
			{
				href: '/gamecenter/',
				label: 'Gamecenter',
				get description() {
					return tr('Coins, Quests und Abzeichen', 'Coins, quests and badges');
				},
				icon: 'coin',
				tone: 'gold',
				separate: true
			},
			// own games to download, below the browser games
			{
				href: '/games/downloads/',
				label: 'Downloads',
				get description() {
					return tr('Meine eigenen Spiele', 'My own games');
				},
				icon: 'fall',
				tone: 'lava',
				planned: true,
				separate: true
			}
		],
		all: {
			href: '/games/',
			get label() {
				return tr('Alle Games', 'All games');
			}
		}
	},
	{
		id: 'leaderboard',
		href: '/bestenliste/',
		get label() {
			return tr('Bestenliste', 'Leaderboard');
		},
		get description() {
			return tr('Die Rekorde aller Tage', 'The records of all days');
		},
		tone: 'emerald',
		icon: 'trophy',
		banded: true
	},
	{
		id: 'minecraft',
		href: '/minecraft/',
		label: 'Minecraft',
		tone: 'grass',
		icon: 'pickaxe',
		banded: true,
		items: projects.slice(0, PROJECT_LIMIT).map((p) => ({
			href: projectHref(p.slug),
			label: p.name,
			get description() {
				return localized(p, 'description', p.description);
			},
			tone: p.tone,
			live: !p.archived
		})),
		all: {
			href: '/minecraft/',
			get label() {
				return projects.length > PROJECT_LIMIT
					? tr(`Alle ${projects.length} Projekte`, `All ${projects.length} projects`)
					: tr('Alle Projekte', 'All projects');
			}
		}
	},
	{
		id: 'pixel-link',
		href: '/pixel-link/',
		label: 'Pixel-Link',
		get description() {
			return tr('Kurze Links für lange Adressen', 'Short links for long addresses');
		},
		tone: 'diamond',
		icon: 'link',
		banded: true,
		// a dead short link shows a Pixel-Link page under its own address
		also: ['/s/']
	},
	{
		id: 'pixel-kino',
		href: '/pixel-kino/',
		label: 'Pixel-Kino',
		get description() {
			return tr('Videos zusammen schauen', 'Watch videos together');
		},
		tone: 'lava',
		icon: 'screen',
		banded: true
	}
];

export const ACCOUNT: NavSection = {
	id: 'account',
	href: '/account/',
	get label() {
		return tr('Konto', 'Account');
	},
	get description() {
		return tr('Anmelden, Einstellungen, deine Daten', 'Sign in, settings, your data');
	},
	tone: 'sky',
	icon: 'user',
	banded: true
};

/** The Gamecenter: no tab of its own; reached from the coins in the header, the Games menu and the footer. */
export const GAMECENTER: NavSection = {
	id: 'gamecenter',
	href: '/gamecenter/',
	label: 'Gamecenter',
	get description() {
		return tr('Coins, Quests, Abzeichen und Spieler', 'Coins, quests, badges and players');
	},
	tone: 'gold',
	icon: 'coin',
	banded: true
};

/** Every update of the site (src/lib/patchnotes.ts): in the footer under "Mehr" and on the home page. */
export const PATCHNOTES: NavLink = {
	href: '/patchnotes/',
	label: 'Patchnotes',
	get description() {
		return tr('Alle Updates, das Neueste oben', 'Every update, the newest on top');
	},
	icon: 'book',
	tone: 'sky'
};

export const LEGAL: NavLink[] = [
	{
		href: '/impressum/',
		get label() {
			return tr('Impressum', 'Legal notice');
		}
	},
	{
		href: '/datenschutz/',
		get label() {
			return tr('Datenschutz', 'Privacy');
		}
	}
];

/** The section a path belongs to (for highlighting and the page layout). */
export function sectionOf(pathname: string): NavSection | undefined {
	return [...SECTIONS, GAMECENTER, ACCOUNT].find((s) =>
		s.href === '/' ? pathname === '/' : [s.href, ...(s.also ?? [])].some((p) => pathname.startsWith(p))
	);
}

export interface FooterGroup {
	id: string;
	label: string;
	href?: string;
	items: NavLink[];
	all?: NavLink;
}

/** Footer columns: the sections with submenus, then everything else under "Mehr". */
export const FOOTER_GROUPS: FooterGroup[] = [
	...SECTIONS.filter((s) => s.items).map((s) => ({
		id: s.id,
		href: s.href,
		get label() {
			return s.label;
		},
		items: s.items ?? [],
		all: s.all
	})),
	{
		id: 'more',
		get label() {
			return tr('Mehr', 'More');
		},
		items: [...SECTIONS.filter((s) => !s.items), GAMECENTER, PATCHNOTES, ACCOUNT, ...LEGAL]
	}
];
