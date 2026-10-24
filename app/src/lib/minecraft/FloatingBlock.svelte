<script lang="ts">
	import { onDestroy } from 'svelte';
	import { blockTexture, type BlockType } from './blocks';
	import { parallax } from './parallax';
	import PixelBlock from './PixelBlock.svelte';

	/**
	 * A decorative block that floats, moves with the scroll (and the pointer, inside a hero)
	 * at its depth, and breaks into pixels when clicked; it comes back after a moment.
	 *
	 * depth < 0: close to the viewer (big, fast), depth > 0: far away (small, slow, faded).
	 */
	let {
		type,
		size = 64,
		x,
		y,
		xs,
		ys,
		depth = 0,
		seed = 1,
		delay = 0,
		far = false,
		small = true
	}: {
		type: BlockType;
		size?: number;
		/** position inside the decoration layer (CSS lengths); xs/ys on phones */
		x: string;
		y: string;
		xs?: string;
		ys?: string;
		depth?: number;
		seed?: number;
		/** offset of the floating animation in seconds */
		delay?: number;
		far?: boolean;
		/** shown on phones */
		small?: boolean;
	} = $props();

	interface Particle {
		id: number;
		dx: number;
		dy: number;
		size: number;
		color: string;
	}

	let broken = $state(false);
	let spawning = $state(false);
	let particles = $state<Particle[]>([]);
	const timers = new Set<ReturnType<typeof setTimeout>>();
	const later = (fn: () => void, ms: number) => {
		const t = setTimeout(() => {
			timers.delete(t);
			fn();
		}, ms);
		timers.add(t);
	};
	onDestroy(() => timers.forEach(clearTimeout));

	function hit() {
		if (broken) return;
		broken = true;
		if (!matchMedia('(prefers-reduced-motion: reduce)').matches) {
			const colors = blockTexture(type, seed).colors;
			// particles are two texels big, like the crumbs of a mined block
			const crumb = Math.max(4, Math.round((size / 16) * 2));
			particles = Array.from({ length: 14 }, (_, i) => {
				const angle = (i / 14) * Math.PI * 2 + Math.random() * 0.4;
				const dist = size * (0.5 + Math.random() * 0.6);
				return {
					id: i,
					dx: Math.round(Math.cos(angle) * dist),
					dy: Math.round(Math.sin(angle) * dist * 0.7),
					size: crumb,
					color: colors[i % colors.length]
				};
			});
			later(() => (particles = []), 900);
		}
		later(() => {
			broken = false;
			spawning = true;
			later(() => (spawning = false), 500);
		}, 2600);
	}

	// pointer parallax strength in px: close blocks follow the pointer, far ones barely move
	const pull = $derived(Math.round(-depth * 60));
</script>

<span
	class="fb"
	class:far
	class:no-sm={!small}
	style:--x={x}
	style:--y={y}
	style:--xs={xs ?? x}
	style:--ys={ys ?? y}
	style:--pull={pull}
	use:parallax={depth}
>
	<span class="mover">
		<span class="bob" style:--d="{delay}s" style:--dur="{5 + (seed % 4)}s">
			{#if !broken}
				<!-- decorative easter egg: not focusable, hidden from screen readers -->
				<span class="blk" class:spawning role="presentation" onpointerdown={hit}>
					<PixelBlock {type} {size} {seed} />
				</span>
			{/if}
			{#each particles as p (p.id)}
				<span class="pt" style:--dx="{p.dx}px" style:--dy="{p.dy}px" style:--s="{p.size}px" style:background={p.color}></span>
			{/each}
		</span>
	</span>
</span>

<style>
	.fb {
		position: absolute;
		left: var(--x);
		top: var(--y);
		display: block;
	}

	@media (max-width: 560px) {
		.fb {
			left: var(--xs);
			top: var(--ys);
		}

		.fb.no-sm {
			display: none;
		}
	}

	/* far away: a little faded */
	.far {
		opacity: 0.72;
	}

	/* follows the pointer (vars set by the hero), rounded to whole pixels at rest */
	.mover {
		display: block;
		translate: calc(var(--mx, 0) * var(--pull) * 1px) calc(var(--my, 0) * var(--pull) * 1px);
		translate: round(calc(var(--mx, 0) * var(--pull) * 1px), 1px) round(calc(var(--my, 0) * var(--pull) * 1px), 1px);
		transition: translate 900ms cubic-bezier(0.2, 0.8, 0.2, 1);
	}

	.bob {
		position: relative;
		display: block;
		animation: bob var(--dur) ease-in-out var(--d) infinite;
	}

	.blk {
		display: block;
		pointer-events: auto;
		/* Minecraft crosshair */
		cursor:
			url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='30' height='30' viewBox='0 0 15 15' shape-rendering='crispEdges'%3E%3Cpath fill='%2316120f' d='M6 0h3v6h6v3H9v6H6V9H0V6h6z'/%3E%3Cpath fill='%23fff' d='M7 1h1v6h6v1H8v6H7V8H1V7h6z'/%3E%3C/svg%3E")
				15 15,
			crosshair;
		transition: transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.blk:hover {
			transform: translateY(-4px);
		}
	}

	.blk:active {
		transform: translateY(2px);
	}

	.spawning {
		animation: pop 480ms var(--ease) both;
	}

	/* crumbs fly out, arc and fall */
	.pt {
		position: absolute;
		left: calc(50% - var(--s) / 2);
		top: calc(50% - var(--s) / 2);
		width: var(--s);
		height: var(--s);
		box-shadow: 0 0 0 1px rgb(0 0 0 / 0.35);
		pointer-events: none;
		animation:
			burst 850ms cubic-bezier(0.15, 0.7, 0.4, 1) both,
			crumble 850ms linear both;
	}

	@keyframes crumble {
		65% {
			opacity: 1;
		}
		100% {
			opacity: 0;
		}
	}

	@keyframes burst {
		0% {
			transform: translate(0, 0);
		}
		35% {
			transform: translate(calc(var(--dx) * 0.7), calc(var(--dy) * 0.7 - 24px));
		}
		100% {
			transform: translate(var(--dx), calc(var(--dy) + 70px));
		}
	}
</style>
