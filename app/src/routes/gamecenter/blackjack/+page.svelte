<script lang="ts">
	import { account, api } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import Blackjack from '$lib/gamecenter/Blackjack.svelte';
	import { gc } from '$lib/gamecenter/store.svelte';
	import { coins } from '$lib/gamecenter/texts';
	import type { BjHand, BjRow, BjTable } from '$lib/gamecenter/types';
	import { locale, tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/** Blackjack against the house in the Gamecenter (blackjack.py, docs/gamecenter.md). */
	let table = $state<BjTable | null>(null);
	let hand = $state<BjHand | null>(null);
	let rows = $state<BjRow[]>([]);
	// the table mounts once the first answer is there (with an open hand, if there is one)
	let loaded = $state(false);

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		api<{ table: BjTable; hand?: BjHand | null; hands?: BjRow[] }>('gc/blackjack')
			.then((res) => {
				table = res.table;
				hand = res.hand ?? null;
				rows = res.hands ?? [];
				loaded = true;
			})
			.catch(() => {});
	});

	const pct = (x: number) => `${(x * 100).toLocaleString(locale(), { maximumFractionDigits: 2 })} %`;

	useFooter(() => ({
		links: [
			{ href: '#blackjack', label: 'Blackjack' },
			{ href: '/gamecenter/automat/', label: tr('Spielautomat', 'Slot machine') },
			{ href: '/gamecenter/giga/', label: 'Giga-Slots' },
			{ href: '/gamecenter/', label: 'Gamecenter' }
		]
	}));
</script>

<svelte:head>
	<title>Blackjack · Gamecenter · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Blackjack gegen die Bank im Gamecenter: Chips setzen, ziehen, halten, verdoppeln, teilen. Blackjack zahlt 3:2. Nur Spielgeld.',
			'Blackjack against the house in the Gamecenter: bet chips, hit, stand, double, split. Blackjack pays 3:2. Play money only.'
		)}
	/>
</svelte:head>

<McHero
	tone="emerald"
	eyebrow="Gamecenter"
	title="Blackjack"
	lead={tr(
		'Du gegen die Bank. Setz deine Coins als Chips, komm näher an 21 als der Dealer und geh nicht drüber.',
		'You against the house. Bet your coins as chips, get closer to 21 than the dealer and don’t go over.'
	)}
>
	<div class="hero-links">
		<a class="btn small" href="/gamecenter/">{tr('← Gamecenter', '← Gamecenter')}</a>
		<a class="btn small" href="/gamecenter/automat/">{tr('Spielautomat →', 'Slot machine →')}</a>
	</div>
	{#snippet aside()}
		<div class="box facts" data-tone="gold">
			<p class="eyebrow">{tr('Der Tisch', 'The table')}</p>
			{#if table}
				<ul>
					<li><PixelIcon name="crown" size={16} />{tr('Blackjack zahlt 3:2', 'Blackjack pays 3:2')}</li>
					<li><PixelIcon name="coin" size={16} />{tr(`Einsätze ${coins(table.min)} bis ${coins(table.max)}`, `Bets ${coins(table.min)} to ${coins(table.max)}`)}</li>
					<li><PixelIcon name="star" size={16} />{tr(`Hausvorteil nur ${pct(table.edge)}`, `House edge only ${pct(table.edge)}`)}</li>
				</ul>
			{:else}
				<p>…</p>
			{/if}
			{#if account.user && gc.ready}
				<p class="bal"><PixelIcon name="coin" size={16} />{tr(`Dein Guthaben: ${coins(gc.balance)}`, `Your balance: ${coins(gc.balance)}`)}</p>
			{/if}
		</div>
	{/snippet}
</McHero>

<section id="blackjack" class="band teeth" data-band="night" aria-labelledby="bj-h">
	<BandDeco stars seed={43} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="bj-h" class="h-band">Blackjack</h2>
				<p class="soft">{tr('Chips auf den Einsatz, austeilen, und dann: Karte oder halten?', 'Chips on the bet, deal, and then: hit or stand?')}</p>
			</div>
		</div>
		{#if table && loaded}
			<!-- a new account (sign-in) starts a new table -->
			{#key account.user?.name}
				<Blackjack {table} {hand} bind:rows />
			{/key}
		{:else}
			<span class="skeleton block"></span>
		{/if}
	</div>
</section>

<style>
	.hero-links {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		margin-top: 18px;
	}

	.facts {
		display: grid;
		gap: 10px;
		width: min(340px, 100%);
	}

	.facts p,
	.facts ul {
		margin: 0;
	}

	.facts ul {
		display: grid;
		gap: 6px;
		padding: 0;
		list-style: none;
		font-weight: 700;
	}

	.facts li,
	.bal {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.bal {
		font-weight: 800;
	}

	.skeleton.block {
		display: block;
		height: 640px;
	}
</style>
