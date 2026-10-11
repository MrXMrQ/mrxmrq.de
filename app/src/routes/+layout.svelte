<script lang="ts">
	import { onNavigate } from '$app/navigation';
	import Header from './Header.svelte';
	import './layout.css';

	let { children } = $props();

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

<div class="app">
	<Header />

	<main>
		{@render children()}
	</main>

	<footer>
		<div class="wrap foot">
			<span class="mono">mrxmrq.de</span>
			<span class="note">Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt.</span>
		</div>
	</footer>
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
