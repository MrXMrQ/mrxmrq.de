<script lang="ts">
	/** Loading placeholder grid for tiles or boards. */
	let { count = 4, height = 110, min = 200 }: { count?: number; height?: number; min?: number } =
		$props();
</script>

<div class="grid" style:--min="{min}px" aria-busy="true" aria-label="Zahlen werden geladen">
	{#each { length: count }, i (i)}
		<span class="skeleton" style:height="{height}px"></span>
	{/each}
</div>
