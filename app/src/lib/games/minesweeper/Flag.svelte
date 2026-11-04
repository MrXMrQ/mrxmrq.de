<script lang="ts">
	/** The flag on a cell: a red pennant on a dark pole, 8 × 8 pixels (two colours, unlike PixelIcon). */
	let { size = 16 }: { size?: number } = $props();
</script>

<svg viewBox="0 0 8 8" width={size} height={size} shape-rendering="crispEdges" aria-hidden="true">
	<!-- the pennant points right, so it never looks like Monocraft's 1 -->
	<path class="cloth" d="M3 0h2v1H3zM3 1h4v1H3zM3 2h5v1H3zM3 3h4v1H3zM3 4h2v1H3z" />
	<path class="pole" d="M2 0h1v7H2zM0 7h6v1H0z" />
</svg>

<style>
	svg {
		display: block;
		flex: none;
	}

	.cloth {
		fill: var(--redstone);
	}

	.pole {
		fill: var(--ink);
	}
</style>
