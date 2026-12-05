<script lang="ts">
	import { onMount } from 'svelte';

	/**
	 * The path through the projects: a pixel snake that runs down beside each stop and winds
	 * across the gap to the other side before the next one. It is drawn up to the middle of the
	 * screen while scrolling, each stretch in the tone of the stop it leads to, with the walker
	 * (the year) at its head. On narrow screens it runs straight down the left lane.
	 *
	 * The stops are the elements with `data-stop` inside `container` (their value is the index
	 * reported to `onactive`), the lanes are the container's side paddings (`--lane` wide).
	 * Everything is laid on a grid of C px and drawn with axis-parallel strokes, so it stays crisp.
	 */
	let {
		container,
		tones,
		year,
		onactive
	}: {
		container: HTMLElement | undefined;
		/** tone per stop, in the order of the stops */
		tones: string[];
		year: string;
		onactive: (stop: number) => void;
	} = $props();

	const C = 12;

	interface Segment {
		/** y range in px that scrolls this segment */
		y0: number;
		y1: number;
		/** cell index range */
		i0: number;
		i1: number;
	}

	let width = $state(0);
	/** lanes on both sides; otherwise one narrow lane, where the walker is only a block */
	let wide = $state(true);
	let height = $state(0);
	let cells: [number, number][] = [];
	let segments: Segment[] = [];
	/** cell index of each stop's node */
	let nodeAt: number[] = [];
	let stopIds: number[] = [];
	let groups = $state<{ d: string; len: number; from: number; tone: string }[]>([]);
	let full = $state('');
	let total = $state(0);
	let nodes = $state<{ x: number; y: number; tone: string }[]>([]);
	let drawn = $state(0);
	let head = $state({ x: 0, y: 0 });
	let walker: HTMLElement | undefined = $state();
	let reachedCount = $state(0);
	let lastActive = Number.NaN;

	const center = (c: number) => c * C + C / 2;

	/** Polyline through the cell centres, only the corners. */
	function polyline(list: [number, number][]) {
		if (!list.length) return '';
		let d = `M${center(list[0][0])} ${center(list[0][1])}`;
		for (let i = 1; i < list.length; i++) {
			const [c, r] = list[i];
			const next = list[i + 1];
			const prev = list[i - 1];
			// keep a point only where the direction changes (or at the end)
			if (next && next[0] - c === c - prev[0] && next[1] - r === r - prev[1]) continue;
			d += `L${center(c)} ${center(r)}`;
		}
		return d;
	}

	function build() {
		if (!container) return;
		const box = container.getBoundingClientRect();
		const style = getComputedStyle(container);
		const lane = parseFloat(style.getPropertyValue('--lane')) || 0;
		const padL = parseFloat(style.paddingLeft);
		const padR = parseFloat(style.paddingRight);
		width = Math.round(box.width);
		height = Math.round(box.height);
		wide = padR > lane;
		const left = Math.floor((padL - lane / 2) / C);
		const right = wide ? Math.floor((width - padR + lane / 2) / C) : left;

		const stops = [...container.querySelectorAll<HTMLElement>('[data-stop]')].map((el) => {
			const r = el.getBoundingClientRect();
			return { id: Number(el.dataset.stop), top: r.top - box.top, bottom: r.bottom - box.top };
		});
		stopIds = stops.map((s) => s.id);

		const list: [number, number][] = [];
		const segs: Segment[] = [];
		const at: number[] = [];
		const push = (c: number, r: number) => {
			const last = list[list.length - 1];
			if (last && last[0] === c && last[1] === r) return;
			// 4-connected: a diagonal step becomes a horizontal and a vertical one
			if (last && last[0] !== c && last[1] !== r) list.push([c, last[1]]);
			list.push([c, r]);
		};
		const down = (c: number, toRow: number) => {
			const i0 = list.length - 1;
			const r0 = list[i0][1];
			for (let r = r0 + 1; r <= toRow; r++) push(c, r);
			segs.push({ y0: center(r0), y1: center(toRow), i0, i1: list.length - 1 });
		};

		stops.forEach((stop, k) => {
			const col = k % 2 === 0 ? left : right;
			const nodeRow = Math.round((stop.top + 18) / C);
			if (k === 0) push(col, Math.max(0, nodeRow - 2));
			else {
				// across the gap above this stop, from the lane of the last one to this one's
				const from = list[list.length - 1];
				const startRow = Math.max(from[1], Math.round((stops[k - 1].bottom + 30) / C));
				down(from[0], startRow);
				const endRow = Math.max(startRow + 2, Math.round((stop.top - 30) / C));
				const i0 = list.length - 1;
				const dc = col - from[0];
				const dr = endRow - startRow;
				const steps = Math.max(8, (Math.abs(dc) + dr) * 3);
				for (let s = 1; s <= steps; s++) {
					const t = s / steps;
					// cubic bezier with vertical tangents at both ends: an S across the gap
					const u = 1 - t;
					const x = from[0] * (u * u * u + 3 * u * u * t) + col * (3 * u * t * t + t * t * t);
					const y = startRow * (u * u * u) + (startRow + dr * 0.5) * 3 * u * u * t + (endRow - dr * 0.5) * 3 * u * t * t + endRow * t * t * t;
					push(Math.round(x), Math.max(list[list.length - 1][1], Math.round(y)));
				}
				segs.push({ y0: center(startRow), y1: center(endRow), i0, i1: list.length - 1 });
			}
			down(col, Math.max(list[list.length - 1][1], nodeRow));
			at.push(list.length - 1);
		});
		// a short tail below the last stop
		if (list.length) down(list[list.length - 1][0], list[list.length - 1][1] + 4);

		cells = list;
		segments = segs;
		nodeAt = at;
		total = Math.max(0, (list.length - 1) * C);
		full = polyline(list);
		groups = at.map((end, k) => {
			const start = k ? at[k - 1] : 0;
			return { d: polyline(list.slice(start, end + 1)), len: (end - start) * C, from: start * C, tone: tones[k] ?? 'gold' };
		});
		nodes = at.map((i, k) => ({ x: center(list[i][0]), y: center(list[i][1]), tone: tones[k] ?? 'gold' }));
		update();
	}

	function update() {
		frame = 0;
		if (!container || !cells.length) return;
		const top = container.getBoundingClientRect().top;
		const y = innerHeight / 2 - top;
		// drawn length: along the segment whose y range holds the middle of the screen
		let d = 0;
		for (const s of segments) {
			if (y <= s.y0) break;
			const f = Math.min(1, (y - s.y0) / Math.max(1, s.y1 - s.y0));
			d = (s.i0 + f * (s.i1 - s.i0)) * C;
			if (y < s.y1) break;
		}
		if (y > (segments.at(-1)?.y1 ?? 0)) d = total;
		d = Math.round(Math.min(total, Math.max(0, d)));
		drawn = d;
		const i = Math.min(cells.length - 1, Math.floor(d / C));
		const j = Math.min(cells.length - 1, i + 1);
		const f = d / C - i;
		head = {
			x: Math.round(center(cells[i][0]) + (cells[j][0] - cells[i][0]) * C * f),
			y: Math.round(center(cells[i][1]) + (cells[j][1] - cells[i][1]) * C * f)
		};
		let reached = 0;
		for (const n of nodeAt) if (n * C <= d) reached++;
		reachedCount = reached;
		const active = reached ? stopIds[reached - 1] : stopIds[0];
		if (active !== lastActive) {
			lastActive = active;
			onactive(active);
		}
	}

	let frame = 0;
	const onScroll = () => {
		frame ||= requestAnimationFrame(update);
	};

	let pending = 0;
	const rebuild = () => {
		cancelAnimationFrame(pending);
		pending = requestAnimationFrame(build);
	};

	onMount(() => {
		addEventListener('scroll', onScroll, { passive: true });
		addEventListener('resize', rebuild);
		return () => {
			removeEventListener('scroll', onScroll);
			removeEventListener('resize', rebuild);
			cancelAnimationFrame(frame);
			cancelAnimationFrame(pending);
		};
	});

	// the container is bound by the page after this component mounted: watch it once it is there.
	// Its height changes while fonts and pictures load, and every stop moves with it.
	$effect(() => {
		if (!container) return;
		const observer = new ResizeObserver(rebuild);
		observer.observe(container);
		rebuild();
		return () => observer.disconnect();
	});

	// the walker's box is measured, so its text lands on whole pixels
	const walkerPos = $derived.by(() => {
		const w = walker?.offsetWidth ?? 0;
		const h = walker?.offsetHeight ?? 0;
		void year;
		return { x: head.x - Math.round(w / 2), y: head.y - Math.round(h / 2) };
	});
</script>

<div class="snake" aria-hidden="true">
	{#if width && height}
		<svg {width} {height} viewBox="0 0 {width} {height}" shape-rendering="crispEdges">
			<path class="ahead" d={full} />
			<path class="outline" d={full} stroke-dasharray="{total} {total}" stroke-dashoffset={total - drawn} />
			{#each groups as g, k (k)}
				<path class="body" data-tone={g.tone} d={g.d} stroke-dasharray="{g.len + 1} {g.len + 1}" stroke-dashoffset={g.len + 1 - Math.min(g.len + 1, Math.max(0, drawn - g.from))} />
			{/each}
			{#each nodes as n, k (k)}
				<rect class="node" class:reached={k < reachedCount} data-tone={n.tone} x={n.x - 12} y={n.y - 12} width="24" height="24" />
			{/each}
		</svg>
		<span class="walker" class:compact={!wide} bind:this={walker} style:translate="{walkerPos.x}px {walkerPos.y}px">
			{#key year}<span class="year">{year}</span>{/key}
		</span>
	{/if}
</div>

<style>
	.snake {
		position: absolute;
		inset: 0;
		z-index: 0;
		pointer-events: none;
	}

	svg {
		position: absolute;
		inset: 0;
		overflow: visible;
	}

	path {
		fill: none;
		stroke-linejoin: miter;
		stroke-linecap: butt;
	}

	/* ahead: stepping stones */
	.ahead {
		stroke: color-mix(in srgb, var(--line) 22%, transparent);
		stroke-width: 12;
		stroke-dasharray: 12 12;
	}

	.outline {
		stroke: var(--line);
		stroke-width: 20;
	}

	.body {
		stroke: var(--tone);
		stroke-width: 12;
	}

	.node {
		fill: var(--paper);
		stroke: var(--line);
		stroke-width: 4;
		transition: fill var(--slow) var(--ease);
	}

	.node.reached {
		fill: var(--tone);
	}

	.walker {
		position: absolute;
		top: 0;
		left: 0;
		z-index: 2;
	}

	.year {
		display: block;
		padding: 7px 10px;
		background: var(--walk-tone, var(--gold));
		color: var(--on-tone);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
		white-space: nowrap;
		box-shadow: var(--bevel), var(--outline), var(--drop);
		animation: step-in 260ms var(--ease) both;
	}

	.compact .year {
		width: 20px;
		height: 20px;
		padding: 0;
		overflow: hidden;
		font-size: 0;
		box-shadow: var(--bevel), var(--outline);
	}

	@keyframes step-in {
		from {
			opacity: 0;
		}
	}
</style>
