<script lang="ts">
	import { tr } from '$lib/i18n';
	import { veil, type VeilKind } from './veil';

	/**
	 * In front of a daily puzzle that isn't started yet: opening the page starts nothing, the clock
	 * of the run begins with this button (GameRun.peek, then GameRun.start). Behind it a pixelated
	 * picture of a board; the real puzzle only arrives with the start (veil.ts). Once started it never
	 * comes back that day: what is there to see then is the board itself.
	 */
	let {
		kind,
		day,
		tone,
		busy = false,
		note,
		onstart
	}: {
		kind: VeilKind;
		day: string;
		tone: string;
		busy?: boolean;
		note?: string;
		onstart: () => void;
	} = $props();

	const picture = $derived(veil(kind, day));
</script>

<div class="gate {kind}" data-tone={tone} style:--ratio={picture.width / picture.height}>
	<svg class="picture" viewBox="0 0 {picture.width} {picture.height}" shape-rendering="crispEdges" aria-hidden="true">
		{#each picture.layers as layer (layer.tone)}
			<path class={layer.tone} d={layer.d} />
		{/each}
	</svg>
	<div class="panel box flat">
		<p class="big">{tr('Bereit?', 'Ready?')}</p>
		<button class="btn" data-tone={tone} disabled={busy} onclick={onstart}>Start</button>
		<p class="small">{note ?? tr('Die Zeit läuft erst, wenn du startest.', 'The clock only runs once you start.')}</p>
	</div>
</div>

<style>
	/* as big as the board that follows, so nothing jumps when it starts */
	.gate {
		--side: max(280px, min(var(--room, 520px), var(--most, 560px)));
		display: grid;
		width: min(calc(var(--side) * var(--ratio)), 100vw - 2 * var(--gutter));
		max-width: 100%;
		margin-inline: auto;
	}

	.gate.wordle {
		--most: 410px;
	}

	.gate.zip {
		--most: 452px;
	}

	.gate.sudoku,
	.gate.zip {
		padding: 4px;
		background: var(--ink);
		box-shadow: var(--drop);
	}

	.picture,
	.panel {
		grid-area: 1 / 1;
	}

	.picture {
		display: block;
		width: 100%;
		height: auto;
	}

	.paper {
		fill: var(--white);
	}

	.shade {
		fill: color-mix(in srgb, var(--ink) 9%, var(--white));
	}

	.mid {
		fill: color-mix(in srgb, var(--ink) 22%, var(--white));
	}

	/* blurred ink is never black */
	.ink {
		fill: color-mix(in srgb, var(--ink) 42%, var(--white));
	}

	.hit {
		fill: var(--grass);
	}

	.near {
		fill: var(--gold);
	}

	.miss {
		fill: #3b3a48;
	}

	.trail {
		fill: var(--tone);
	}

	.panel {
		display: grid;
		justify-items: center;
		gap: 12px;
		place-self: center;
		width: min(calc(100% - 32px), 300px);
		text-align: center;
	}

	.big {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
	}

	.small {
		margin: 0;
		font-size: 0.85rem;
		color: var(--ink-soft);
	}
</style>
