<script lang="ts">
	import { untrack } from 'svelte';
	import { tr } from '$lib/i18n';
	import { colorOf } from './spots';

	/**
	 * The roulette wheel, built like a real one from the outside in: the wooden rim with the ball
	 * track and its gold deflectors, the ring of numbers, the pockets behind gold frets, the brass
	 * cone, and in the middle a round window with the number. It stands still; only the ball moves:
	 * it runs round the track with a short trail, slows down, falls and bounces into the pocket the
	 * server drew (`spin`), then `onlanded` tells the table. Nothing on the page turns (the ball's
	 * place is worked out frame by frame) and the numbers stand upright.
	 */
	let {
		wheel,
		number = null,
		spin = null,
		rolling = $bindable(false),
		onlanded,
		ontick,
		mini = false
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
		/** a small picture (the Gamecenter tile): no numbers, an empty window */
		mini?: boolean;
	} = $props();

	const STEP = 360 / 37;
	// radii, from the outside in (the view box is 220 wide, centred on 0)
	const R_RIM = 109;
	const R_TRACK_OUT = 101;
	const R_TRACK = 95; // the ball on the track
	const R_NUM_OUT = 88;
	const R_NUM = 81;
	const R_NUM_IN = 74;
	const R_POCKET_IN = 56;
	const R_REST = 65; // the ball in its pocket
	const R_CONE = 56;
	const R_WINDOW = 33;
	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

	const rad = (deg: number) => (deg * Math.PI) / 180;
	const at = (r: number, deg: number) => [r * Math.sin(rad(deg)), -r * Math.cos(rad(deg))] as const;

	function ring(i: number, outer: number, inner: number): string {
		const a = i * STEP - STEP / 2;
		const b = i * STEP + STEP / 2;
		const [x1, y1] = at(outer, a);
		const [x2, y2] = at(outer, b);
		const [x3, y3] = at(inner, b);
		const [x4, y4] = at(inner, a);
		return `M${x1} ${y1}A${outer} ${outer} 0 0 1 ${x2} ${y2}L${x3} ${y3}A${inner} ${inner} 0 0 0 ${x4} ${y4}Z`;
	}

	const pockets = $derived(
		wheel.map((n, i) => ({
			n,
			label: at(R_NUM, i * STEP),
			band: ring(i, R_NUM_OUT, R_NUM_IN),
			pocket: ring(i, R_NUM_IN, R_POCKET_IN),
			fret: [...at(R_NUM_OUT, i * STEP - STEP / 2), ...at(R_POCKET_IN, i * STEP - STEP / 2)],
			color: colorOf(n)
		}))
	);
	// the eight gold deflectors on the track, as small diamonds
	const deflectors = Array.from({ length: 8 }, (_, k) => {
		const deg = k * 45 + 22.5;
		const [cx, cy] = at((R_TRACK_OUT + R_NUM_OUT) / 2 + 2, deg);
		return { cx, cy, deg };
	});
	// the cone's eight brass ribs
	const ribs = Array.from({ length: 8 }, (_, k) => [...at(R_WINDOW + 2, k * 45), ...at(R_CONE - 3, k * 45)]);

	const angleOf = (n: number) => wheel.indexOf(n) * STEP;

	// the ball: where it is (degrees, radius); it rests in the last pocket
	let ballAngle = $state(untrack(() => (number !== null ? angleOf(number) : 0)));
	let ballR = $state(untrack(() => (number !== null ? R_REST : R_TRACK)));
	let trail = $state<[number, number][]>([]);
	let shown = $state<number | null>(untrack(() => number));
	// a new number lights up once
	let flash = $state(0);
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

	function land(target: number) {
		ballAngle = angleOf(target);
		ballR = R_REST;
		trail = [];
		rolling = false;
		shown = target;
		flash++;
		onlanded?.();
	}

	function roll(target: number, ms: number) {
		cancelAnimationFrame(frame);
		if (reduced || ms < 400) return land(target);
		rolling = true;
		shown = null;
		// against the clock, several times round, ending on the pocket
		const from = ballAngle;
		const end = angleOf(target);
		const turns = 5;
		const total = turns * 360 + ((((from - end) % 360) + 360) % 360);
		const started = performance.now();
		let lastPocket = Math.floor(from / STEP);
		const tick = (now: number) => {
			const t = Math.min(1, (now - started) / ms);
			const angle = from - total * easeOut(t);
			const speed = 3 * Math.pow(1 - t, 2); // the curve's slope: how fast it still runs (0…1)
			// on the track until 70 %, then it falls inwards and bounces twice in the pockets
			const drop = Math.max(0, (t - 0.7) / 0.3);
			const fall = Math.min(1, drop * 1.6);
			const bounce = drop > 0.62 ? Math.abs(Math.sin((drop - 0.62) * 2.6 * Math.PI)) * 5 * (1 - drop) : 0;
			ballAngle = angle;
			ballR = R_TRACK - (R_TRACK - R_REST) * fall + bounce;
			// the trail: where the ball was a moment ago, longer the faster it runs
			trail = speed > 0.08 ? [1, 2, 3].map((k) => at(ballR, angle + k * speed * 9) as [number, number]) : [];
			const pocket = Math.floor(angle / STEP);
			if (pocket !== lastPocket) {
				lastPocket = pocket;
				ontick?.(Math.min(1, speed));
			}
			if (t < 1) frame = requestAnimationFrame(tick);
			else land(target);
		};
		frame = requestAnimationFrame(tick);
	}

	const ball = $derived(at(ballR, ballAngle));
	const COLOR_NAME = { green: () => tr('Null', 'Zero'), red: () => tr('Rot', 'Red'), black: () => tr('Schwarz', 'Black') };
	const uid = Math.random().toString(36).slice(2, 8); // gradient ids of this wheel
</script>

<div
	class="wheel"
	class:mini
	role="img"
	aria-label={mini ? tr('Roulette-Kessel', 'Roulette wheel') : shown !== null ? tr(`Kessel: ${shown}`, `Wheel: ${shown}`) : tr('Kessel: die Kugel rollt', 'Wheel: the ball is rolling')}
>
	<svg viewBox="-110 -110 220 220" aria-hidden="true">
		<defs>
			<radialGradient id="wood-{uid}" cx="50%" cy="45%" r="55%">
				<stop offset="0.82" stop-color="#8f5429" />
				<stop offset="1" stop-color="#4f2a12" />
			</radialGradient>
			<radialGradient id="track-{uid}" cx="50%" cy="50%" r="50%">
				<stop offset="0.86" stop-color="#2a1a0e" />
				<stop offset="0.93" stop-color="#4a2d17" />
				<stop offset="1" stop-color="#2a1a0e" />
			</radialGradient>
			<radialGradient id="cone-{uid}" cx="42%" cy="38%" r="65%">
				<stop offset="0" stop-color="#f3d77a" />
				<stop offset="0.45" stop-color="#c9a227" />
				<stop offset="1" stop-color="#7a5a12" />
			</radialGradient>
			<radialGradient id="ball-{uid}" cx="35%" cy="32%" r="70%">
				<stop offset="0" stop-color="#ffffff" />
				<stop offset="0.6" stop-color="#e9e2d2" />
				<stop offset="1" stop-color="#a39a8a" />
			</radialGradient>
		</defs>

		<!-- the wooden rim and the ball track with its deflectors -->
		<circle r={R_RIM} fill="url(#wood-{uid})" stroke="#16120f" stroke-width="2" />
		<circle r={R_RIM - 3} fill="none" stroke="rgb(255 230 170 / 0.18)" stroke-width="1.5" />
		<circle r={R_TRACK_OUT} fill="url(#track-{uid})" stroke="#16120f" stroke-width="1" />
		{#each deflectors as d (d.deg)}
			<path
				class="deflector"
				d="M0 -3.4L2.2 0L0 3.4L-2.2 0Z"
				transform="translate({d.cx} {d.cy}) rotate({d.deg})"
			/>
		{/each}

		<!-- numbers and pockets -->
		<circle r={R_NUM_OUT + 1} fill="#c9a227" />
		{#each pockets as p (p.n)}
			<path class="band" data-color={p.color} class:hit={!rolling && shown === p.n} d={p.band} />
			<path class="pocket" data-color={p.color} class:hit={!rolling && shown === p.n} d={p.pocket} />
		{/each}
		{#each pockets as p (p.n)}
			<line class="fret" x1={p.fret[0]} y1={p.fret[1]} x2={p.fret[2]} y2={p.fret[3]} />
		{/each}
		<circle r={R_NUM_IN} fill="none" stroke="#c9a227" stroke-width="1.2" />
		{#if !mini}
			{#each pockets as p (p.n)}
				<text class="pnum" x={p.label[0]} y={p.label[1]}>{p.n}</text>
			{/each}
		{/if}

		<!-- the brass cone with its ribs, and the window in the middle -->
		<circle r={R_CONE} fill="url(#cone-{uid})" stroke="#7a5a12" stroke-width="1.5" />
		{#each ribs as r, k (k)}
			<line class="rib" x1={r[0]} y1={r[1]} x2={r[2]} y2={r[3]} />
		{/each}
		<circle r={R_WINDOW + 4} fill="#7a5a12" />
		<circle r={R_WINDOW} class="window" data-color={shown !== null && !mini ? colorOf(shown) : null} />

		<!-- the ball, its shadow and, while it runs, its trail -->
		{#each trail as [x, y], k (k)}
			<circle cx={x} cy={y} r={3.6 - k * 0.6} fill="#fffaf0" opacity={0.42 - k * 0.12} />
		{/each}
		{#if !mini || number !== null}
			<circle cx={ball[0] + 1.6} cy={ball[1] + 1.6} r="4.2" fill="rgb(0 0 0 / 0.4)" />
			<circle cx={ball[0]} cy={ball[1]} r="4.2" fill="url(#ball-{uid})" stroke="#16120f" stroke-width="0.8" />
		{/if}
	</svg>

	<!-- the number in the round window: HTML, so Monocraft stays on whole pixels, centred exactly -->
	{#if !mini}
		<div class="center">
			{#key flash}
				<div class="disc" class:lit={shown !== null && flash > 0}>
					{#if shown !== null}
						<span class="result">{shown}</span>
						<span class="name">{COLOR_NAME[colorOf(shown)]()}</span>
					{:else}
						<span class="result idle">{rolling ? '…' : '?'}</span>
					{/if}
				</div>
			{/key}
		</div>
	{/if}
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
		filter: drop-shadow(6px 6px 0 rgb(0 0 0 / 0.35));
	}

	.deflector {
		fill: #e8c45a;
		stroke: #7a5a12;
		stroke-width: 0.6;
	}

	.band,
	.pocket {
		stroke: none;
	}

	.band[data-color='red'] {
		fill: #c92f27;
	}

	.band[data-color='black'] {
		fill: #1d1a17;
	}

	.band[data-color='green'] {
		fill: #17803d;
	}

	/* the pockets lie deeper: darker than their numbers */
	.pocket[data-color='red'] {
		fill: #8e1f1a;
	}

	.pocket[data-color='black'] {
		fill: #0f0d0b;
	}

	.pocket[data-color='green'] {
		fill: #0e5527;
	}

	.band.hit,
	.pocket.hit {
		filter: brightness(1.5);
	}

	.band.hit {
		stroke: #fff2b0;
		stroke-width: 1.4;
	}

	.fret {
		stroke: #c9a227;
		stroke-width: 0.9;
	}

	.rib {
		stroke: #7a5a12;
		stroke-width: 2.2;
		stroke-linecap: round;
	}

	.pnum {
		fill: #fff6e0;
		font-family: var(--font-body);
		font-size: 7.4px;
		font-weight: 800;
		text-anchor: middle;
		dominant-baseline: central;
	}

	.window {
		fill: #2a1a0e;
		stroke: #f3d77a;
		stroke-width: 1.2;
	}

	.window[data-color='red'] {
		fill: #c92f27;
	}

	.window[data-color='black'] {
		fill: #1d1a17;
	}

	.window[data-color='green'] {
		fill: #17803d;
	}

	/* the round window's content, laid exactly over its middle */
	.center {
		position: absolute;
		top: 50%;
		left: 50%;
		width: 30%;
		aspect-ratio: 1;
		translate: -50% -50%;
		pointer-events: none;
	}

	.disc {
		display: grid;
		place-content: center;
		justify-items: center;
		gap: 2px;
		width: 100%;
		height: 100%;
		border-radius: 50%;
	}

	/* a new number: a gold ring flares out once (it grows, nothing turns) */
	.disc.lit {
		animation: flare 0.9s var(--ease) 1 both;
	}

	@keyframes flare {
		0% {
			box-shadow: 0 0 0 0 rgb(255 216 63 / 0.9);
		}
		100% {
			box-shadow: 0 0 0 26px rgb(255 216 63 / 0);
		}
	}

	.result {
		color: #fff6e0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
		text-shadow: 3px 3px 0 rgb(0 0 0 / 0.45);
	}

	.result.idle {
		color: rgb(255 246 224 / 0.55);
	}

	.name {
		color: #fff6e0;
		font-size: 0.62rem;
		font-weight: 800;
		letter-spacing: 0.08em;
		text-transform: uppercase;
	}

	@media (max-width: 720px) {
		.result {
			font-size: var(--pix-3);
			line-height: 28px;
		}

		.name {
			display: none;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.disc.lit {
			animation: none;
		}
	}
</style>
