import { GAMES, gameHref } from './games';
import { projectHref } from './minecraft/api';
import { registry } from './minecraft/registry';

/**
 * Site navigation, shared by the header, the footer and the hub pages. A new page gets one
 * entry here (or in `GAMES`) and shows up everywhere it belongs.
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
	{ id: 'portfolio', href: '/', label: 'Portfolio', tone: 'gold', icon: 'star' },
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
				label: g.name,
				description: g.tagline,
				icon: g.icon,
				tone: g.tone,
				planned: g.planned
			})),
			// own games to download, below the browser games
			{
				href: '/games/downloads/',
				label: 'Downloads',
				description: 'Meine eigenen Spiele',
				icon: 'fall',
				tone: 'lava',
				planned: true,
				separate: true
			}
		],
		all: { href: '/games/', label: 'Alle Games' }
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
			description: p.description,
			tone: p.tone,
			live: !p.archived
		})),
		all: {
			href: '/minecraft/',
			label: projects.length > PROJECT_LIMIT ? `Alle ${projects.length} Projekte` : 'Alle Projekte'
		}
	},
	{
		id: 'pixel-link',
		href: '/pixel-link/',
		label: 'Pixel-Link',
		description: 'Kurze Links für lange Adressen',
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
		description: 'Videos zusammen schauen',
		tone: 'lava',
		icon: 'screen',
		banded: true
	}
];

export const ACCOUNT: NavSection = {
	id: 'account',
	href: '/account/',
	label: 'Konto',
	description: 'Anmelden, Einstellungen, deine Daten',
	tone: 'sky',
	icon: 'user',
	banded: true
};

export const LEGAL: NavLink[] = [
	{ href: '/impressum/', label: 'Impressum' },
	{ href: '/datenschutz/', label: 'Datenschutz' }
];

/** The section a path belongs to (for highlighting and the page layout). */
export function sectionOf(pathname: string): NavSection | undefined {
	return [...SECTIONS, ACCOUNT].find((s) =>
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
	...SECTIONS.filter((s) => s.items).map((s) => ({ ...s, items: s.items ?? [] })),
	{ id: 'more', label: 'Mehr', items: [...SECTIONS.filter((s) => !s.items), ACCOUNT, ...LEGAL] }
];
