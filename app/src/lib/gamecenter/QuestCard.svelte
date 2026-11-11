<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import Badge from './Badge.svelte';
	import { coins, fmtDate, groupInfo, pick, rarityName, RARITY_TONE } from './texts';
	import type { Quest } from './types';

	/**
	 * One quest: badge (or the icon of a daily quest), name, what to do, progress and reward.
	 * Done ones say when, locked ones what comes first; guests see no progress.
	 */
	let {
		quest,
		before,
		compact = false
	}: {
		quest: Quest;
		/** the quest that has to be done first (locked) */
		before?: Quest;
		compact?: boolean;
	} = $props();

	const done = $derived(!!quest.doneAt);
	const state = $derived(done ? 'done' : quest.locked ? 'locked' : 'active');
	const share = $derived(quest.progress !== undefined ? Math.min(1, quest.progress / quest.goal) : 0);
	const info = $derived(groupInfo(quest.group));
</script>

<article class="quest {state}" class:compact data-tone={quest.rarity ? RARITY_TONE[quest.rarity] : info.tone}>
	{#if quest.rarity}
		<Badge icon={quest.icon} rarity={quest.rarity} size={compact ? 40 : 56} earned={done} />
	{:else}
		<span class="ico" class:off={!done}><PixelIcon name={quest.icon} size={compact ? 16 : 24} /></span>
	{/if}

	<div class="body">
		<div class="top">
			<p class="meta">
				{#if quest.rarity}<span class="rarity">{rarityName(quest.rarity)}</span>{/if}
				<span>{info.name}</span>
			</p>
			<p class="reward" title={tr('Belohnung', 'Reward')}>
				<PixelIcon name="coin" size={16} />
				<span class="num">{done ? '' : '+'}{coins(quest.coins)}</span>
			</p>
		</div>
		<h3 class="name">{pick(quest.name)}</h3>
		<p class="desc">{pick(quest.desc)}</p>

		{#if done}
			<p class="state-line"><PixelIcon name="check" size={16} />{tr(`Geschafft am ${fmtDate(quest.doneAt!)}`, `Done on ${fmtDate(quest.doneAt!)}`)}</p>
		{:else if quest.locked && before}
			<p class="state-line"><PixelIcon name="shield" size={16} />{tr(`Erst: ${pick(before.name)}`, `First: ${pick(before.name)}`)}</p>
		{/if}
		{#if quest.progress !== undefined && !done && quest.goal > 1}
			<div class="progress" role="progressbar" aria-valuemin={0} aria-valuemax={quest.goal} aria-valuenow={quest.progress} aria-label={tr('Fortschritt', 'Progress')}>
				<span class="bar"><span style:width="{share * 100}%"></span></span>
				<span class="num">{coins(quest.progress)} / {coins(quest.goal)}</span>
			</div>
		{/if}
	</div>
</article>

<style>
	.quest {
		position: relative;
		display: grid;
		grid-template-columns: auto minmax(0, 1fr);
		align-items: start;
		gap: 12px 14px;
		padding: 14px 16px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		margin: var(--px) calc(var(--px) * 3) calc(var(--px) * 3) var(--px);
	}

	.quest.done {
		background: color-mix(in srgb, var(--tone) 18%, var(--white));
	}

	.quest.locked {
		opacity: 0.72;
	}

	.compact {
		padding: 10px 12px;
		gap: 10px 12px;
	}

	.ico {
		display: grid;
		place-items: center;
		width: 56px;
		height: 56px;
		margin: 3px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.compact .ico {
		width: 40px;
		height: 40px;
	}

	.ico.off {
		background: var(--tone-soft);
		color: var(--ink);
	}

	.body {
		display: grid;
		gap: 4px;
		min-width: 0;
	}

	.top {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 8px;
	}

	.meta {
		display: flex;
		flex-wrap: wrap;
		gap: 2px 10px;
		margin: 0;
		color: var(--ink-soft);
		font-size: 0.72rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}

	.rarity {
		color: var(--ink);
	}

	.name {
		margin: 0;
		overflow-wrap: anywhere;
		font-size: var(--pix-2);
		line-height: 20px;
		text-transform: uppercase;
	}

	.desc {
		margin: 0;
		font-size: 0.92rem;
	}

	.compact .desc {
		font-size: 0.85rem;
	}

	.state-line {
		display: flex;
		align-items: center;
		gap: 6px;
		margin: 2px 0 0;
		font-size: 0.82rem;
		font-weight: 800;
	}

	.progress {
		display: flex;
		align-items: center;
		gap: 10px;
		margin-top: 4px;
		font-size: 0.8rem;
		font-weight: 800;
	}

	.bar {
		flex: 1;
		height: 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
	}

	.bar span {
		display: block;
		height: 100%;
		background: var(--tone);
		transition: width var(--slow) var(--ease);
	}

	.reward {
		display: flex;
		align-items: center;
		gap: 6px;
		margin: 0;
		padding: 4px 8px;
		background: color-mix(in srgb, var(--gold) 35%, var(--white));
		box-shadow: var(--outline-thin);
		font-weight: 800;
		white-space: nowrap;
		flex: none;
	}

	.done .reward {
		background: var(--paper-2);
		color: var(--ink-soft);
	}

</style>
