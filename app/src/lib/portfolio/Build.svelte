<script lang="ts">
	/**
	 * A screenshot that puts itself together while it scrolls into view (--a from Stage, 0 → 1).
	 * The picture is cut into cols × rows pieces that fly in from all sides: each from the
	 * direction it lies in (corners from the corners, edges from their edge, the middle from a
	 * random side), showing its edges until it sits. They arrive within [start, start + span] of
	 * --a, over a faint grid of the empty slots. The whole picture lies under the pieces and fades
	 * in at the very end, hiding their seams; at --a: 1 every piece rests exactly in place (no JS /
	 * reduced motion: complete from the start).
	 */
	let {
		src,
		alt,
		ratio,
		cols = 6,
		rows = 4,
		start = 0.04,
		span = 0.62,
		seed = 1
	}: { src: string; alt: string; ratio: number; cols?: number; rows?: number; start?: number; span?: number; seed?: number } = $props();

	// small deterministic PRNG (mulberry32), so server and browser cut the same pieces
	function random(s: number) {
		return () => {
			s = (s + 0x6d2b79f5) | 0;
			let t = Math.imul(s ^ (s >>> 15), 1 | s);
			t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
			return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
		};
	}

	const pieces = $derived.by(() => {
		const rnd = random(seed * 9973);
		const out = [];
		for (let r = 0; r < rows; r++) {
			for (let c = 0; c < cols; c++) {
				// where the piece lies, -1 … 1 from the middle
				const vx = cols > 1 ? (c / (cols - 1)) * 2 - 1 : 0;
				const vy = rows > 1 ? (r / (rows - 1)) * 2 - 1 : 0;
				const angle = Math.hypot(vx, vy) > 0.3 ? Math.atan2(vy, vx) + (rnd() - 0.5) * 0.5 : rnd() * Math.PI * 2;
				const distance = 220 + rnd() * 260;
				out.push({
					x: cols > 1 ? (c * 100) / (cols - 1) : 0,
					y: rows > 1 ? (r * 100) / (rows - 1) : 0,
					dx: Math.round(Math.cos(angle) * distance * 1.25),
					// a little from below on top: the picture rises with the scroll
					dy: Math.round(Math.sin(angle) * distance * 0.8 + 50),
					d: (start + rnd() * span * 0.45).toFixed(3)
				});
			}
		}
		return out;
	});

	// every piece flies for this share of --a; the last one has landed at start + span
	const len = $derived(span * 0.55);
	const end = $derived(start + span);
</script>

<div class="build" style:aspect-ratio={ratio} style:--cols={cols} style:--rows={rows} style:--len={len.toFixed(3)} style:--end={end.toFixed(3)}>
	<img class="whole" {src} {alt} loading="lazy" decoding="async" />
	<div class="pieces" aria-hidden="true">
		{#each pieces as p, i (i)}
			<span
				class="piece-of"
				style:background-image="url({src})"
				style:background-position="{p.x}% {p.y}%"
				style:--dx="{p.dx}px"
				style:--dy="{p.dy}px"
				style:--d={p.d}
			></span>
		{/each}
	</div>
</div>

<style>
	.build {
		position: relative;
		/* the empty slots: a faint grid, covered as the pieces land */
		background:
			linear-gradient(90deg, rgb(255 255 255 / 0.06) 1px, transparent 1px) 0 0 / calc(100% / var(--cols)) calc(100% / var(--rows)),
			linear-gradient(rgb(255 255 255 / 0.06) 1px, transparent 1px) 0 0 / calc(100% / var(--cols)) calc(100% / var(--rows)),
			var(--night);
	}

	.whole {
		position: absolute;
		inset: 0;
		display: block;
		width: 100%;
		height: 100%;
		object-fit: cover;
		/* in at the very end, under the pieces: hides their seams */
		opacity: clamp(0, (var(--a, 1) - var(--end)) / 0.05, 1);
	}

	.pieces {
		position: absolute;
		inset: 0;
		display: grid;
		grid-template-columns: repeat(var(--cols), minmax(0, 1fr));
		grid-template-rows: repeat(var(--rows), minmax(0, 1fr));
	}

	/*
	 * One piece: --t runs 0 → 1 from --d on; on the way it flies from (--dx, --dy) into its slot
	 * (ease-out cubic) and shows a dark edge and a light top bevel that fade as it settles.
	 */
	.piece-of {
		--t: clamp(0, (var(--a, 1) - var(--d)) / var(--len), 1);
		--r: calc((1 - var(--t)) * (1 - var(--t)) * (1 - var(--t)));
		position: relative;
		background-size: calc(var(--cols) * 100%) calc(var(--rows) * 100%);
		translate: calc(var(--dx) * var(--r) * var(--spread, 1)) calc(var(--dy) * var(--r) * var(--spread, 1));
		opacity: clamp(0, var(--t) * 3, 1);
		box-shadow:
			inset 0 0 0 2px rgb(0 0 0 / calc((1 - var(--t)) * 0.6)),
			inset 0 3px 0 0 rgb(255 255 255 / calc((1 - var(--t)) * 0.35)),
			0 calc((1 - var(--t)) * 10px) calc((1 - var(--t)) * 16px) rgb(0 0 0 / calc((1 - var(--t)) * 0.3));
	}
</style>
