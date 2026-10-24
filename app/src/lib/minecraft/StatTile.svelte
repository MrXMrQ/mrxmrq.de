<script lang="ts">
	import CountUp from './CountUp.svelte';
	import PixelIcon from './PixelIcon.svelte';

	/** Key figure: big number in a tone-coloured box. `value` counts up, `text` is shown as is. */
	let {
		label,
		value,
		format = (n: number) => String(Math.round(n)),
		text,
		hint,
		icon,
		tone = 'grass',
		size = 'big'
	}: {
		label: string;
		value?: number;
		format?: (n: number) => string;
		text?: string;
		hint?: string;
		icon?: string;
		tone?: string;
		size?: 'big' | 'medium';
	} = $props();

	const shownText = $derived(text ?? (value !== undefined ? format(value) : '–'));
</script>

<div class="box tile lift {size}" data-tone={tone}>
	<span class="label">
		{#if icon}<PixelIcon name={icon} size={16} />{/if}
		{label}
	</span>
	<strong class="num value" class:long={shownText.length > 9}>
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
		display: flex;
		flex-direction: column;
		gap: 10px;
		min-width: 0;
		margin-block: 4px 12px;
	}

	.label {
		display: flex;
		align-items: center;
		gap: 8px;
		font-family: var(--font-display);
		font-size: 0.85rem;
		line-height: 1.2;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.value {
		font-weight: 400;
		line-height: 1;
		white-space: nowrap;
	}

	.big .value {
		font-size: clamp(2rem, 6vw, 3.4rem);
	}

	.big .value.long {
		font-size: clamp(1.4rem, 3.6vw, 2.2rem);
	}

	.medium .value {
		font-size: clamp(1.4rem, 3.4vw, 2rem);
	}

	.medium .value.long {
		font-size: clamp(1.1rem, 2.4vw, 1.4rem);
	}

	.hint {
		font-size: 0.88rem;
		font-weight: 650;
		opacity: 0.8;
	}
</style>
