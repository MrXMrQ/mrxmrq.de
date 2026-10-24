<script lang="ts">
	import { onNavigate } from '$app/navigation';
	import { page } from '$app/state';
	// imported (not in static/) so it is bundled with the build and never served stale from a cache
	import logo from '$lib/assets/logo.svg';
	import SiteFooter from '$lib/components/SiteFooter.svelte';
	import Header from './Header.svelte';
	import './layout.css';

	let { children } = $props();

	// Pages made of bands (Minecraft) run straight into the footer band.
	const banded = $derived(page.url.pathname.startsWith('/minecraft'));

	// Smooth cross-fade between pages where the View Transitions API is available.
	onNavigate((navigation) => {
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
	<link rel="icon" href={logo} type="image/svg+xml" />
</svelte:head>

<div class="app" id="top">
	<Header />

	<main class:banded>
		{@render children()}
	</main>

	<SiteFooter />
</div>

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
