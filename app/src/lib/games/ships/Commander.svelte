<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { TIERS, type Commander } from './rules';

	/**
	 * A commander's card: pixel portrait in its tone, name, role, play style and the three
	 * abilities with tier, cost (energy pips) and rule. With `onselect` the card is a choice
	 * (radio) and shows when it is the selected one; `compact` (the lobby) shows one short line
	 * per ability instead of the rule and leaves out the play style, so three fit side by side.
	 */
	let {
		commander,
		selected = false,
		onselect,
		disabled = false,
		compact = false
	}: { commander: Commander; selected?: boolean; onselect?: () => void; disabled?: boolean; compact?: boolean } = $props();
</script>

{#snippet body()}
	<span class="top">
		<span class="portrait" data-tone={commander.tone}><PixelIcon name={commander.icon} size={32} /></span>
		<span class="who">
			<span class="cname">{commander.name}</span>
			<span class="role">{commander.role}</span>
		</span>
		{#if onselect}<span class="mark" aria-hidden="true">{selected ? tr('Gewählt', 'Chosen') : tr('Wählen', 'Choose')}</span>{/if}
	</span>
	{#if !compact}<span class="style">{commander.style}</span>{/if}
	<span class="abilities">
		{#each commander.abilities as a (a.id)}
			<span class="ability">
				<span class="aname">
					<span class="tier" data-tier={a.tier}>{TIERS[a.tier].name}</span>
					<strong>{a.name}</strong>
					<span class="cost" role="img" title={tr(`${a.cost} Energie`, `${a.cost} energy`)} aria-label={tr(`${a.cost} Energie`, `${a.cost} energy`)}>
						{#each { length: a.cost }, i (i)}<span class="bolt"></span>{/each}
					</span>
				</span>
				<span class="rule">{compact ? a.short : a.rule}</span>
			</span>
		{/each}
	</span>
{/snippet}

{#if onselect}
	<button type="button" class="card" class:compact class:selected role="radio" aria-checked={selected} {disabled} onclick={onselect} data-tone={commander.tone}>
		{@render body()}
	</button>
{:else}
	<div class="card" class:compact data-tone={commander.tone}>{@render body()}</div>
{/if}

<style>
	.card {
		display: grid;
		gap: 8px;
		align-content: start;
		padding: 12px 14px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		margin: 4px 10px 10px 4px;
		font: inherit;
		text-align: left;
	}

	button.card {
		cursor: pointer;
		transition: transform var(--fast) var(--ease);
	}

	button.card:hover:not(:disabled) {
		transform: translateY(-3px);
	}

	button.card:disabled {
		cursor: default;
	}

	.card.selected {
		box-shadow:
			var(--outline),
			var(--drop),
			inset 0 0 0 4px var(--tone);
		background: color-mix(in srgb, var(--tone) 14%, var(--white));
	}

	.top {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto;
		align-items: center;
		gap: 10px;
	}

	.portrait {
		display: grid;
		place-items: center;
		width: 48px;
		height: 48px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.who {
		display: grid;
		gap: 2px;
	}

	.cname {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	/* three side by side in the lobby: the name a step smaller */
	.compact .cname {
		font-size: var(--pix-2);
		line-height: 18px;
	}

	.compact .portrait {
		width: 40px;
		height: 40px;
	}

	/* narrow cards: the mark gets its own row under portrait and name, so it never covers them */
	.compact .top {
		grid-template-columns: auto minmax(0, 1fr);
	}

	.compact .mark {
		grid-column: 1 / -1;
		justify-self: start;
	}

	.who {
		min-width: 0;
		overflow-wrap: anywhere;
	}

	.role {
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.mark {
		padding: 3px 8px;
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
		background: var(--paper-2);
	}

	.selected .mark {
		background: var(--tone);
		color: var(--tone-fg);
	}

	.style {
		font-size: 0.88rem;
		font-weight: 600;
	}

	.abilities {
		display: grid;
		gap: 6px;
	}

	.ability {
		display: grid;
		gap: 2px;
		padding-top: 6px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
	}

	/* level and cost in one row, the name below: the same in every card, however long it is */
	.aname {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: center;
		gap: 2px 8px;
	}

	.aname strong {
		grid-row: 2;
		grid-column: 1 / -1;
	}

	.tier {
		justify-self: start;
	}

	.tier {
		padding: 1px 6px;
		font-size: 0.66rem;
		font-weight: 800;
		text-transform: uppercase;
		background: var(--paper-2);
	}

	.tier[data-tier='mid'] {
		background: color-mix(in srgb, var(--tone) 30%, var(--paper-2));
	}

	.tier[data-tier='ultimate'] {
		background: var(--tone);
		color: var(--tone-fg);
	}

	.cost {
		display: inline-flex;
		gap: 2px;
	}

	.bolt {
		width: 6px;
		height: 10px;
		background: var(--gold);
		box-shadow: 0 0 0 1px #16120f;
	}

	.rule {
		font-size: 0.8rem;
		font-weight: 600;
		color: var(--ink-soft);
	}
</style>
