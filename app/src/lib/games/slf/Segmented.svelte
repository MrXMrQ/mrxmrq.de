<script lang="ts" generics="T extends string | number">
	/**
	 * One choice out of a few, side by side: the host's rules in the lobby. Radios for keyboards and
	 * screen readers, read-only for everyone else (they see the same row with the choice marked).
	 */
	let {
		label,
		hint,
		options,
		value,
		disabled = false,
		format = String,
		detail,
		onchange
	}: {
		label: string;
		hint?: string;
		options: readonly T[];
		value: T;
		disabled?: boolean;
		format?: (option: T) => string;
		/** a small second line in the segment */
		detail?: (option: T) => string;
		onchange: (option: T) => void;
	} = $props();
</script>

<div class="row" role="radiogroup" aria-label={label}>
	<span class="name">{label}{#if hint}<small>{hint}</small>{/if}</span>
	<div class="segmented">
		{#each options as option (option)}
			<button type="button" class="seg" role="radio" aria-checked={value === option} {disabled} onclick={() => value !== option && onchange(option)}>{format(option)}{#if detail}<small class="detail">{detail(option)}</small>{/if}</button>
		{/each}
	</div>
</div>

<style>
	.row {
		display: grid;
		gap: 6px;
	}

	.name {
		display: grid;
		gap: 2px;
		font-size: 0.85rem;
		font-weight: 800;
	}

	small {
		color: var(--ink-soft);
		font-size: 0.8rem;
		font-weight: 600;
	}

	/* one even row at any width: on a phone the labels wrap inside their segment */
	.segmented {
		display: grid;
		grid-auto-flow: column;
		grid-auto-columns: minmax(0, 1fr);
		margin: 2px;
		box-shadow: var(--outline-thin);
	}

	.seg {
		min-height: 40px;
		padding: 6px 4px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		font: inherit;
		font-size: 0.9rem;
		font-weight: 800;
		line-height: 1.15;
		cursor: pointer;
		transition: background var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.seg:not([aria-checked='true']):hover {
			background: var(--paper-2);
		}
	}

	.detail {
		display: block;
		margin-top: 2px;
		color: inherit;
		font-size: 0.75rem;
		font-weight: 700;
		opacity: 0.75;
	}

	.seg + .seg {
		box-shadow: inset 2px 0 0 var(--line);
	}

	.seg[aria-checked='true'] {
		background: var(--gold);
		color: var(--on-tone);
	}

	.seg:focus-visible {
		position: relative;
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.seg:disabled {
		cursor: default;
	}
</style>
