<script lang="ts">
	import { sprite, SPRITE_SIZE } from './pieces';

	/** One pixel piece ('K' white king, 'q' black queen, …), as big as its box. */
	let { piece }: { piece: string } = $props();

	const parts = $derived(sprite(piece));
	const black = $derived(piece === piece.toLowerCase());
</script>

<svg class="piece" class:black viewBox="0 0 {SPRITE_SIZE} {SPRITE_SIZE}" shape-rendering="crispEdges" aria-hidden="true">
	<path class="o" d={parts.o} />
	<path class="f" d={parts.f} />
	<path class="s" d={parts.s} />
	<path class="h" d={parts.h} />
</svg>

<style>
	/* fixed colours: the pieces look the same in both themes */
	.piece {
		--o: #24190f;
		--f: #fbf3e1;
		--s: #d4c19b;
		--h: #ffffff;
		display: block;
		width: 100%;
		height: 100%;
	}

	.black {
		--o: #0d0a0c;
		--f: #3d3546;
		--s: #272130;
		--h: #74698a;
	}

	.o {
		fill: var(--o);
	}

	.f {
		fill: var(--f);
	}

	.s {
		fill: var(--s);
	}

	.h {
		fill: var(--h);
	}
</style>
