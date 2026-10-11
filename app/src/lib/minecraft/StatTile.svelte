<script lang="ts">
	let {
		label,
		value,
		hint,
		tone = 'grass',
		i = 0
	}: { label: string; value: string; hint?: string; tone?: string; i?: number } = $props();
</script>

<div class="card tile reveal" data-tone={tone} style:--i={i}>
	<span class="label"><span class="swatch"></span>{label}</span>
	<strong class="num value" class:long={value.length > 8}>{value}</strong>
	{#if hint}<span class="hint">{hint}</span>{/if}
</div>

<style>
	.tile {
		display: flex;
		flex-direction: column;
		gap: 6px;
		padding: 18px 18px 16px;
		box-shadow:
			inset 0 6px 0 0 var(--tone),
			var(--outline),
			var(--shadow);
	}

	.label {
		display: flex;
		align-items: center;
		gap: 8px;
		margin-top: 4px;
		font-size: 0.85rem;
		color: var(--ink-soft);
	}

	.label .swatch {
		width: 8px;
		height: 8px;
	}

	.value {
		font-size: clamp(1.15rem, 2.2vw, 1.5rem);
		font-weight: 400;
		line-height: 1.15;
		white-space: nowrap;
	}

	.value.long {
		font-size: clamp(1rem, 1.7vw, 1.2rem);
		padding-block: 0.15em;
	}

	.hint {
		font-size: 0.78rem;
		color: var(--ink-soft);
	}
</style>
