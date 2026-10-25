<script lang="ts">
	import CountUp from './CountUp.svelte';
	import PixelIcon from './PixelIcon.svelte';
	import { reveal } from './reveal';

	/** Key figure: big number in a tone-coloured box. `value` counts up, `text` is shown as is. */
	let {
		label,
		value,
		format = (n: number) => String(Math.round(n)),
		text,
		hint,
		icon,
		tone = 'grass',
		size = 'big',
		i = 0,
		fade = true
	}: {
		label: string;
		value?: number;
		format?: (n: number) => string;
		text?: string;
		hint?: string;
		icon?: string;
		tone?: string;
		size?: 'big' | 'medium';
		/** position in its row, staggers the scroll reveal */
		i?: number;
		/** fade in and out with the scroll (off where the tiles sit under controls, e.g. the games) */
		fade?: boolean;
	} = $props();

	const shownText = $derived(text ?? (value !== undefined ? format(value) : '–'));
	// a step smaller for long values so they never overflow the tile
	const long = $derived(shownText.length > (size === 'medium' ? 6 : 9));
</script>

<div class="box tile lift {size}" data-tone={tone} style:--i={i % 4} use:reveal={fade}>
	<span class="label">
		{#if icon}<PixelIcon name={icon} size={16} />{/if}
		{label}
	</span>
	<strong class="num value" class:long>
		{#if text === undefined && value !== undefined}
			<CountUp {value} {format} />
		{:else}
			{shownText}
		{/if}
	</strong>
	{#if hint}<span class="hint">{hint}</span>{/if}
</div>

<style>
	.tile {
		overflow: hidden;
		display: flex;
		flex-direction: column;
		gap: 10px;
		min-width: 0;
		margin-block: 4px 12px;
	}

	/* the icon stays on the first line when the label wraps */
	.label {
		display: flex;
		align-items: flex-start;
		gap: 8px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
		text-transform: uppercase;
		/* long German words ("Dorfbewohnern") must not run out of narrow tiles */
		overflow-wrap: anywhere;
		hyphens: auto;
	}

	.label :global(svg) {
		margin-top: 4px;
	}

	.value {
		font-weight: 400;
		line-height: 1;
		white-space: nowrap;
	}

	/* sharp Monocraft steps (see --pix-N in layout.css) */
	.big .value {
		font-size: var(--pix-4);
	}

	.big .value.long,
	.medium .value {
		font-size: var(--pix-3);
		line-height: 28px;
	}

	.medium .value.long {
		font-size: var(--pix-2);
	}

	@media (min-width: 760px) {
		.big .value {
			font-size: var(--pix-6);
		}

		.big .value.long,
		.medium .value {
			font-size: var(--pix-4);
			line-height: 1;
		}

		.medium .value.long {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	/* narrow phones: the label needs every pixel */
	@media (max-width: 420px) {
		.tile {
			padding: 14px 12px;
		}

		.label :global(svg) {
			display: none;
		}
	}

	.hint {
		font-size: 0.88rem;
		font-weight: 650;
		opacity: 0.8;
	}
</style>
