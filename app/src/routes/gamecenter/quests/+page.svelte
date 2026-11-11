<script lang="ts">
	import { account, api, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import Badge from '$lib/gamecenter/Badge.svelte';
	import QuestCard from '$lib/gamecenter/QuestCard.svelte';
	import { gc } from '$lib/gamecenter/store.svelte';
	import { coins, groupInfo, GROUP_ORDER, rarityName } from '$lib/gamecenter/texts';
	import type { Quest, QuestBoard, Rarity } from '$lib/gamecenter/types';
	import { fmtCountdown } from '$lib/games/format';
	import { Ticker } from '$lib/games/run.svelte';
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/**
	 * The quests: today's three and the bonus, then every permanent quest by game with its badge.
	 * Progress comes from the server, counted from the games played (gamify.metrics).
	 */
	let board = $state<QuestBoard | null>(null);
	let problem = $state<string | null>(null);
	let filter = $state<'all' | 'active' | 'done' | 'locked'>('all');
	const ticker = new Ticker(1000);
	$effect(() => ticker.start());

	function load() {
		api<QuestBoard>('gc/quests')
			.then((b) => {
				board = b;
				problem = null;
			})
			.catch((err) => (problem = errorText(err)));
	}

	// with the account (progress), and again when coins came in (a quest may be done)
	$effect(() => {
		void account.user;
		void gc.bump;
		if (account.ready) load();
	});

	const byId = $derived(new Map((board?.permanent ?? []).map((q) => [q.id, q])));

	function stateOf(q: Quest) {
		return q.doneAt ? 'done' : q.locked ? 'locked' : 'active';
	}

	const groups = $derived.by(() => {
		if (!board) return [];
		const shown = board.permanent.filter((q) => filter === 'all' || stateOf(q) === filter);
		return GROUP_ORDER.map((g) => ({ id: g, info: groupInfo(g), quests: shown.filter((q) => q.group === g) })).filter((g) => g.quests.length);
	});

	const done = $derived(board?.permanent.filter((q) => q.doneAt).length ?? 0);
	const earnedFromQuests = $derived(board?.permanent.filter((q) => q.doneAt).reduce((sum, q) => sum + q.coins, 0) ?? 0);
	const resetIn = $derived.by(() => {
		void ticker.now; // every second
		return board ? board.nextAt - Date.now() : 0;
	});

	const FILTERS = [
		{ id: 'all', label: () => tr('Alle', 'All') },
		{ id: 'active', label: () => tr('Offen', 'Open') },
		{ id: 'done', label: () => tr('Geschafft', 'Done') },
		{ id: 'locked', label: () => tr('Gesperrt', 'Locked') }
	] as const;

	useFooter(() => ({
		links: [
			{ href: '#tages-quests', label: tr('Tages-Quests', 'Daily quests') },
			{ href: '#erfolge', label: tr('Erfolge', 'Achievements') }
		]
	}));
</script>

<svelte:head>
	<title>Quests · Gamecenter · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Tages-Quests und Erfolge mit Abzeichen in vier Seltenheiten: für Wordle, Sudoku, Zip, Pixelsweeper, Snake, Schach, Pixel-Pasch und Pixel-Ships.',
			'Daily quests and achievements with badges in four rarities: for Wordle, Sudoku, Zip, Pixelsweeper, Snake, chess, Pixel-Pasch and Pixel-Ships.'
		)}
	/>
</svelte:head>

<McHero
	tone="sky"
	eyebrow="Gamecenter · Quests"
	title="Quests"
	lead={tr(
		'Tages-Quests für zwischendurch, Erfolge für die lange Strecke. Jeder Erfolg bringt Coins und ein Abzeichen für dein Profil.',
		'Daily quests for in between, achievements for the long run. Every achievement brings coins and a badge for your profile.'
	)}
>
	{#if board && account.user}
		<p class="summary">
			<strong class="num">{done} / {board.permanent.length}</strong>
			{tr('Erfolge', 'achievements')} · <strong class="num">{coins(earnedFromQuests)}</strong>
			{tr('Coins daraus', 'coins from them')}
		</p>
	{:else if account.ready && !account.user}
		<p class="summary">
			{tr('Fortschritt zählt mit Konto.', 'Progress counts with an account.')}
			<a href="/account/">{tr('Anmelden oder registrieren →', 'Sign in or sign up →')}</a>
		</p>
	{/if}
	{#snippet aside()}
		{#if board}
			<div class="box flat legend">
				<p class="eyebrow">{tr('Seltenheit', 'Rarity')}</p>
				<ul>
					{#each Object.entries(board.rarities) as [rarity, amount] (rarity)}
						<li>
							<Badge icon="star" rarity={rarity as Rarity} size={32} />
							<span>{rarityName(rarity as Rarity)}</span>
							<span class="num">{coins(amount)}</span>
						</li>
					{/each}
				</ul>
			</div>
		{/if}
	{/snippet}
</McHero>

<section id="tages-quests" class="band teeth" data-band="night" aria-labelledby="daily-h">
	<BandDeco stars seed={51} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="daily-h" class="h-band">{tr('Tages-Quests', 'Daily quests')}</h2>
				<p class="soft">
					{#if board}
						{tr('Neue Quests in', 'New quests in')} <span class="num">{fmtCountdown(resetIn)}</span>
						· {tr('für alle dieselben, Tageswechsel um Mitternacht', 'the same for everyone, new at midnight (Berlin)')}
					{:else}
						{tr('Drei am Tag, für alle dieselben', 'Three a day, the same for everyone')}
					{/if}
				</p>
			</div>
		</div>
		{#if problem}
			<div class="box flat" role="alert"><p>{problem}</p></div>
		{:else if board}
			<div class="grid daily">
				{#each board.daily as quest, i (quest.id)}
					<div use:reveal style:--i={i}><QuestCard {quest} /></div>
				{/each}
			</div>
			<div class="bonus" use:reveal><QuestCard quest={board.bonus} compact /></div>
		{:else}
			<span class="skeleton block"></span>
		{/if}
	</div>
</section>

<section id="erfolge" class="band teeth" aria-labelledby="perm-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="perm-h" class="h-band">{tr('Erfolge', 'Achievements')}</h2>
				<p class="soft">{tr('Für immer: einmal geschafft, bleibt das Abzeichen', 'For good: once done, the badge stays')}</p>
			</div>
			<div class="tabs" role="tablist" aria-label={tr('Filter', 'Filter')}>
				{#each FILTERS as f (f.id)}
					<button class="tab" role="tab" aria-selected={filter === f.id} onclick={() => (filter = f.id)}>{f.label()}</button>
				{/each}
			</div>
		</div>
		{#if board}
			{#each groups as group (group.id)}
				<section class="group" aria-labelledby="g-{group.id}">
					<h3 id="g-{group.id}" class="group-head" data-tone={group.info.tone}>
						<span class="swatch"></span>{group.info.name}
						<span class="count num">{group.quests.filter((q) => q.doneAt).length}/{group.quests.length}</span>
					</h3>
					<div class="grid perm">
						{#each group.quests as quest (quest.id)}
							<QuestCard {quest} before={quest.after ? byId.get(quest.after) : undefined} />
						{/each}
					</div>
				</section>
			{:else}
				<div class="box flat"><p>{tr('Hier ist gerade nichts.', 'Nothing here right now.')}</p></div>
			{/each}
		{:else if !problem}
			<span class="skeleton block"></span>
		{/if}
	</div>
</section>

<style>
	.summary {
		margin: 18px 0 0;
		font-weight: 700;
	}

	.summary a {
		color: inherit;
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	.legend {
		min-width: 240px;
	}

	.legend ul {
		display: grid;
		gap: 2px;
		margin: 8px 0 0;
		padding: 0;
		list-style: none;
	}

	.legend li {
		display: grid;
		grid-template-columns: auto 1fr auto;
		align-items: center;
		gap: 10px;
		font-weight: 700;
	}

	.daily {
		--min: 280px;
		gap: 12px 16px;
	}

	.bonus {
		max-width: 560px;
		margin-top: 8px;
	}

	.skeleton.block {
		display: block;
		height: 200px;
	}

	.tabs {
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
		margin: 2px;
		padding: 4px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.tab {
		min-height: 40px;
		padding: 6px 12px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	@media (hover: hover) {
		.tab:hover {
			background: var(--white);
		}
	}

	.tab[aria-selected='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.group + .group {
		margin-top: 28px;
	}

	.group-head {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0 0 10px;
		font-size: var(--pix-2);
		line-height: 20px;
		text-transform: uppercase;
	}

	.count {
		font-family: var(--font-body);
		font-size: 0.85rem;
		font-weight: 800;
		opacity: 0.7;
	}

	.perm {
		--min: 340px;
		gap: 10px 16px;
	}

	@media (max-width: 400px) {
		.perm,
		.daily {
			--min: 240px;
		}
	}
</style>
