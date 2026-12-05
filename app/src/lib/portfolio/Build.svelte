<script lang="ts">
	/**
	 * A screenshot that is built block by block while it scrolls into view (--a from Stage, 0 → 1).
	 * The picture is cut into cols × rows blocks; each is placed like a block in a building game:
	 * it drops in small from above, grows into its slot and shows its edges until it sits. They
	 * are placed in a diagonal sweep from the bottom corner on the path's side (`flip`: the right
	 * one), within [start, start + span] of --a. An empty grid marks the slots before they fill.
	 * The whole picture lies under the blocks and fades in at the very end, hiding their seams;
	 * at --a: 1 every block rests exactly in place (no JS / reduced motion: complete from the start).
	 */
	let {
		src,
		alt,
		ratio,
		cols = 10,
		rows = 6,
		start = 0.04,
		span = 0.62,
		flip = false,
		seed = 1
	}: { src: string; alt: string; ratio: number; cols?: number; rows?: number; start?: number; span?: number; flip?: boolean; seed?: number } = $props();

	// small deterministic PRNG (mulberry32), so server and browser place the same blocks
	function random(s: number) {
		return () => {
			s = (s + 0x6d2b79f5) | 0;
			let t = Math.imul(s ^ (s >>> 15), 1 | s);
			t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
			return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
		};
	}

	const blocks = $derived.by(() => {
		const rnd = random(seed * 9973);
		const last = cols - 1 + rows - 1;
		const out = [];
		for (let r = 0; r < rows; r++) {
			for (let c = 0; c < cols; c++) {
				// distance from the bottom corner where building starts
				const order = (rows - 1 - r + (flip ? cols - 1 - c : c)) / last;
				out.push({
					x: cols > 1 ? (c * 100) / (cols - 1) : 0,
					y: rows > 1 ? (r * 100) / (rows - 1) : 0,
					d: (start + span * (order * 0.86 + rnd() * 0.14)).toFixed(3)
				});
			}
		}
		return out;
	});

	const end = $derived(start + span);
</script>

<div class="build" style:aspect-ratio={ratio} style:--cols={cols} style:--rows={rows} style:--end={end.toFixed(3)}>
	<img class="whole" {src} {alt} loading="lazy" decoding="async" />
	<div class="blocks" aria-hidden="true">
		{#each blocks as b, i (i)}
			<span class="block" style:background-image="url({src})" style:background-position="{b.x}% {b.y}%" style:--d={b.d}></span>
		{/each}
	</div>
</div>

<style>
	.build {
		position: relative;
		overflow: hidden;
		/* the empty slots: a faint grid, covered as the blocks land */
		background:
			linear-gradient(90deg, rgb(255 255 255 / 0.07) 1px, transparent 1px) 0 0 / calc(100% / var(--cols)) calc(100% / var(--rows)),
			linear-gradient(rgb(255 255 255 / 0.07) 1px, transparent 1px) 0 0 / calc(100% / var(--cols)) calc(100% / var(--rows)),
			var(--night);
	}

	.whole {
		position: absolute;
		inset: 0;
		display: block;
		width: 100%;
		height: 100%;
		object-fit: cover;
		/* in at the very end, under the blocks: hides their seams */
		opacity: clamp(0, (var(--a, 1) - var(--end)) / 0.06, 1);
	}

	.blocks {
		position: absolute;
		inset: 0;
		display: grid;
		grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
		grid-template-rows: repeat(var(--rows), minmax(0, 1fr));
	}

	/*
	 * One block: --t runs 0 → 1 from --d on; on the way it drops from 40px above, grows from
	 * 40 % to full size and shows a dark edge and a light top bevel that fade as it settles.
	 */
	.block {
		--t: clamp(0, (var(--a, 1) - var(--d)) / 0.2, 1);
		--r: calc((1 - var(--t)) * (1 - var(--t)));
		background-size: calc(var(--cols) * 100%) calc(var(--rows) * 100%);
		transform: translateY(calc(var(--r) * -40px)) scale(calc(1 - var(--r) * 0.6));
		opacity: clamp(0, var(--t) * 3, 1);
		box-shadow:
			inset 0 0 0 2px rgb(0 0 0 / calc((1 - var(--t)) * 0.55)),
			inset 0 3px 0 0 rgb(255 255 255 / calc((1 - var(--t)) * 0.35));
	}
</style>
