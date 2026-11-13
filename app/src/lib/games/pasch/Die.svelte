<script lang="ts">
	import { tr } from '$lib/i18n';
	import { faceName, PIPS } from './sheet';

	/**
	 * One pixel die: pips on a 3 × 3 grid, whole pixels at every size. A held die lifts and turns
	 * gold; a rolling one hops (translate only, nothing turns). `onclick` makes it a toggle button.
	 */
	let {
		value,
		held = false,
		rolling = false,
		cheer = false,
		index = 0,
		small = false,
		onclick
	}: {
		/** 1 to 6, 0 for not rolled yet */
		value: number;
		held?: boolean;
		rolling?: boolean;
		/** part of a Pixel-Pasch: jumps in a wave and blinks gold */
		cheer?: boolean;
		index?: number;
		small?: boolean;
		onclick?: () => void;
	} = $props();

	const pips = $derived(PIPS[value] ?? []);
	const label = $derived(
		`${tr('Würfel', 'Die')} ${index + 1}: ` +
			(value ? `${faceName(value)}${held ? tr(', gehalten', ', held') : ''}` : tr('noch nicht gewürfelt', 'not rolled yet'))
	);
</script>

{#if onclick}
	<button type="button" class="die" class:held class:rolling class:cheer class:blank={!value} class:small style:--i={index} aria-pressed={held} aria-label={label} {onclick}>
		<span class="face" aria-hidden="true">
			{#each { length: 9 }, i (i)}<span class:pip={pips.includes(i)}></span>{/each}
		</span>
	</button>
{:else}
	<span class="die" class:held class:rolling class:cheer class:blank={!value} class:small style:--i={index} role="img" aria-label={label}>
		<span class="face" aria-hidden="true">
			{#each { length: 9 }, i (i)}<span class:pip={pips.includes(i)}></span>{/each}
		</span>
	</span>
{/if}

<style>
	/* dice are things on the table: ivory with dark pips in both themes */
	.die {
		--size: 60px;
		--pip: 10px;
		--pad: 9px;
		--gap: 6px;
		--die-bg: #fffaf0;
		--die-pip: #16120f;
		display: inline-grid;
		place-items: center;
		width: var(--size);
		height: var(--size);
		padding: 0;
		border: 0;
		background: var(--die-bg);
		box-shadow:
			var(--bevel),
			0 -3px 0 0 #16120f,
			0 3px 0 0 #16120f,
			-3px 0 0 0 #16120f,
			3px 0 0 0 #16120f,
			6px 6px 0 0 rgb(0 0 0 / 0.35);
		margin: 3px;
		transition:
			translate var(--fast) var(--ease),
			background var(--fast) var(--ease);
	}

	@media (max-width: 480px) {
		.die {
			--size: 48px;
			--pip: 8px;
			--pad: 7px;
			--gap: 5px;
		}
	}

	.die.small {
		--size: 30px;
		--pip: 4px;
		--pad: 5px;
		--gap: 3px;
		box-shadow:
			var(--bevel),
			0 -2px 0 0 #16120f,
			0 2px 0 0 #16120f,
			-2px 0 0 0 #16120f,
			2px 0 0 0 #16120f;
		margin: 2px;
	}

	button.die {
		cursor: pointer;
		-webkit-tap-highlight-color: transparent;
	}

	button.die:focus-visible {
		outline: 3px solid var(--gold);
		outline-offset: 6px;
	}

	@media (hover: hover) {
		button.die:not(.held):hover {
			translate: 0 -3px;
		}
	}

	.face {
		display: grid;
		grid-template-columns: repeat(3, var(--pip));
		grid-template-rows: repeat(3, var(--pip));
		gap: var(--gap);
		padding: var(--pad);
	}

	.pip {
		background: var(--die-pip);
	}

	.die.held {
		--die-bg: var(--gold);
		translate: 0 -10px;
	}

	/* not rolled yet: an empty slot on the table */
	.die.blank {
		--die-bg: transparent;
		box-shadow: inset 0 0 0 3px var(--die-slot, rgb(255 246 224 / 0.28));
	}

	/* a few hops on whole pixels while the faces flicker (DiceTray), each die a little later */
	.die.rolling {
		animation: hop 420ms steps(1) infinite both;
		animation-delay: calc(var(--i) * 30ms);
	}

	@keyframes hop {
		0% { translate: 0 0; }
		15% { translate: -3px -9px; }
		30% { translate: 3px -15px; }
		45% { translate: -3px -9px; }
		60% { translate: 3px -6px; }
		75% { translate: 0 -3px; }
		100% { translate: 0 0; }
	}

	/* Pixel-Pasch: one die after the other jumps high and blinks gold */
	.die.cheer {
		animation: cheer 1000ms steps(1) both;
		animation-delay: calc(var(--i) * 90ms);
	}

	@keyframes cheer {
		0% { translate: 0 0; }
		10% { translate: 0 -12px; background: var(--gold); }
		20% { translate: 0 -24px; }
		30% { translate: 0 -30px; background: #fffaf0; }
		40% { translate: 0 -24px; background: var(--gold); }
		50% { translate: 0 -12px; }
		60% { translate: 0 0; background: #fffaf0; }
		70% { translate: 0 -6px; background: var(--gold); }
		80%, 100% { translate: 0 0; }
	}

	@media (prefers-reduced-motion: reduce) {
		.die,
		.die.cheer,
		.die.rolling {
			animation: none;
			transition: none;
		}
	}
</style>
