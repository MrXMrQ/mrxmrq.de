<script lang="ts">
	import { account, api } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import Blackjack from '$lib/gamecenter/Blackjack.svelte';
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

	/** the moves, explained for someone who never played (part 3 of the rules) */
	const ACTIONS: { icon: string; tone: string; name: () => string; text: () => string }[] = [
		{ icon: 'card', tone: 'grass', name: () => tr('Karte ziehen', 'Hit'), text: () => tr('Du bekommst eine weitere Karte. Geht so oft, bis du hältst oder über 21 kommst.', 'You get one more card. As often as you like, until you stand or go over 21.') },
		{ icon: 'check', tone: 'redstone', name: () => tr('Halten', 'Stand'), text: () => tr('Du behältst deine Karten und beendest deinen Zug. Dann spielt die Bank.', 'You keep your cards and end your turn. Then the dealer plays.') },
		{ icon: 'coin', tone: 'gold', name: () => tr('Verdoppeln', 'Double'), text: () => tr('Du setzt noch einmal so viel und bekommst genau eine Karte, dann ist dein Zug vorbei. Nur mit den ersten zwei Karten.', 'You bet the same again and get exactly one card, then your turn is over. Only with your first two cards.') },
		{ icon: 'split', tone: 'sky', name: () => tr('Teilen', 'Split'), text: () => tr('Zwei Karten mit gleichem Wert (z. B. 8 und 8) werden zwei eigene Hände, jede mit dem gleichen Einsatz. Du spielst sie nacheinander.', 'Two cards of the same value (say 8 and 8) become two hands of their own, each with the same bet. You play them one after the other.') },
		{ icon: 'shield', tone: 'lava', name: () => tr('Versicherung', 'Insurance'), text: () => tr('Zeigt die Bank ein Ass, kannst du dich gegen ihren Blackjack absichern. Kostet die Hälfte deines Einsatzes.', 'If the dealer shows an ace, you can cover yourself against its blackjack. Costs half your bet.') }
	];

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
			{ href: '#regeln', label: tr('So geht’s', 'How to play') },
			{ href: '/gamecenter/automat/', label: 'Pixel-Bandit' },
			{ href: '/gamecenter/', label: 'Gamecenter' }
		]
	}));
</script>

<svelte:head>
	<title>Pixel-Jack · Gamecenter · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Pixel-Jack: Blackjack gegen die Bank im Gamecenter: Chips setzen, ziehen, halten, verdoppeln, teilen. Blackjack zahlt 3:2. Nur Spielgeld.',
			'Pixel-Jack: Blackjack against the house in the Gamecenter: bet chips, hit, stand, double, split. Blackjack pays 3:2. Play money only.'
		)}
	/>
</svelte:head>

<section id="tisch" class="band stage" data-tone="emerald" aria-labelledby="bj-title">
	<BandDeco seed={43} count={4} />
	<div class="wrap">
		<header class="stage-head">
			<div>
				<a class="crumb" href="/gamecenter/">← Gamecenter</a>
				<h1 id="bj-title" class="h-band">Pixel-Jack</h1>
			</div>
			<p class="lead">{tr('Blackjack gegen die Bank. Komm näher an 21 als der Dealer, ohne drüber zu gehen.', 'Blackjack against the house. Get closer to 21 than the dealer without going over.')}</p>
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

<section id="regeln" class="band teeth" data-band="night" aria-labelledby="bj-rules-h">
	<BandDeco stars seed={44} count={5} />
	<div class="wrap info">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="bj-rules-h" class="h-band">{tr('So geht Blackjack', 'How Blackjack works')}</h2>
				<p class="soft">{tr('Noch nie gespielt? Hier steht alles, was du wissen musst, in der Reihenfolge, in der es passiert.', 'Never played? Here is everything you need, in the order it happens.')}</p>
			</div>
		</div>

		<div class="rules-grid">
			<section class="box flat part" aria-labelledby="r1" use:reveal>
				<h3 id="r1" class="part-h"><span class="no">1</span>{tr('Ziel des Spiels', 'The goal')}</h3>
				<ul class="dots">
					<li>{tr('Komm mit deinen Karten möglichst nah an 21 Punkte.', 'Get as close to 21 points as you can with your cards.')}</li>
					<li>{tr('Du musst mehr Punkte als die Bank haben, ohne über 21 zu kommen.', 'You need more points than the dealer without going over 21.')}</li>
					<li>{tr('Kommst du über 21, hast du dich „überkauft“ und verlierst sofort deinen Einsatz.', 'Go over 21 and you are “bust”: you lose your bet at once.')}</li>
				</ul>
				<div class="values" aria-label={tr('Kartenwerte', 'Card values')}>
					<span class="value"><span class="v-cards">2–10</span><span>{tr('so viel, wie draufsteht', 'what they show')}</span></span>
					<span class="value"><span class="v-cards">{tr('B D K', 'J Q K')}</span><span>{tr('je 10 Punkte', '10 points each')}</span></span>
					<span class="value"><span class="v-cards">{tr('Ass', 'Ace')}</span><span>{tr('1 oder 11, was für dich besser ist', '1 or 11, whichever is better for you')}</span></span>
				</div>
			</section>

			<section class="box flat part" aria-labelledby="r2" use:reveal>
				<h3 id="r2" class="part-h"><span class="no">2</span>{tr('Spielablauf', 'How a hand goes')}</h3>
				<ol class="steps">
					<li>{tr('Du setzt Chips und teilst aus. Du bekommst zwei Karten offen, die Bank eine offene und eine verdeckte.', 'You bet chips and deal. You get two cards face up, the dealer one face up and one face down.')}</li>
					<li>{tr('Du entscheidest: noch eine Karte ziehen oder mit deinen Karten halten. Ziehen kannst du so oft du willst.', 'You decide: take another card or stand with what you have. You can take as many as you like.')}</li>
					<li>{tr('Hältst du, spielt die Bank: Sie deckt ihre Karte auf und zieht, solange sie 16 oder weniger hat. Ab 17 muss sie stehen bleiben.', 'When you stand, the dealer plays: it turns its card over and draws while it has 16 or less. From 17 it must stand.')}</li>
					<li>{tr('Mehr Punkte als die Bank: du gewinnst. Weniger: du verlierst. Gleich viele: du bekommst deinen Einsatz zurück.', 'More points than the dealer: you win. Fewer: you lose. The same: you get your bet back.')}</li>
				</ol>
			</section>

			<section class="box flat part wide" aria-labelledby="r3" use:reveal>
				<h3 id="r3" class="part-h"><span class="no">3</span>{tr('Deine Möglichkeiten', 'What you can do')}</h3>
				<div class="actions">
					{#each ACTIONS as a (a.icon)}
						<div class="action">
							<span class="a-icon" data-tone={a.tone}><PixelIcon name={a.icon} size={24} /></span>
							<span class="a-text">
								<strong class="a-name">{a.name()}</strong>
								<span>{a.text()}</span>
							</span>
						</div>
					{/each}
				</div>
			</section>

			<section class="box flat part" aria-labelledby="r4" use:reveal>
				<h3 id="r4" class="part-h"><span class="no">4</span>{tr('Sonderregeln', 'Special rules')}</h3>
				<div class="payout" aria-label={tr('Auszahlungen', 'Payouts')}>
					<div class="pay pay-bj">
						<span class="pay-h"><PixelIcon name="crown" size={16} />Blackjack</span>
						<strong class="pay-x">3:2</strong>
						<span>{tr('Ass + 10er-Karte als erste zwei Karten. Bei 100 Einsatz: +150', 'Ace + a 10 as your first two cards. Bet 100: +150')}</span>
					</div>
					<div class="pay">
						<span class="pay-h"><PixelIcon name="check" size={16} />{tr('Normaler Sieg', 'Normal win')}</span>
						<strong class="pay-x">1:1</strong>
						<span>{tr('Bei 100 Einsatz: +100', 'Bet 100: +100')}</span>
					</div>
				</div>
				<ul class="dots">
					<li><strong>{tr('Verdoppeln nach dem Teilen:', 'Double after a split:')}</strong> {tr('auch geteilte Hände darfst du verdoppeln.', 'you may double split hands too.')}</li>
					<li><strong>{tr('Geteilte Asse:', 'Split aces:')}</strong> {tr('jede Hand bekommt genau eine weitere Karte. 21 aus einer geteilten Hand zählt als normaler Sieg, nicht als Blackjack.', 'each hand gets exactly one more card. 21 on a split hand is a normal win, not a blackjack.')}</li>
					<li><strong>{tr(`Höchstens ${table?.maxHands ?? 4} Hände:`, `At most ${table?.maxHands ?? 4} hands:`)}</strong> {tr('so oft kannst du insgesamt teilen.', 'that is how far you can split.')}</li>
					<li><strong>{tr('Versicherung:', 'Insurance:')}</strong> {tr('hat die Bank wirklich Blackjack, zahlt sie 2:1, sonst ist der Betrag weg. Dein normaler Einsatz läuft unabhängig davon weiter.', 'if the dealer really has blackjack it pays 2:1, otherwise it is lost. Your normal bet plays on either way.')}</li>
				</ul>
			</section>

			<section class="box flat part" aria-labelledby="r5" use:reveal>
				<h3 id="r5" class="part-h"><span class="no">5</span>{tr('Der Tisch', 'The table')}</h3>
				<dl class="facts">
					<div><dt>{tr('Blackjack-Auszahlung', 'Blackjack pays')}</dt><dd class="num">3:2</dd></div>
					<div><dt>{tr('Normaler Sieg', 'Normal win')}</dt><dd class="num">1:1</dd></div>
					<div><dt>{tr('Einsätze', 'Bets')}</dt><dd>{table ? tr(`${coins(table.min)} bis ${coins(table.max)} Coins`, `${coins(table.min)} to ${coins(table.max)} coins`) : '…'}</dd></div>
					<div><dt>{tr('Karten', 'Cards')}</dt><dd>{tr(`${table?.decks ?? 6} Decks, vor jeder Runde neu gemischt`, `${table?.decks ?? 6} decks, shuffled before every round`)}</dd></div>
					<div><dt>{tr('Hausvorteil', 'House edge')}</dt><dd>{table ? tr(`${pct(table.edge)} bei optimaler Spielweise`, `${pct(table.edge)} with perfect play`) : '…'}</dd></div>
				</dl>
				<p class="fine">{tr('Coins sind reines Spielgeld: Man kann sie weder kaufen noch auszahlen.', 'Coins are play money only: they can’t be bought or cashed out.')}</p>
			</section>

			{#if account.user}
				<section class="box flat part wide history" aria-labelledby="bj-hist-h" use:reveal>
					<h3 id="bj-hist-h" class="part-h">{tr('Deine letzten Hände', 'Your recent hands')}</h3>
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
		max-width: calc(1060px + 2 * var(--gutter));
	}

	.rules-grid {
		position: relative;
		z-index: 1;
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 20px;
		align-items: start;
	}

	.wide {
		grid-column: 1 / -1;
	}

	@media (max-width: 860px) {
		.rules-grid {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.part {
		display: grid;
		gap: 12px;
	}

	.part-h {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-transform: uppercase;
	}

	.no {
		display: grid;
		place-items: center;
		width: 30px;
		height: 30px;
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.dots,
	.steps {
		display: grid;
		gap: 8px;
		margin: 0;
		padding-left: 22px;
	}

	.steps li::marker {
		font-weight: 800;
	}

	.values {
		display: grid;
		gap: 6px;
	}

	.value {
		display: grid;
		grid-template-columns: 104px minmax(0, 1fr);
		align-items: center;
		gap: 10px;
		font-weight: 600;
	}

	.v-cards {
		padding: 3px 8px;
		background: #fffaf0;
		color: #16120f;
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-align: center;
	}

	.actions {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
		gap: 12px 24px;
	}

	.action {
		display: flex;
		align-items: flex-start;
		gap: 12px;
	}

	.a-icon {
		display: grid;
		flex: none;
		place-items: center;
		width: 44px;
		height: 44px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.a-text {
		display: grid;
		gap: 2px;
		font-size: 0.94rem;
	}

	.a-name {
		font-size: 1rem;
	}

	.payout {
		display: grid;
		grid-template-columns: 1.2fr 1fr;
		gap: 10px;
	}

	.pay {
		display: grid;
		gap: 4px;
		padding: 10px 12px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.85rem;
		font-weight: 600;
	}

	.pay-bj {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.pay-h {
		display: flex;
		align-items: center;
		gap: 6px;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.pay-x {
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
	}

	.facts {
		display: grid;
		gap: 0;
		margin: 0;
	}

	.facts div {
		display: flex;
		justify-content: space-between;
		gap: 16px;
		padding: 7px 0;
		border-bottom: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.facts dt {
		font-weight: 600;
	}

	.facts dd {
		margin: 0;
		font-weight: 800;
		text-align: right;
	}

	.facts dd.num {
		font-size: var(--pix-2);
	}

	.fine {
		margin: 0;
		color: var(--ink-soft);
		font-size: 0.82rem;
	}

	.history ol {
		display: grid;
		gap: 4px;
		margin: 0;
		padding: 0;
		list-style: none;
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
