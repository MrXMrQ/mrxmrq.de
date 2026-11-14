<script lang="ts">
	import { account, api } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import Blackjack from '$lib/gamecenter/Blackjack.svelte';
	import { gc } from '$lib/gamecenter/store.svelte';
	import { ago, coins } from '$lib/gamecenter/texts';
	import type { BjHand, BjRow, BjTable } from '$lib/gamecenter/types';
	import { locale, tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/**
	 * Blackjack against the house in the Gamecenter (blackjack.py, docs/gamecenter.md). The table
	 * is the page: it comes first, the rules, figures and the last hands below it.
	 */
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

	const LABEL: Record<BjRow['label'], () => string> = {
		blackjack: () => 'Blackjack',
		win: () => tr('Gewonnen', 'Won'),
		push: () => tr('Unentschieden', 'Push'),
		lose: () => tr('Verloren', 'Lost')
	};
	const LABEL_TONE: Record<BjRow['label'], string> = { blackjack: 'gold', win: 'grass', push: 'sky', lose: 'redstone' };

	useFooter(() => ({
		links: [
			{ href: '#tisch', label: tr('Tisch', 'Table') },
			{ href: '#regeln', label: tr('Regeln', 'Rules') },
			{ href: '/gamecenter/automat/', label: tr('Spielautomat', 'Slot machine') },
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

<section id="tisch" class="band stage" data-tone="emerald" aria-labelledby="bj-title">
	<BandDeco seed={43} count={4} />
	<div class="wrap">
		<header class="stage-head">
			<div>
				<a class="crumb" href="/gamecenter/">← Gamecenter</a>
				<h1 id="bj-title" class="h-band">Blackjack</h1>
			</div>
			<p class="lead">{tr('Du gegen die Bank. Komm näher an 21 als der Dealer, ohne drüber zu gehen.', 'You against the house. Get closer to 21 than the dealer without going over.')}</p>
		</header>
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

<section id="regeln" class="band teeth" data-band="night" aria-label={tr('Regeln und letzte Hände', 'Rules and recent hands')}>
	<BandDeco stars seed={44} count={5} />
	<div class="wrap info">
		<section class="box flat rules" aria-labelledby="bj-rules-h" use:reveal>
			<h2 id="bj-rules-h" class="eyebrow">{tr('Regeln', 'Rules')}</h2>
			<ul>
				<li><span class="mark"><PixelIcon name="spade" size={16} /></span>{tr('Komm näher an 21 als die Bank, ohne drüber zu gehen. Bildkarten zählen 10, das Ass 1 oder 11.', 'Get closer to 21 than the dealer without going over. Face cards count 10, the ace 1 or 11.')}</li>
				<li><span class="mark"><PixelIcon name="crown" size={16} /></span>{tr('Blackjack (Ass und 10 als erste Karten) zahlt 3:2, ein Sieg 1:1, Gleichstand gibt den Einsatz zurück.', 'Blackjack (an ace and a 10 as the first cards) pays 3:2, a win 1:1, a tie gives the bet back.')}</li>
				<li><span class="mark"><PixelIcon name="heart" size={16} /></span>{tr('Die Bank zieht bis 16 und steht auf jeder 17. Unter Ass oder 10 schaut sie nach Blackjack.', 'The dealer draws to 16 and stands on every 17. Under an ace or a 10 it checks for blackjack.')}</li>
				<li><span class="mark"><PixelIcon name="coin" size={16} /></span>{tr('Verdoppeln auf den ersten zwei Karten (auch nach dem Teilen): doppelter Einsatz, genau eine Karte.', 'Double on the first two cards (also after a split): twice the bet, exactly one card.')}</li>
				<li><span class="mark"><PixelIcon name="club" size={16} /></span>{tr(`Teilen bei zwei gleichwertigen Karten, bis zu ${table?.maxHands ?? 4} Hände. Geteilte Asse bekommen je eine Karte.`, `Split two cards of the same value, up to ${table?.maxHands ?? 4} hands. Split aces get one card each.`)}</li>
				<li><span class="mark"><PixelIcon name="shield" size={16} /></span>{tr('Zeigt die Bank ein Ass, kannst du dich für den halben Einsatz versichern (zahlt 2:1).', 'If the dealer shows an ace, you can insure for half the bet (pays 2:1).')}</li>
			</ul>
			<p class="fine">{tr('Tasten: Leertaste teilt aus, H Karte, S Halten, D Verdoppeln, P Teilen, I/N Versicherung.', 'Keys: Space deals, H hit, S stand, D double, P split, I/N insurance.')}</p>
		</section>

		<div class="col">
			<section class="box flat facts" aria-labelledby="bj-facts-h" use:reveal>
				<h2 id="bj-facts-h" class="eyebrow">{tr('Der Tisch', 'The table')}</h2>
				{#if table}
					<ul>
						<li><PixelIcon name="crown" size={16} />{tr('Blackjack zahlt 3:2', 'Blackjack pays 3:2')}</li>
						<li><PixelIcon name="coin" size={16} />{tr(`Einsätze ${coins(table.min)} bis ${coins(table.max)}`, `Bets ${coins(table.min)} to ${coins(table.max)}`)}</li>
						<li><PixelIcon name="star" size={16} />{tr(`${table.decks} Decks, vor jeder Hand neu gemischt`, `${table.decks} decks, shuffled before every hand`)}</li>
						<li><PixelIcon name="shield" size={16} />{tr(`Hausvorteil mit Grundstrategie: ${pct(table.edge)}`, `House edge with basic strategy: ${pct(table.edge)}`)}</li>
					</ul>
				{/if}
				<p class="fine">{tr('Nur Spielgeld: Coins kann man weder kaufen noch auszahlen.', 'Play money only: coins can’t be bought or cashed out.')}</p>
			</section>

			{#if account.user}
				<section class="box flat history" aria-labelledby="bj-hist-h" use:reveal>
					<h2 id="bj-hist-h" class="eyebrow">{tr('Letzte Hände', 'Recent hands')}</h2>
					<ol>
						{#each rows.slice(0, 8) as r (r.id)}
							<li class:won={r.payout > r.staked}>
								<span class="tag" data-tone={LABEL_TONE[r.label]}>{LABEL[r.label]()}</span>
								<span class="score">{r.hands.join(' · ')} <span class="vs">{tr('gegen', 'vs')}</span> {r.dealer}</span>
								<span class="num delta">{r.payout > r.staked ? '+' : r.payout < r.staked ? '−' : '±'}{coins(Math.abs(r.payout - r.staked))}</span>
								<span class="when">{ago(r.at)}</span>
							</li>
						{:else}
							<li class="fine">{tr('Noch keine Hand gespielt.', 'No hands played yet.')}</li>
						{/each}
					</ol>
					{#if gc.ready}<p class="fine">{tr(`Guthaben: ${coins(gc.balance)} Coins`, `Balance: ${coins(gc.balance)} coins`)}</p>{/if}
				</section>
			{/if}
		</div>
	</div>
</section>

<style>
	.stage {
		padding-block: 28px 40px;
	}

	.stage-head {
		position: relative;
		z-index: 1;
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 8px 32px;
		width: min(100%, 1060px);
		margin: 0 auto 18px;
	}

	.stage-head h1 {
		margin: 4px 0 0;
	}

	.crumb {
		font-weight: 800;
		text-decoration: none;
	}

	.crumb:hover {
		text-decoration: underline;
	}

	.lead {
		max-width: 44ch;
		margin: 0;
		font-weight: 700;
	}

	.stage .wrap > :global(.bj) {
		position: relative;
		z-index: 1;
	}

	.info {
		display: grid;
		grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
		gap: 20px;
		align-items: start;
		max-width: calc(1060px + 2 * var(--gutter));
	}

	@media (max-width: 860px) {
		.info {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.col {
		display: grid;
		gap: 20px;
	}

	.info h2 {
		margin: 0;
	}

	.info ul,
	.info ol {
		display: grid;
		gap: 8px;
		margin: 12px 0;
		padding: 0;
		list-style: none;
	}

	.rules li {
		display: flex;
		align-items: flex-start;
		gap: 10px;
		font-size: 0.94rem;
	}

	.mark {
		display: grid;
		flex: none;
		place-items: center;
		width: 26px;
		height: 26px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.facts li {
		display: flex;
		align-items: center;
		gap: 8px;
		font-weight: 700;
	}

	.fine {
		margin: 8px 0 0;
		color: var(--ink-soft);
		font-size: 0.82rem;
	}

	.history ol {
		gap: 4px;
	}

	.history li {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto auto;
		align-items: center;
		gap: 10px;
		padding: 2px 4px;
	}

	.history li.fine {
		display: block;
	}

	.history li.won {
		background: color-mix(in srgb, var(--grass) 22%, transparent);
	}

	.tag {
		padding: 1px 6px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.78rem;
		font-weight: 800;
	}

	.score {
		overflow: hidden;
		font-weight: 700;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.vs {
		color: var(--ink-soft);
		font-weight: 600;
	}

	.delta {
		min-width: 5ch;
		font-weight: 800;
		text-align: right;
	}

	.when {
		min-width: 9ch;
		color: var(--ink-soft);
		font-size: 0.8rem;
		text-align: right;
	}

	.skeleton.block {
		display: block;
		width: min(100%, 1060px);
		height: 760px;
		margin-inline: auto;
	}
</style>
