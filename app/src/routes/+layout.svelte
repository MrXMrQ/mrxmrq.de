<script lang="ts">
	import Header from './Header.svelte';
	import './layout.css';

	let { children } = $props();
</script>

<div class="app">
	<Header />

	<main>
		{@render children()}
	</main>

	<footer>
		<div class="wrap foot">
			<span class="mono">mrxmrq.de</span>
			<span class="muted">Kein offizielles Minecraft-Produkt. Nicht von Mojang oder Microsoft genehmigt.</span>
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
		background: var(--ink);
		color: var(--paper);
	}

	.foot {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 8px 24px;
		padding-block: 24px;
		font-size: 0.875rem;
	}

	.foot .muted {
		color: color-mix(in srgb, var(--paper) 65%, transparent);
	}
</style>
