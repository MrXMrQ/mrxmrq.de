<script lang="ts">
	import { tr } from '$lib/i18n';
	import { ENERGY } from './rules';

	/**
	 * Energy as a row of pixel cells (at most ENERGY.max), with the number. `gain` shows the last
	 * gain as a chip that rises once (a new `key` plays it again).
	 */
	let { energy, gain = 0, key = 0, label }: { energy: number; gain?: number; key?: number; label?: string } = $props();
</script>

<div class="energy" role="meter" aria-label={label ?? tr('Energie', 'Energy')} aria-valuemin={0} aria-valuemax={ENERGY.max} aria-valuenow={energy}>
	<span class="cells" aria-hidden="true">
		{#each { length: ENERGY.max }, i (i)}
			<span class="cell" class:on={i < energy} class:tier={i === 1 || i === 3 || i === 7}></span>
		{/each}
	</span>
	<span class="num">{energy}/{ENERGY.max}</span>
	{#key key}
		{#if gain > 0}<span class="gain num" aria-hidden="true">+{gain}</span>{/if}
	{/key}
</div>

<style>
	.energy {
		position: relative;
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.cells {
		display: flex;
		gap: 2px;
	}

	.cell {
		width: 10px;
		height: 16px;
		background: color-mix(in srgb, var(--ink) 12%, transparent);
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 25%, transparent);
	}

	/* the steps 2, 4 and 8 (light, mid, ultimate) are marked */
	.cell.tier {
		margin-right: 3px;
	}

	.cell.on {
		background: var(--gold);
		box-shadow:
			inset 0 3px 0 #fff3b0,
			inset 0 -3px 0 #c58f0b,
			0 0 0 1px #16120f;
	}

	.num {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	.gain {
		position: absolute;
		right: -6px;
		top: -14px;
		padding: 2px 4px;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
		animation: rise 1100ms steps(6, end) forwards;
		pointer-events: none;
	}

	@keyframes rise {
		0% {
			transform: translateY(6px);
			opacity: 0;
		}
		20% {
			opacity: 1;
		}
		70% {
			transform: translateY(-6px);
			opacity: 1;
		}
		100% {
			transform: translateY(-10px);
			opacity: 0;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.gain {
			animation: none;
			opacity: 0;
		}
	}
</style>
