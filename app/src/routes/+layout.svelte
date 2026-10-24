<script lang="ts">
	import { onNavigate } from '$app/navigation';
	import { page } from '$app/state';
	// imported (not in static/) so it is bundled with the build and never served stale from a cache
	import logo from '$lib/assets/logo.svg';
	import Header from './Header.svelte';
	import './layout.css';

	let { children } = $props();

	// The Minecraft pages bring their own, bigger footer (McFooter).
	const ownFooter = $derived(page.url.pathname.startsWith('/minecraft'));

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

	<main class:flush={ownFooter}>
		{@render children()}
	</main>

	{#if !ownFooter}
		<footer>
			<div class="wrap foot">
				<span class="mono">mrxmrq.de</span>
				<span class="note">Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt.</span>
			</div>
		</footer>
	{/if}
</div>

<style>
	.app {
		display: flex;
		flex-direction: column;
		min-height: 100vh;
	}

	main {
		flex: 1;
		padding-bottom: var(--space-block);
	}

	/* pages made of bands end with their own footer band */
	main.flush {
		display: flex;
		flex-direction: column;
		padding-bottom: 0;
	}

	footer {
		box-shadow: 0 -2px 0 0 var(--line);
		background: var(--paper-2);
	}

	.foot {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 8px 24px;
		padding-block: 22px;
		font-size: 0.85rem;
	}

	.note {
		color: var(--ink-soft);
	}
</style>
