<script lang="ts">
	import { BLOCK_THEMES, type BlockType } from './blocks';
	import FloatingBlock from './FloatingBlock.svelte';

	/**
	 * The floating blocks of a page header, staggered in depth: big close blocks rush past
	 * when scrolling and follow the pointer, small far ones lag behind. Blocks fit the tone.
	 */
	let {
		tone = 'paper',
		seed = 1,
		start = 0.58
	}: {
		tone?: string;
		seed?: number;
		/** where the block area begins, as a fraction of the header width */
		start?: number;
	} = $props();

	// blocks of the header's colour, alternating with eye-catchers that stand out on it
	const ACCENTS: BlockType[] = ['tnt', 'diamond_ore', 'gold_block', 'redstone_ore', 'amethyst', 'obsidian'];
	const types = $derived.by<BlockType[]>(() => {
		const own = BLOCK_THEMES[tone] ?? BLOCK_THEMES.paper;
		const accents = ACCENTS.filter((t) => !own.includes(t));
		return own.flatMap((t, i) => [accents[i % accents.length], t]);
	});

	// fx: 0–1 across the block area (from `start` to the right edge), y in % of the header;
	// `wide`: only from 960px on (it would cover the text earlier);
	// xs/ys: position on phones, where only blocks with one are shown
	const SLOTS = [
		{ size: 112, fx: 0.43, y: '9%', depth: -0.6 },
		{ size: 80, fx: 0.74, y: '50%', depth: -0.42 },
		{ size: 64, fx: 0.07, y: '60%', depth: -0.18, wide: true },
		{ size: 48, fx: 0.26, y: '33%', depth: 0.15, xs: '74%', ys: '14%' },
		{ size: 32, fx: 0.86, y: '7%', depth: 0.45, far: true, xs: '87%', ys: '62%' },
		{ size: 32, fx: 0, y: '15%', depth: 0.55, far: true, wide: true },
		{ size: 48, fx: 0.55, y: '78%', depth: 0.28 },
		{ size: 32, fx: 0.21, y: '86%', depth: 0.6, far: true }
	];
	const left = (fx: number) => `${((start + fx * (1 - start)) * 100).toFixed(1)}%`;

	let layer: HTMLDivElement;

	// pointer parallax: --mx/--my (-1…1) on the layer, relative to the header
	$effect(() => {
		const host = layer.parentElement;
		if (!host || matchMedia('(prefers-reduced-motion: reduce), (hover: none)').matches) return;
		let frame = 0;
		let mx = 0;
		let my = 0;
		const apply = () => {
			frame = 0;
			layer.style.setProperty('--mx', mx.toFixed(3));
			layer.style.setProperty('--my', my.toFixed(3));
		};
		const move = (e: PointerEvent) => {
			const r = host.getBoundingClientRect();
			mx = ((e.clientX - r.left) / r.width - 0.5) * 2;
			my = ((e.clientY - r.top) / r.height - 0.5) * 2;
			frame ||= requestAnimationFrame(apply);
		};
		const leave = () => {
			mx = my = 0;
			frame ||= requestAnimationFrame(apply);
		};
		host.addEventListener('pointermove', move);
		host.addEventListener('pointerleave', leave);
		return () => {
			host.removeEventListener('pointermove', move);
			host.removeEventListener('pointerleave', leave);
			cancelAnimationFrame(frame);
		};
	});
</script>

<div class="hero-blocks" bind:this={layer} aria-hidden="true">
	{#each SLOTS as slot, i (i)}
		<span class="slot" class:wide={slot.wide}>
			<FloatingBlock
				type={types[(i + seed) % types.length]}
				size={slot.size}
				x={left(slot.fx)}
				y={slot.y}
				xs={slot.xs}
				ys={slot.ys}
				depth={slot.depth}
				far={slot.far}
				small={!!slot.xs}
				seed={seed * 10 + i}
				delay={-i * 0.8}
			/>
		</span>
	{/each}
</div>

<style>
	.hero-blocks {
		position: absolute;
		inset: 0;
		z-index: 0;
		pointer-events: none;
	}

	@media (max-width: 959px) {
		.wide {
			display: none;
		}
	}
</style>
