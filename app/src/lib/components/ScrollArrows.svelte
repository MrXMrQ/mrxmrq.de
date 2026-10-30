<script lang="ts">
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/**
	 * Arrows at the ends of a row that scrolls sideways, in a parent with `position: relative`. The
	 * row shows no scrollbar: they tell that there is more, and a mouse has no other way there. The
	 * links of the row stay reachable by keyboard, so the arrows are left out of the tab order.
	 */
	let { row, more }: { row?: HTMLElement; more: { left: boolean; right: boolean } } = $props();

	function nudge(side: number) {
		const behavior = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
		row?.scrollBy({ left: side * row.clientWidth * 0.7, behavior });
	}
</script>

{#if more.left}
	<button class="arrow left" tabindex="-1" aria-hidden="true" onclick={() => nudge(-1)}><PixelIcon name="chevron" size={16} /></button>
{/if}
{#if more.right}
	<button class="arrow right" tabindex="-1" aria-hidden="true" onclick={() => nudge(1)}><PixelIcon name="chevron" size={16} /></button>
{/if}

<style>
	.arrow {
		position: absolute;
		inset-block: var(--arrow-inset, 2px);
		z-index: 1;
		display: grid;
		place-items: center;
		width: 36px;
		padding: 0;
		border: 0;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		cursor: pointer;
	}

	.left {
		left: 2px;
	}

	.right {
		right: 2px;
	}

	/* the chevron of the menus points down */
	.left :global(svg) {
		rotate: 90deg;
	}

	.right :global(svg) {
		rotate: -90deg;
	}
</style>
