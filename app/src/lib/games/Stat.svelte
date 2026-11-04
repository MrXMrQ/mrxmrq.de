<script lang="ts">
	/** Small figure in a game's header: label and a value in the pixel font (timer, tries, streak). */
	let {
		label,
		value,
		tone,
		live = false,
		class: extra = ''
	}: { label: string; value: string | number; tone?: string; live?: boolean; class?: string } = $props();
</script>

<div class="stat {extra}" data-tone={tone}>
	<span class="label">{label}</span>
	<!-- the running timer is not announced every second -->
	<span class="value num" aria-live={live ? 'polite' : undefined}>{value}</span>
</div>

<style>
	.stat {
		display: grid;
		gap: 4px;
		min-width: 76px;
		padding: 8px 12px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.stat[data-tone] {
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.label {
		font-size: 0.72rem;
		font-weight: 800;
		line-height: 1;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		opacity: 0.75;
	}

	.value {
		line-height: 1;
		white-space: nowrap;
	}
</style>
