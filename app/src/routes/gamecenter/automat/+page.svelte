<script lang="ts">
	import { account, api } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import SlotMachine from '$lib/gamecenter/SlotMachine.svelte';
	import { gc } from '$lib/gamecenter/store.svelte';
	import { coins } from '$lib/gamecenter/texts';
	import type { SlotTable, Spin } from '$lib/gamecenter/types';
	import { locale, tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/** The classic slot machine of the Gamecenter: three reels, one line (slots.py). */
	let table = $state<SlotTable | null>(null);
	let spins = $state<Spin[]>([]);

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		api<{ table: SlotTable; spins?: Spin[] }>('gc/slots')
			.then((res) => {
				table = res.table;
				spins = res.spins ?? [];
			})
			.catch(() => {});
	});

	const pct = (x: number) => `${(x * 100).toLocaleString(locale(), { maximumFractionDigits: 1 })} %`;

	useFooter(() => ({
		links: [
			{ href: '#automat', label: tr('Spielautomat', 'Slot machine') },
			{ href: '/gamecenter/giga/', label: 'Giga-Slots' },
			{ href: '/gamecenter/', label: 'Gamecenter' }
		]
	}));
</script>

<svelte:head>
	<title>{tr('Spielautomat', 'Slot machine')} · Gamecenter · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Der klassische Spielautomat im Gamecenter: drei Walzen, eine Linie, drei Diamanten sind der Jackpot. Nur Spielgeld.',
			'The classic slot machine of the Gamecenter: three reels, one line, three diamonds are the jackpot. Play money only.'
		)}
	/>
</svelte:head>

<McHero
	tone="pink"
	eyebrow="Gamecenter"
	title={tr('Spielautomat', 'Slot machine')}
	lead={tr(
		'Drei Walzen, eine Linie, kleine Einsätze. Drei Diamanten sind der Jackpot.',
		'Three reels, one line, small bets. Three diamonds are the jackpot.'
	)}
>
	<div class="hero-links">
		<a class="btn small" href="/gamecenter/">{tr('← Gamecenter', '← Gamecenter')}</a>
		<a class="btn small" href="/gamecenter/giga/">{tr('Giga-Slots →', 'Giga-Slots →')}</a>
	</div>
	{#snippet aside()}
		<div class="box facts" data-tone="gold">
			<p class="eyebrow">{tr('Die Zahlen', 'The numbers')}</p>
			{#if table}
				<ul>
					<li><PixelIcon name="diamond" size={16} />{tr(`Jackpot: ${table.three[0].pays}× Einsatz`, `Jackpot: ${table.three[0].pays}× the bet`)}</li>
					<li><PixelIcon name="star" size={16} />{tr(`${pct(table.hitRate)} der Drehungen gewinnen`, `${pct(table.hitRate)} of spins win`)}</li>
					<li><PixelIcon name="coin" size={16} />{tr(`Einsätze ${table.bets[0]} bis ${table.bets[table.bets.length - 1]}`, `Bets ${table.bets[0]} to ${table.bets[table.bets.length - 1]}`)}</li>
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

<section id="automat" class="band teeth" data-band="night" aria-labelledby="slots-h">
	<BandDeco stars seed={41} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="slots-h" class="h-band">{tr('Spielautomat', 'Slot machine')}</h2>
				<p class="soft">{tr('Setz deine Coins. Drei Diamanten sind der Jackpot.', 'Bet your coins. Three diamonds are the jackpot.')}</p>
			</div>
		</div>
		{#if table}
			<SlotMachine {table} bind:spins />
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
		height: 520px;
	}
</style>
