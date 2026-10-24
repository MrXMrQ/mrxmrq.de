<script lang="ts">
	import { blockTexture, type BlockType } from './blocks';

	/** A pixel block with outline, drop shadow and light from the top left. Size: multiple of 16. */
	let { type, size = 64, seed = 1 }: { type: BlockType; size?: number; seed?: number } = $props();

	const texture = $derived(blockTexture(type, seed));
</script>

<span class="pblock" style:--size="{size}px">
	<svg viewBox="0 0 16 16" width={size} height={size} shape-rendering="crispEdges" aria-hidden="true">
		{#each texture.paths as path (path.color)}
			<path fill={path.color} d={path.d} />
		{/each}
	</svg>
</span>

<style>
	.pblock {
		position: relative;
		display: block;
		width: var(--size);
		height: var(--size);
		box-shadow: var(--outline), var(--drop);
	}

	svg {
		display: block;
	}

	/* light from the top left, shade to the bottom right */
	.pblock::after {
		content: '';
		position: absolute;
		inset: 0;
		background: linear-gradient(135deg, rgb(255 255 255 / 0.2), transparent 45%, rgb(0 0 0 / 0.18));
		pointer-events: none;
	}
</style>
