<script lang="ts">
	/**
	 * An on/off switch in the pixel look: a real checkbox (role="switch", so keyboards, screen
	 * readers and forms work as before) with a track and a square knob that slides over. The whole
	 * row is the click area; the state also shows as a word, not only as a colour. Nothing turns.
	 */
	let {
		checked = $bindable(false),
		label,
		on = 'An',
		off = 'Aus',
		hint,
		disabled = false,
		onchange
	}: {
		checked?: boolean;
		label: string;
		/** the state as a word next to the track */
		on?: string;
		off?: string;
		hint?: string;
		disabled?: boolean;
		onchange?: (checked: boolean) => void;
	} = $props();
</script>

<label class="switch" class:on={checked} class:disabled>
	<input type="checkbox" role="switch" bind:checked {disabled} onchange={() => onchange?.(checked)} />
	<span class="track" aria-hidden="true"><span class="knob"></span></span>
	<span class="text">
		<span class="label">{label}</span>
		{#if hint}<span class="hint">{hint}</span>{/if}
	</span>
	<span class="state" aria-hidden="true">{checked ? on : off}</span>
</label>

<style>
	.switch {
		display: flex;
		align-items: center;
		gap: 12px;
		min-height: 44px;
		padding: 6px 12px 6px 8px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		cursor: pointer;
		transition: background var(--fast) var(--ease);
	}

	.switch.on {
		background: color-mix(in srgb, var(--grass) 16%, var(--white));
	}

	.disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	/* the checkbox stays in the page (focus, forms), only invisible: the track shows it */
	input {
		position: absolute;
		width: 1px;
		height: 1px;
		margin: 0;
		opacity: 0;
		pointer-events: none;
	}

	.track {
		position: relative;
		flex: none;
		width: 46px;
		height: 26px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin), inset 0 3px 0 color-mix(in srgb, var(--line) 18%, transparent);
		margin: 2px;
		transition: background var(--fast) var(--ease);
	}

	.knob {
		position: absolute;
		top: 4px;
		left: 4px;
		width: 18px;
		height: 18px;
		background: var(--white);
		box-shadow: var(--outline-thin), var(--bevel);
		transition: translate var(--fast) var(--ease);
	}

	.on .track {
		background: var(--grass);
	}

	.on .knob {
		translate: 20px 0;
	}

	input:focus-visible + .track {
		outline: 3px solid var(--focus);
		outline-offset: 3px;
	}

	.text {
		display: grid;
		gap: 2px;
		flex: 1;
		min-width: 0;
	}

	.label {
		font-weight: 700;
	}

	.hint {
		color: var(--ink-soft);
		font-size: 0.85rem;
	}

	.state {
		flex: none;
		font-size: 0.75rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.on .state {
		color: var(--ink);
	}
</style>
