<script lang="ts">
	import { untrack } from 'svelte';
	import { tr } from '$lib/i18n';
	import { colorOf } from './spots';

	/**
	 * The roulette wheel. It stands still; only the ball moves: it runs round the rim, slows down
	 * and drops into the pocket the server drew (`spin`), then `onlanded` tells the table. Nothing
	 * on the page turns, the ball's place is worked out frame by frame. Upright numbers, so none of
	 * them stands on its head.
	 */
	let {
		wheel,
		number = null,
		spin = null,
		rolling = $bindable(false),
		onlanded,
		ontick
	}: {
		wheel: number[];
		/** the number shown in the middle (the last one drawn) */
		number?: number | null;
		/** a new spin to play: `key` changes for every spin */
		spin?: { key: number; number: number; ms: number } | null;
		rolling?: boolean;
		onlanded?: () => void;
		/** the ball passes a pocket (for the clicks), `speed` 0…1 */
		ontick?: (speed: number) => void;
	} = $props();

	const STEP = 360 / 37;
	const R_OUT = 96;
	const R_IN = 64;
	const R_NUM = 87;
	const R_REST = 72; // the ball in its pocket
	const R_TRACK = 100; // the ball on the rim
	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

	const rad = (deg: number) => (deg * Math.PI) / 180;
	const at = (r: number, deg: number) => [r * Math.sin(rad(deg)), -r * Math.cos(rad(deg))] as const;

	function wedge(i: number): string {
		const a = i * STEP - STEP / 2;
		const b = i * STEP + STEP / 2;
		const [x1, y1] = at(R_OUT, a);
		const [x2, y2] = at(R_OUT, b);
		const [x3, y3] = at(R_IN, b);
		const [x4, y4] = at(R_IN, a);
		return `M${x1} ${y1}A${R_OUT} ${R_OUT} 0 0 1 ${x2} ${y2}L${x3} ${y3}A${R_IN} ${R_IN} 0 0 0 ${x4} ${y4}Z`;
	}

	const pockets = $derived(wheel.map((n, i) => ({ n, i, path: wedge(i), label: at(R_NUM, i * STEP), color: colorOf(n) })));
	const angleOf = (n: number) => wheel.indexOf(n) * STEP;

	// the ball: where it is (degrees, radius); it rests in the last pocket
	let ballAngle = $state(untrack(() => (number !== null ? angleOf(number) : 0)));
	let ballR = $state(untrack(() => (number !== null ? R_REST : R_TRACK)));
	let shown = $state<number | null>(untrack(() => number));
	let lastKey = untrack(() => spin?.key ?? null);
	let frame = 0;

	$effect(() => {
		if (!rolling) shown = number;
	});

	$effect(() => {
		const s = spin;
		if (!s || s.key === lastKey) return;
		lastKey = s.key;
		untrack(() => roll(s.number, s.ms));
	});

	$effect(() => () => cancelAnimationFrame(frame));

	const easeOut = (t: number) => 1 - Math.pow(1 - t, 3);

	function roll(target: number, ms: number) {
		cancelAnimationFrame(frame);
		const end = angleOf(target);
		if (reduced || ms < 400) {
			ballAngle = end;
			ballR = R_REST;
			shown = target;
			onlanded?.();
			return;
		}
		rolling = true;
		shown = null;
		// against the clock, several times round, ending on the pocket
		const from = ballAngle;
		const turns = 4;
		const total = turns * 360 + (((from - end) % 360) + 360) % 360;
		const started = performance.now();
		let lastPocket = Math.floor(from / STEP);
		const tick = (now: number) => {
			const t = Math.min(1, (now - started) / ms);
			const angle = from - total * easeOut(t);
			ballAngle = angle;
			// on the rim until three quarters, then it falls into the pockets
			const drop = Math.max(0, (t - 0.72) / 0.28);
			ballR = R_TRACK - (R_TRACK - R_REST) * Math.min(1, drop * 1.25) + (drop > 0.8 && drop < 1 ? Math.sin((drop - 0.8) * 5 * Math.PI) * 3 : 0);
			const pocket = Math.floor(angle / STEP);
			if (pocket !== lastPocket) {
				lastPocket = pocket;
				ontick?.(1 - t);
			}
			if (t < 1) {
				frame = requestAnimationFrame(tick);
			} else {
				ballAngle = end;
				ballR = R_REST;
				rolling = false;
				shown = target;
				onlanded?.();
			}
		};
		frame = requestAnimationFrame(tick);
	}

	const ball = $derived(at(ballR, ballAngle));
	const COLOR_NAME = { green: () => tr('Null', 'Zero'), red: () => tr('Rot', 'Red'), black: () => tr('Schwarz', 'Black') };
</script>

<div class="wheel" role="img" aria-label={shown !== null ? tr(`Kessel: ${shown}`, `Wheel: ${shown}`) : tr('Kessel: die Kugel rollt', 'Wheel: the ball is rolling')}>
	<svg viewBox="-108 -108 216 216" aria-hidden="true">
		<circle class="rim" r="106" />
		<circle class="track" r={R_TRACK + 4} />
		<circle class="track-in" r={R_OUT + 1} />
		{#each pockets as p (p.n)}
			<path class="pocket" data-color={p.color} class:hit={!rolling && shown === p.n} d={p.path} />
		{/each}
		{#each pockets as p (p.n)}
			<text class="pnum" x={p.label[0]} y={p.label[1]}>{p.n}</text>
		{/each}
		<circle class="hub" r={R_IN} />
		<circle class="hub-in" r={R_IN - 8} />
		<circle class="ball-shadow" cx={ball[0] + 1.5} cy={ball[1] + 1.5} r="4" />
		<circle class="ball" cx={ball[0]} cy={ball[1]} r="4" />
	</svg>
	<div class="center">
		{#if shown !== null}
			<span class="result" data-color={colorOf(shown)}>{shown}</span>
			<span class="name">{COLOR_NAME[colorOf(shown)]()}</span>
		{:else if rolling}
			<span class="result idle">…</span>
		{:else}
			<span class="result idle">?</span>
		{/if}
	</div>
</div>

<style>
	.wheel {
		position: relative;
		width: var(--wheel, 300px);
		aspect-ratio: 1;
	}

	svg {
		display: block;
		width: 100%;
		height: 100%;
		filter: drop-shadow(5px 5px 0 rgb(0 0 0 / 0.35));
	}

	.rim {
		fill: #6b3d1e;
		stroke: #16120f;
		stroke-width: 2;
	}

	.track {
		fill: #3a2414;
	}

	.track-in {
		fill: #16120f;
	}

	.pocket {
		stroke: #c9a227;
		stroke-width: 0.6;
	}

	.pocket[data-color='red'] {
		fill: #c92f27;
	}

	.pocket[data-color='black'] {
		fill: #1d1a17;
	}

	.pocket[data-color='green'] {
		fill: #17803d;
	}

	.pocket.hit {
		stroke: var(--gold);
		stroke-width: 2.5;
		filter: brightness(1.35);
	}

	.pnum {
		fill: #fff6e0;
		font-family: var(--font-body);
		font-size: 8px;
		font-weight: 800;
		text-anchor: middle;
		dominant-baseline: central;
	}

	.hub {
		fill: #7a4521;
		stroke: #c9a227;
		stroke-width: 1.5;
	}

	.hub-in {
		fill: #4f2a12;
	}

	.ball {
		fill: #fffaf0;
		stroke: #16120f;
		stroke-width: 1;
	}

	.ball-shadow {
		fill: rgb(0 0 0 / 0.35);
	}

	/* the number in the middle: Monocraft at a pixel size, on its colour */
	.center {
		position: absolute;
		inset: 0;
		display: grid;
		place-content: center;
		justify-items: center;
		gap: 4px;
		pointer-events: none;
	}

	.result {
		display: grid;
		place-items: center;
		min-width: 64px;
		height: 56px;
		padding: 0 8px;
		background: #1d1a17;
		color: #fff6e0;
		box-shadow:
			0 0 0 3px #c9a227,
			4px 4px 0 0 rgb(0 0 0 / 0.4);
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
	}

	.result[data-color='red'] {
		background: #c92f27;
	}

	.result[data-color='green'] {
		background: #17803d;
	}

	.result.idle {
		background: #3a2414;
		color: rgb(255 246 224 / 0.6);
	}

	.name {
		color: #fff6e0;
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.06em;
	}
</style>
