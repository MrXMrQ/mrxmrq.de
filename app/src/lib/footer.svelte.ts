import type { PlayerSummary } from '$lib/minecraft/types';

/** Page-specific part of the site footer: jump links and, on Minecraft pages, the players. */
export interface FooterContext {
	links?: { href: string; label: string }[];
	/** project the players belong to (for their links) */
	slug?: string;
	players?: PlayerSummary[];
	updatedAt?: string;
}

/**
 * Set by a page in an $effect (so only in the browser: prerendered pages never share it)
 * and cleared when the page is left. See `useFooter`.
 */
export const footer = $state<{ context: FooterContext | null }>({ context: null });

/** Registers the page's footer context; call inside the page's component script. */
export function useFooter(get: () => FooterContext) {
	$effect(() => {
		footer.context = get();
		return () => {
			footer.context = null;
		};
	});
}
