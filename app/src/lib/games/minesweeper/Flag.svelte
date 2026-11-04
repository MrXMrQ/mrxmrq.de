<script lang="ts">
	/**
	 * The flag on a cell: a red pennant with a dark rim on a dark pole, 12 × 12 pixels, so `size` is
	 * 12 or 24. Rim and pole are dark in both themes: red alone is too close to the orange of the
	 * covered cells, the rim keeps the shape clear on light and dark cells alike.
	 */
	let { size = 12 }: { size?: 12 | 24 } = $props();
</script>

<svg viewBox="0 0 12 12" width={size} height={size} shape-rendering="crispEdges" aria-hidden="true">
	<!-- the pennant points right, so it never looks like Monocraft's 1 -->
	<path class="dark" d="M5 1h4v3H5zM5 2h6v3H5zM5 3h7v3H5zM5 4h6v3H5zM5 5h4v3H5zM3 1h2v9H3zM2 9h4v1H2zM1 10h6v1H1z" />
	<path class="cloth" d="M5 2h3v1H5zM5 3h5v1H5zM5 4h6v1H5zM5 5h5v1H5zM5 6h3v1H5z" />
</svg>

<style>
	svg {
		display: block;
		flex: none;
	}

	/* the light theme's ink, also on the dark theme's cells */
	.dark {
		fill: #16120f;
	}

	.cloth {
		fill: var(--redstone);
	}
</style>
