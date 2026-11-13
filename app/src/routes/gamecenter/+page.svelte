<script lang="ts">
	import { account, api } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import QuestCard from '$lib/gamecenter/QuestCard.svelte';
	import SlotMachine from '$lib/gamecenter/SlotMachine.svelte';
	import { gc, loadCatalog } from '$lib/gamecenter/store.svelte';
	import { bookingName, coins, fmtDate } from '$lib/gamecenter/texts';
	import type { Catalog, QuestBoard, Spin, Transaction } from '$lib/gamecenter/types';
	import { GAMES, gameHref } from '$lib/games';
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/**
	 * The Gamecenter: the own coins and level, the slot machine, today's quests, what every game
	 * pays and the own bookings. Everything is decided on the server (docs/gamecenter.md).
	 */
	let catalog = $state<Catalog | null>(null);
	let board = $state<QuestBoard | null>(null);
	let spins = $state<Spin[]>([]);
	let txs = $state<Transaction[]>([]);
	let more = $state(false);

	$effect(() => {
		loadCatalog()
			.then((c) => (catalog = c))
			.catch(() => (catalog = null));
	});

	// again after logging in or out: progress, spins and bookings belong to the account
	$effect(() => {
		void account.user;
		if (!account.ready) return;
		api<QuestBoard>('gc/quests')
			.then((b) => (board = b))
			.catch(() => (board = null));
		if (!account.user) {
			spins = [];
			txs = [];
			return;
		}
		api<{ spins: Spin[] }>('gc/slots')
			.then((s) => (spins = s.spins ?? []))
			.catch(() => {});
		loadTxs(true);
	});

	// a new balance means new bookings (a game, a quest, a spin)
	$effect(() => {
		void gc.bump;
		if (account.user && gc.ready) loadTxs(true);
	});

	async function loadTxs(fresh = false) {
		const before = !fresh && txs.length ? `?before=${txs[txs.length - 1].id}` : '';
		try {
			const res = await api<{ transactions: Transaction[]; more: boolean }>(`gc/history${before}`);
			txs = fresh ? res.transactions : [...txs, ...res.transactions];
			more = res.more;
		} catch {
			// the list just stays as it is
		}
	}

	const questById = $derived(new Map((catalog ? [...catalog.permanent, ...catalog.daily.flat(), catalog.dailyBonus] : []).map((q) => [q.id, q])));

	/** the games with coins, in the order of the games menu */
	const paying = $derived(catalog ? GAMES.filter((g) => catalog!.rewards.games[g.id]) : []);
	function spanOf(id: string) {
		const modes = Object.values(catalog!.rewards.games[id]);
		return { min: Math.min(...modes.map((m) => m.min)), max: Math.max(...modes.map((m) => m.max)) };
	}

	useFooter(() => ({
		links: [
			{ href: '#automat', label: tr('Spielautomat', 'Slot machine') },
			{ href: '/gamecenter/giga/', label: 'Giga-Slots' },
			{ href: '#heute', label: tr('Heute', 'Today') },
			{ href: '#verdienen', label: tr('Coins verdienen', 'Earn coins') }
		]
	}));
</script>

<svelte:head>
	<title>Gamecenter · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Coins für jedes Spiel, Tages-Quests, Abzeichen und ein Spielautomat: das Gamecenter von mrxmrq.',
			'Coins for every game, daily quests, badges and a slot machine: the Gamecenter of mrxmrq.'
		)}
	/>
</svelte:head>

<McHero
	tone="gold"
	eyebrow="Gamecenter"
	title="Gamecenter"
	lead={tr(
		'Jedes Spiel bringt Coins, Quests bringen mehr und dazu Abzeichen. Ausgeben kannst du sie am Spielautomaten.',
		'Every game brings coins, quests bring more and badges too. Spend them at the slot machine.'
	)}
>
	<div class="hero-links">
		<a class="btn small" href="/gamecenter/giga/">{tr('Giga-Slots →', 'Giga-Slots →')}</a>
		<a class="btn small" href="/gamecenter/quests/">{tr('Quests →', 'Quests →')}</a>
		<a class="btn small" href="/gamecenter/spieler/">{tr('Spieler →', 'Players →')}</a>
	</div>
	{#snippet aside()}
		{#if account.user}
			<div class="box wallet" data-tone="gold">
				<p class="eyebrow">{tr('Dein Guthaben', 'Your balance')}</p>
				<p class="balance num"><PixelIcon name="coin" size={32} />{gc.ready ? coins(gc.balance) : '…'}</p>
				{#if gc.level}
					<p class="lv">
						<span>{tr('Level', 'Level')} <strong class="num">{gc.level.level}</strong></span>
						<span class="soft-num">{tr(`${coins(gc.earned)} verdient`, `${coins(gc.earned)} earned`)}</span>
					</p>
					<span class="bar" style:--p={gc.level.progress}><span></span></span>
					<p class="next">{tr(`noch ${coins(gc.level.to - gc.earned)} bis Level ${gc.level.level + 1}`, `${coins(gc.level.to - gc.earned)} to level ${gc.level.level + 1}`)}</p>
				{/if}
				<a class="profile" href="/gamecenter/profil/?name={encodeURIComponent(account.user.name)}">{tr('Mein Profil →', 'My profile →')}</a>
			</div>
		{:else if account.ready}
			<div class="box wallet" data-tone="gold">
				<p class="eyebrow">{tr('Coins sammeln', 'Collect coins')}</p>
				<p>{tr('Mit einem Konto zählen deine Spiele: Coins, Quests, Abzeichen.', 'With an account your games count: coins, quests, badges.')}</p>
				<a class="btn small" href="/account/">{tr('Anmelden oder registrieren', 'Sign in or sign up')}</a>
			</div>
		{/if}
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
		{#if catalog}
			<SlotMachine table={catalog.slots} bind:spins />
		{:else}
			<span class="skeleton block"></span>
		{/if}
		<a class="box lift giga-teaser" data-tone="amethyst" href="/gamecenter/giga/" use:reveal>
			<span class="g-ico"><PixelIcon name="crown" size={32} /></span>
			<span class="g-txt">
				<strong>Giga-Slots</strong>
				<span>
					{tr(
						'Zu klein? Der große Automat: 10 × 10 Felder, Einsätze bis 20.000, Freispiele und Gewinne bis 5.000-mal den Einsatz.',
						'Too small? The big machine: 10 × 10 cells, bets up to 20,000, free spins and wins up to 5,000 times the bet.'
					)}
				</span>
			</span>
			<span class="g-go mono">{tr('Hin da →', 'Go →')}</span>
		</a>
	</div>
</section>

<section id="heute" class="band teeth" data-tone="sky" aria-labelledby="today-h">
	<BandDeco seed={42} count={4} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="today-h" class="h-band">{tr('Heute', 'Today')}</h2>
				<p class="soft">
					{tr('Drei Tages-Quests, für alle gleich; alle drei bringen den Tagesbonus.', 'Three daily quests, the same for everyone; all three bring the daily bonus.')}
				</p>
			</div>
			<a class="btn small" href="/gamecenter/quests/">{tr('Alle Quests →', 'All quests →')}</a>
		</div>
		{#if board}
			<div class="grid today">
				{#each [...board.daily, board.bonus] as quest, i (quest.id)}
					<div use:reveal style:--i={i}><QuestCard {quest} compact /></div>
				{/each}
			</div>
		{:else}
			<span class="skeleton block"></span>
		{/if}
	</div>
</section>

<section id="verdienen" class="band teeth" data-tone="grass" aria-labelledby="earn-h">
	<BandDeco seed={43} count={4} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="earn-h" class="h-band">{tr('Coins verdienen', 'Earn coins')}</h2>
				<p class="soft">
					{tr(
						'Was jedes Spiel bringt. Tagesrätsel zahlen mehr als freies Spiel, schwere Stufen mehr als leichte, schnelle Lösungen mehr als langsame.',
						'What every game pays. Daily puzzles pay more than free play, hard levels more than easy ones, fast solves more than slow ones.'
					)}
				</p>
			</div>
		</div>
		<div class="grid earn">
			{#each paying as game, i (game.id)}
				{@const span = spanOf(game.id)}
				<a class="box lift earn-card" href={gameHref(game.id)} style:--i={i % 4} use:reveal>
					<span class="ico" data-tone={game.tone}><PixelIcon name={game.icon} size={24} /></span>
					<span class="txt">
						<strong>{game.name}</strong>
						<span class="range num"><PixelIcon name="coin" size={16} />{coins(span.min)}–{coins(span.max)}</span>
					</span>
				</a>
			{/each}
		</div>
		{#if catalog}
			<p class="soft note">
				{tr(
					`Freies Spiel und Matches zahlen ${catalog.rewards.fullPerDay} Mal am Tag voll, danach ein Fünftel. Abgebrochene Spiele bringen nichts. Gezählt wird nur, was der Server geprüft hat.`,
					`Free play and matches pay in full ${catalog.rewards.fullPerDay} times a day, then a fifth. Abandoned games bring nothing. Only what the server checked counts.`
				)}
			</p>
		{/if}
	</div>
</section>

{#if account.user}
	<section id="buchungen" class="band teeth" aria-labelledby="tx-h">
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="tx-h" class="h-band">{tr('Deine Buchungen', 'Your bookings')}</h2>
					<p class="soft">{tr('Jede Änderung deines Guthabens, die neueste zuerst', 'Every change of your balance, newest first')}</p>
				</div>
			</div>
			{#if txs.length}
				<div class="box flat tx-box">
					<table class="tx">
						<thead>
							<tr>
								<th>{tr('Wann', 'When')}</th>
								<th>{tr('Wofür', 'What for')}</th>
								<th class="r">Coins</th>
								<th class="r bal">{tr('Stand', 'Balance')}</th>
							</tr>
						</thead>
						<tbody>
							{#each txs as t (t.id)}
								<tr>
									<td class="when">{fmtDate(t.at)}</td>
									<td>{bookingName(t.kind, t.detail, questById.get(t.detail.quest))}</td>
									<td class="r num" class:plus={t.amount > 0} class:minus={t.amount < 0}>{t.amount > 0 ? '+' : ''}{coins(t.amount)}</td>
									<td class="r num bal">{coins(t.balance)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
					{#if more}<button class="btn small" onclick={() => loadTxs()}>{tr('Mehr anzeigen', 'Show more')}</button>{/if}
				</div>
			{:else}
				<div class="box flat"><p>{tr('Noch keine Buchungen. Spiel eine Runde!', 'No bookings yet. Play a round!')}</p></div>
			{/if}
		</div>
	</section>
{/if}

<style>
	.hero-links {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		margin-top: 18px;
	}

	.wallet {
		display: grid;
		gap: 8px;
		width: min(340px, 100%);
	}

	.wallet p {
		margin: 0;
	}

	.balance {
		display: flex;
		align-items: center;
		gap: 10px;
		font-family: var(--font-display);
		font-size: var(--pix-5);
		line-height: 46px;
	}

	.lv {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		font-weight: 700;
	}

	.lv strong {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
	}

	.bar {
		display: block;
		height: 12px;
		background: color-mix(in srgb, var(--white) 60%, transparent);
		box-shadow: var(--outline-thin);
	}

	.bar span {
		display: block;
		width: calc(var(--p) * 100%);
		height: 100%;
		background: var(--grass);
		transition: width var(--slow) var(--ease);
	}

	.next {
		font-size: 0.85rem;
		font-weight: 700;
	}

	.profile {
		font-weight: 800;
		color: inherit;
	}

	.giga-teaser {
		display: flex;
		align-items: center;
		gap: 16px;
		margin-top: 28px;
		color: var(--on-tone);
		text-decoration: none;
	}

	.g-ico {
		display: grid;
		place-items: center;
		flex: none;
		width: 56px;
		height: 56px;
		background: var(--night);
		color: var(--gold);
		box-shadow: var(--outline-thin);
	}

	.g-txt {
		display: grid;
		gap: 4px;
		font-weight: 700;
	}

	.g-txt strong {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		font-weight: 400;
		line-height: 28px;
		text-transform: uppercase;
	}

	.g-go {
		margin-left: auto;
		font-weight: 800;
		text-transform: uppercase;
		white-space: nowrap;
	}

	@media (max-width: 560px) {
		.giga-teaser {
			flex-wrap: wrap;
		}

		.g-go {
			margin-left: 0;
		}
	}

	.skeleton.block {
		display: block;
		height: 280px;
	}

	.today {
		--min: 300px;
		gap: 12px 16px;
	}

	.earn {
		--min: 220px;
		gap: 16px 20px;
	}

	.earn-card {
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.earn-card .ico {
		display: grid;
		place-items: center;
		width: 48px;
		height: 48px;
		flex: none;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.earn-card .txt {
		display: grid;
		gap: 4px;
	}

	.earn-card strong {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 20px;
		text-transform: uppercase;
	}

	.range {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		font-weight: 800;
	}

	.note {
		margin: 20px 0 0;
		max-width: 760px;
		font-weight: 600;
	}

	.tx-box {
		overflow-x: auto;
	}

	.tx {
		width: 100%;
		border-collapse: collapse;
	}

	.tx th,
	.tx td {
		padding: 8px 10px;
		text-align: left;
	}

	.tx th {
		font-size: 0.75rem;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.tx tbody tr:nth-child(odd) {
		background: var(--paper-2);
	}

	.tx .r {
		text-align: right;
	}

	.tx .when {
		white-space: nowrap;
		color: var(--ink-soft);
	}

	.plus {
		color: color-mix(in srgb, var(--grass) 60%, var(--ink));
		font-weight: 800;
	}

	.minus {
		color: color-mix(in srgb, var(--redstone) 70%, var(--ink));
		font-weight: 800;
	}

	/* phones: no sideways scrolling; the balance after each booking is the column to spare */
	@media (max-width: 560px) {
		.tx .bal {
			display: none;
		}

		.tx th,
		.tx td {
			padding: 8px 6px;
		}

		.tx .when {
			font-size: 0.8rem;
		}
	}

	.tx-box .btn {
		margin-top: 12px;
	}
</style>
