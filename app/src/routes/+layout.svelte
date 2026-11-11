<script lang="ts">
	import { onNavigate } from '$app/navigation';
	import { page } from '$app/state';
	import { onMount, tick } from 'svelte';
	import { account, loadAccount } from '$lib/account.svelte';
	import { watchGamecenter } from '$lib/gamecenter/store.svelte';
	import Toasts from '$lib/gamecenter/Toasts.svelte';
	import { preferredLang, setLang } from '$lib/i18n';
	// imported (not in static/) so it is bundled with the build and never served stale from a cache
	import monocraft from '$lib/assets/Monocraft.woff2?url';
	import ogImage from '$lib/assets/og.png';
	import SiteFooter from '$lib/components/SiteFooter.svelte';
	import { sectionOf } from '$lib/nav';
	import Header from './Header.svelte';
	import './layout.css';

	const SITE = 'https://mrxmrq.de';

	let { children } = $props();

	// who is logged in (the pages are static, so this is only known in the browser)
	onMount(loadAccount);

	// coins, notifications and toasts of the Gamecenter while someone is logged in
	$effect(() => {
		if (account.user?.name) return watchGamecenter();
	});

	// the language: pages are prerendered in German, English switches after hydration (no
	// mismatch); app.html hid the page meanwhile for English visitors
	onMount(() => {
		setLang(preferredLang(), false);
		tick().then(() => document.documentElement.classList.remove('lang-wait'));
	});

	// Pages made of bands (Minecraft, Games, Konto) run straight into the footer band.
	const banded = $derived(!!page.error || !!sectionOf(page.url.pathname)?.banded);
	// The scenes of /aio1/ to /aio3/ are shown on an LCD: they fill the window, without the site around them.
	const bare = $derived(!page.error && /^\/aio[123]\/$/.test(page.url.pathname));

	/**
	 * Back/forward: the stats of a page are fetched after it rendered, so it is still short when
	 * SvelteKit restores the scroll position and the browser would clamp it (a jump to the top).
	 * The document keeps the height the position needs until the content has caught up.
	 */
	function holdHeight(y: number, rendered: Promise<void>) {
		const root = document.documentElement;
		const needed = y + innerHeight;
		const observer = new ResizeObserver(() => {
			if (document.body.offsetHeight >= needed) release();
		});
		const release = () => {
			observer.disconnect();
			clearTimeout(timer);
			root.style.minHeight = '';
		};
		const timer = setTimeout(release, 4000);
		root.style.minHeight = `${needed}px`;
		// measure the new page, not the old one that is still on screen right now
		rendered.then(() => observer.observe(document.body), release);
	}

	onNavigate((navigation) => {
		// In-page links scroll smoothly (scroll-behavior in layout.css), but SvelteKit's reset to
		// the top (or back to the old position) after a page change must be instant: smooth, it
		// would start after the page faded in and visibly race up the whole page.
		const root = document.documentElement;
		root.style.scrollBehavior = 'auto';
		navigation.complete.finally(() => (root.style.scrollBehavior = '')).catch(() => {});

		const restore = navigation.type === 'popstate' ? navigation.to?.scroll?.y : 0;
		if (restore) holdHeight(restore, navigation.complete);

		// Smooth cross-fade between pages where the View Transitions API is available.
		if (!document.startViewTransition) return;
		return new Promise((resolve) => {
			document.startViewTransition(async () => {
				resolve();
				await navigation.complete;
			});
		});
	});
</script>

<svelte:head>
	{#if !bare}<link rel="preload" href={monocraft} as="font" type="font/woff2" crossorigin="anonymous" />{/if}
	<!-- link previews (Discord, messengers): title and description come from the page itself; the
	     scenes stay a secret -->
	{#if !page.error && !bare}
		<link rel="canonical" href="{SITE}{page.url.pathname}" />
		<meta property="og:site_name" content="mrxmrq" />
		<meta property="og:type" content="website" />
		<meta property="og:url" content="{SITE}{page.url.pathname}" />
		<meta property="og:image" content="{SITE}{ogImage}" />
		<meta property="og:image:width" content="1200" />
		<meta property="og:image:height" content="630" />
		<meta name="twitter:card" content="summary_large_image" />
	{/if}
</svelte:head>

{#if bare}
	{@render children()}
{:else}
	<div class="app" id="top">
		<Header />

		<main class:banded>
			{@render children()}
		</main>

		<SiteFooter />
	</div>
	<Toasts />
{/if}

<style>
	.app {
		display: flex;
		flex-direction: column;
		min-height: 100vh;
	}

	main {
		flex: 1;
		padding-bottom: calc(var(--space-block) + var(--teeth));
	}

	main.banded {
		padding-bottom: 0;
	}
</style>
