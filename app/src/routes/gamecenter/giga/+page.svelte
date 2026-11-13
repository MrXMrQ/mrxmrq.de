<script lang="ts">
	import { account, api } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import GigaMachine from '$lib/gamecenter/GigaMachine.svelte';
	import { gc } from '$lib/gamecenter/store.svelte';
	import { coins } from '$lib/gamecenter/texts';
	import type { GigaSpin, GigaTable } from '$lib/gamecenter/types';
	import { locale, tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/**
	 * The Giga-Slots: the Gamecenter's big machine with a 10 × 10 grid, bets up to 20,000 and wins
	 * up to 5,000 times the bet (giga.py, docs/gamecenter.md).
	 */
	let table = $state<GigaTable | null>(null);
	let spins = $state<GigaSpin[]>([]);

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		api<{ table: GigaTable; spins?: GigaSpin[] }>('gc/giga')
			.then((res) => {
				table = res.table;
				spins = res.spins ?? [];
			})
			.catch(() => {});
	});

	const oneIn = (p: number) => Math.round(1 / p).toLocaleString(locale());

	useFooter(() => ({
		links: [
			{ href: '#giga', label: 'Giga-Slots' },
			{ href: '/gamecenter/automat/', label: tr('Spielautomat', 'Slot machine') },
			{ href: '/gamecenter/', label: 'Gamecenter' }
		]
	}));
</script>

<svelte:head>
	<title>Giga-Slots · Gamecenter · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Der große Automat im Gamecenter: zehn Walzen, Gewinnlinien in alle Richtungen, Orbs, Freispiele und Gewinne bis 5.000-mal den Einsatz. Nur Spielgeld.',
			'The big machine of the Gamecenter: ten reels, winning lines in every direction, orbs, free spins and wins up to 5,000 times the bet. Play money only.'
		)}
	/>
</svelte:head>

<McHero
	tone="amethyst"
	eyebrow="Gamecenter"
	title="Giga-Slots"
	lead={tr(
		'100 Felder, Einsätze bis 20.000. Meistens verlierst du, manchmal kommt ein Teil zurück, und ganz selten explodiert alles.',
		'100 cells, bets up to 20,000. Mostly you lose, sometimes a part comes back, and very rarely everything explodes.'
	)}
>
	<div class="hero-links">
		<a class="btn small" href="/gamecenter/">{tr('← Gamecenter', '← Gamecenter')}</a>
		<a class="btn small" href="/gamecenter/automat/">{tr('Kleiner Automat →', 'Small machine →')}</a>
	</div>
	{#snippet aside()}
		<div class="box facts" data-tone="gold">
			<p class="eyebrow">{tr('Die Zahlen', 'The numbers')}</p>
			{#if table}
				<ul>
					<li><PixelIcon name="crown" size={16} />{tr(`Freispiele: 1 zu ${oneIn(table.freeChance)}`, `Free spins: 1 in ${oneIn(table.freeChance)}`)}</li>
					<li><PixelIcon name="diamond" size={16} />{tr(`500× oder mehr: 1 zu ${oneIn(table.gigaChance)}`, `500× or more: 1 in ${oneIn(table.gigaChance)}`)}</li>
					<li><PixelIcon name="trophy" size={16} />{tr(`Höchstens ${coins(table.cap)}× Einsatz`, `At most ${coins(table.cap)}× the bet`)}</li>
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

<section id="giga" class="band teeth" data-band="night" aria-labelledby="giga-h">
	<BandDeco stars seed={51} count={7} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="giga-h" class="h-band">Giga-Slots</h2>
				<p class="soft">
					{tr(
						'Zehn Walzen, vier gleiche in einer Linie gewinnen, auch diagonal. Kreuzende Linien vervielfachen, Orbs multiplizieren, vier Kronen starten die Freispiele.',
						'Ten reels, four of a kind in a line win, diagonals too. Crossing lines multiply, orbs multiply, four crowns start the free spins.'
					)}
				</p>
			</div>
		</div>
		{#if table}
			<GigaMachine {table} bind:spins />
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
