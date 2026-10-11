<script lang="ts">
	let {
		label,
		value,
		hint,
		tone = 'white'
	}: { label: string; value: string; hint?: string; tone?: string } = $props();
</script>

<div class="card tile" data-tone={tone}>
	<span class="label">{label}</span>
	<strong class="num value">{value}</strong>
	{#if hint}<span class="hint">{hint}</span>{/if}
</div>

<style>
	.tile {
		display: flex;
		flex-direction: column;
		gap: 4px;
		padding: 16px 18px;
	}

	.label {
		font-size: 0.875rem;
	}

	.value {
		font-size: clamp(1.3rem, 3vw, 1.75rem);
		font-weight: 400;
		line-height: 1.1;
		overflow-wrap: anywhere;
	}

	.hint {
		font-size: 0.8rem;
		opacity: 0.75;
	}
</style>
