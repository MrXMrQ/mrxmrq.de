<script lang="ts">
	import { account, api } from '$lib/account.svelte';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import Avatar from './Avatar.svelte';
	import Badge from './Badge.svelte';
	import Chip from './Chip.svelte';
	import PlayingCard from './PlayingCard.svelte';
	import RouletteWheel from './roulette/RouletteWheel.svelte';
	import { gc } from './store.svelte';
	import { coins } from './texts';
	import type { QuestBoard } from './types';

	/**
	 * The Gamecenter as cards like the games' (GameCard), each with a little pixel picture and,
	 * for accounts, one live line: the Gamecenter itself (for the games grid on /games/), the two
	 * machines, Blackjack, quests and players. `inline` leaves out the own grid, so the cards join the
	 * surrounding one.
	 */
	type CardId = 'center' | 'slots' | 'giga' | 'blackjack' | 'roulette' | 'quests' | 'players';
	let { cards = ['slots', 'giga', 'quests', 'players'], inline = false, start = 0 }: { cards?: CardId[]; inline?: boolean; start?: number } = $props();
	const has = (id: CardId) => cards.includes(id);
	const at = (id: CardId) => (start + cards.indexOf(id)) % 4;

	let board = $state<QuestBoard | null>(null);

	$effect(() => {
		void gc.bump;
		if (!account.user || !(has('quests') || has('center'))) {
			board = null;
			return;
		}
		api<QuestBoard>('gc/quests')
			.then((b) => (board = b))
			.catch(() => (board = null));
	});

	const dailyDone = $derived(board ? board.daily.filter((q) => q.doneAt).length : 0);

	const REELS = ['diamond', 'diamond', 'diamond'];
	// the Giga-Slots' picture: 5 × 5 with a line of diamonds lit up
	const MINI = ['heart', 'skull', 'star', 'bell', 'crown', 'skull', 'emerald', 'skull', 'heart', 'skull', 'diamond', 'diamond', 'diamond', 'diamond', 'diamond', 'bell', 'skull', 'star', 'skull', 'emerald', 'crown', 'heart', 'skull', 'bell', 'skull'];
	const MINI_TONES: Record<string, string> = { heart: 'redstone', bell: 'lava', star: 'sky', emerald: 'emerald', diamond: 'diamond', crown: 'gold', skull: 'dirt' };
	const TONES: Record<string, string> = { diamond: 'diamond' };
	// the European wheel (roulette.py WHEEL) for the Pixellette picture
	const WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26];
</script>

<div class={inline ? 'inline' : 'grid cards'}>
	{#if has('center')}
		<a class="box card" data-tone="gold" href="/gamecenter/" style:--i={at('center')} use:reveal>
			<span class="screen" aria-hidden="true">
				<span class="center-pic">
					<span class="big-coin"><PixelIcon name="coin" size={48} /></span>
					<span class="mini-badges">
						<Badge icon="star" rarity="common" size={28} />
						<Badge icon="crown" rarity="legendary" size={28} />
					</span>
				</span>
			</span>
			<span class="body">
				<span class="h3">Gamecenter</span>
				<span class="tagline">{tr('Coins, Quests, Abzeichen und Casino-Spiele', 'Coins, quests, badges and casino games')}</span>
				{#if account.user && gc.ready}
					<span class="live"><PixelIcon name="coin" size={16} />{tr(`Guthaben ${coins(gc.balance)}`, `Balance ${coins(gc.balance)}`)}</span>
				{/if}
				<span class="foot"><span class="go mono">{tr('Öffnen', 'Open')} <span class="arrow">→</span></span></span>
			</span>
		</a>
	{/if}

	{#if has('slots')}
	<a class="box card" data-tone="pink" href="/gamecenter/automat/" style:--i={at('slots')} use:reveal>
		<span class="screen" aria-hidden="true">
			<span class="reels">
				{#each REELS as symbol, i (i)}
					<span class="reel" data-tone={TONES[symbol]}><PixelIcon name={symbol} size={32} /></span>
				{/each}
				<span class="payline"></span>
			</span>
		</span>
		<span class="body">
			<span class="h3">Pixel-Bandit</span>
			<span class="tagline">{tr('Der Spielautomat: drei Walzen, ein Jackpot', 'The slot machine: three reels, one jackpot')}</span>
			{#if account.user && gc.ready}
				<span class="live"><PixelIcon name="coin" size={16} />{tr(`Guthaben ${coins(gc.balance)}`, `Balance ${coins(gc.balance)}`)}</span>
			{/if}
			<span class="foot"><span class="go mono">{tr('Drehen', 'Spin')} <span class="arrow">→</span></span></span>
		</span>
	</a>

	{/if}

	{#if has('giga')}
	<a class="box card" data-tone="amethyst" href="/gamecenter/giga/" style:--i={at('giga')} use:reveal>
		<span class="screen" aria-hidden="true">
			<span class="mini-grid">
				{#each MINI as symbol, i (i)}
					<span class="mini-cell" class:lit={i >= 10 && i < 15} data-tone={MINI_TONES[symbol]}><PixelIcon name={symbol} size={16} /></span>
				{/each}
			</span>
		</span>
		<span class="body">
			<span class="h3">Giga Pixel-Bandit</span>
			<span class="tagline">{tr('10 × 10 Felder, Einsätze bis 20.000, Gewinne bis 5.000×', '10 × 10 cells, bets up to 20,000, wins up to 5,000×')}</span>
			{#if account.user && gc.ready}
				<span class="live"><PixelIcon name="coin" size={16} />{tr(`Guthaben ${coins(gc.balance)}`, `Balance ${coins(gc.balance)}`)}</span>
			{/if}
			<span class="foot"><span class="go mono">{tr('Alles riskieren', 'Risk it all')} <span class="arrow">→</span></span></span>
		</span>
	</a>

	{/if}

	{#if has('blackjack')}
	<a class="box card" data-tone="emerald" href="/gamecenter/blackjack/" style:--i={at('blackjack')} use:reveal>
		<span class="screen felt-screen" aria-hidden="true">
			<span class="bj-pic">
				<span class="bj-cards"><PlayingCard card="AS" /><PlayingCard card="KH" /></span>
				<span class="bj-chips"><Chip value={100} size={48} /><Chip value={500} size={48} /></span>
			</span>
		</span>
		<span class="body">
			<span class="h3">Pixel-Jack</span>
			<span class="tagline">{tr('Blackjack gegen die Bank: Chips setzen, 21 jagen, 3:2 kassieren', 'Blackjack against the house: bet chips, chase 21, collect 3:2')}</span>
			{#if account.user && gc.ready}
				<span class="live"><PixelIcon name="coin" size={16} />{tr(`Guthaben ${coins(gc.balance)}`, `Balance ${coins(gc.balance)}`)}</span>
			{/if}
			<span class="foot"><span class="go mono">{tr('Platz nehmen', 'Take a seat')} <span class="arrow">→</span></span></span>
		</span>
	</a>

	{/if}

	{#if has('roulette')}
	<a class="box card" data-tone="sky" href="/gamecenter/roulette/" style:--i={at('roulette')} use:reveal>
		<span class="screen felt-screen" aria-hidden="true">
			<span class="rl-pic">
				<span class="rl-wheel"><RouletteWheel wheel={WHEEL} number={17} mini /></span>
				<span class="rl-stack">
					{#each [500, 500, 100, 100, 20] as value, k (k)}<span class="rl-chip" style:bottom="{k * 5}px"><Chip {value} size={48} /></span>{/each}
				</span>
			</span>
		</span>
		<span class="body">
			<span class="h3">Pixellette</span>
			<span class="tagline">{tr('Allein gegen die Bank oder mit Freunden an einem Tisch', 'Alone against the bank or with friends at one table')}</span>
			{#if account.user && gc.ready}
				<span class="live"><PixelIcon name="coin" size={16} />{tr(`Guthaben ${coins(gc.balance)}`, `Balance ${coins(gc.balance)}`)}</span>
			{/if}
			<span class="foot"><span class="go mono">{tr('Tisch eröffnen', 'Open a table')} <span class="arrow">→</span></span></span>
		</span>
	</a>

	{/if}

	{#if has('quests')}
	<a class="box card" data-tone="sky" href="/gamecenter/quests/" style:--i={at('quests')} use:reveal>
		<span class="screen" aria-hidden="true">
			<span class="badges">
				<Badge icon="star" rarity="common" size={40} />
				<Badge icon="shield" rarity="rare" size={40} />
				<Badge icon="trophy" rarity="epic" size={40} />
				<Badge icon="crown" rarity="legendary" size={40} />
			</span>
		</span>
		<span class="body">
			<span class="h3">Quests</span>
			<span class="tagline">{tr('Tages-Quests und Abzeichen in vier Seltenheiten', 'Daily quests and badges in four rarities')}</span>
			{#if board}
				<span class="live" class:done={dailyDone === board.daily.length}>
					<PixelIcon name="check" size={16} />{tr(`Heute ${dailyDone} von ${board.daily.length}`, `Today ${dailyDone} of ${board.daily.length}`)}
				</span>
			{/if}
			<span class="foot"><span class="go mono">{tr('Ansehen', 'View')} <span class="arrow">→</span></span></span>
		</span>
	</a>

	{/if}

	{#if has('players')}
	<a class="box card" data-tone="emerald" href="/gamecenter/spieler/" style:--i={at('players')} use:reveal>
		<span class="screen" aria-hidden="true">
			<span class="podium">
				<span class="spot second"><Avatar name="Pixel" size={35} /><span class="step">2</span></span>
				<span class="spot first"><span class="crown"><PixelIcon name="crown" size={16} /></span><Avatar name="mrxmrq" size={42} /><span class="step">1</span></span>
				<span class="spot third"><Avatar name="Quest" size={35} /><span class="step">3</span></span>
			</span>
		</span>
		<span class="body">
			<span class="h3">{tr('Spieler', 'Players')}</span>
			<span class="tagline">{tr('Profile, Level und Abzeichen aller', 'Everyone’s profile, level and badges')}</span>
			{#if account.user && gc.level}
				<span class="live"><PixelIcon name="star" size={16} />{tr(`Du bist Level ${gc.level.level}`, `You are level ${gc.level.level}`)}</span>
			{/if}
			<span class="foot"><span class="go mono">{tr('Ansehen', 'View')} <span class="arrow">→</span></span></span>
		</span>
	</a>
	{/if}
</div>

<style>
	/* the cards join the grid around them (the games on /games/) */
	.inline {
		display: contents;
	}

	.center-pic {
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.big-coin {
		display: grid;
		place-items: center;
		color: var(--gold);
		filter: drop-shadow(3px 3px 0 color-mix(in srgb, var(--gold) 35%, #000));
	}

	.mini-badges {
		display: grid;
		gap: 6px;
	}

	.cards {
		--min: 250px;
		gap: 24px 20px;
	}

	.card {
		display: flex;
		flex-direction: column;
		padding: 0;
	}

	/* the same little night screen as the games' pictures (GamePreview) */
	.screen {
		display: grid;
		place-items: center;
		height: 160px;
		background:
			linear-gradient(90deg, rgb(255 255 255 / 0.04) 2px, transparent 0) 0 0 / 12px 12px,
			linear-gradient(rgb(255 255 255 / 0.04) 2px, transparent 0) 0 0 / 12px 12px,
			var(--night);
		color: var(--night-fg);
		box-shadow: inset 0 0 0 var(--px) var(--line);
		border: var(--px) solid var(--tone);
		border-bottom-width: calc(var(--px) * 2);
	}

	.reels {
		position: relative;
		display: flex;
		gap: 6px;
		padding: 8px;
		background: #111;
		box-shadow: 0 0 0 3px var(--pink);
	}

	.reel {
		display: grid;
		place-items: center;
		width: 48px;
		height: 56px;
		background: #fffaf0;
		color: var(--tone);
		filter: drop-shadow(2px 2px 0 color-mix(in srgb, var(--tone) 40%, #000));
	}

	.payline {
		position: absolute;
		inset: 50% 2px auto;
		height: 2px;
		background: var(--gold);
	}

	.mini-grid {
		display: grid;
		grid-template-columns: repeat(5, 24px);
		gap: 2px;
		padding: 6px;
		background: #111;
		box-shadow: 0 0 0 3px var(--amethyst);
	}

	.mini-cell {
		display: grid;
		place-items: center;
		height: 24px;
		background: #fffaf0;
		color: var(--tone);
	}

	.mini-cell[data-tone='dirt'] {
		color: #c9bfae;
	}

	.mini-cell.lit {
		background: color-mix(in srgb, var(--diamond) 40%, #fffaf0);
		box-shadow: inset 0 0 0 2px var(--gold);
	}

	.badges {
		display: flex;
		gap: 6px;
	}

	/* Blackjack: two cards and two chips on green */
	.felt-screen {
		background:
			linear-gradient(90deg, rgb(255 255 255 / 0.04) 2px, transparent 0) 0 0 / 12px 12px,
			linear-gradient(rgb(255 255 255 / 0.04) 2px, transparent 0) 0 0 / 12px 12px,
			#17643f;
	}

	.bj-pic {
		display: flex;
		align-items: flex-end;
		gap: 16px;
		--card-w: 64px;
		--card-h: 92px;
	}

	.bj-cards {
		display: flex;
	}

	.bj-cards > :global(.card + .card) {
		margin-left: -28px;
		margin-top: 10px;
	}

	.bj-pic :global(.pip) {
		display: none;
	}

	.rl-pic {
		display: flex;
		align-items: center;
		gap: 18px;
	}

	.rl-wheel {
		display: grid;
		--wheel: 136px;
	}

	/* a pile of chips seen from above, pushed together like on the table */
	.rl-stack {
		position: relative;
		align-self: flex-end;
		width: 48px;
		height: calc(48px + 4 * 5px);
		margin-bottom: 6px;
	}

	.rl-chip {
		position: absolute;
		left: 0;
		filter: drop-shadow(0 2px 0 rgb(0 0 0 / 0.5));
	}

	.bj-chips {
		display: grid;
		gap: 0;
	}

	.bj-chips > :global(.poker-chip + .poker-chip) {
		margin-top: -36px;
	}

	.podium {
		display: flex;
		align-items: flex-end;
		gap: 8px;
	}

	.spot {
		display: grid;
		justify-items: center;
		gap: 2px;
	}

	.step {
		display: grid;
		place-items: center;
		width: 48px;
		background: var(--paper-2);
		color: var(--ink);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		box-shadow: var(--outline-thin);
	}

	.first .step {
		height: 40px;
		background: var(--gold);
		color: var(--on-tone);
	}

	.second .step {
		height: 28px;
	}

	.third .step {
		height: 18px;
	}

	.crown {
		color: var(--gold);
	}

	.body {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 6px;
		padding: 16px 18px 18px;
	}

	.h3 {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.tagline {
		font-weight: 600;
		opacity: 0.92;
	}

	.live {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		align-self: flex-start;
		padding: 1px 6px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.8rem;
		font-weight: 800;
	}

	.live.done::after {
		content: ' ✓';
	}

	.foot {
		display: flex;
		align-items: center;
		margin-top: auto;
		padding-top: 10px;
	}

	.go {
		text-transform: uppercase;
	}

	.arrow {
		display: inline-block;
		transition: transform var(--fast) var(--ease);
	}

	.card:hover .arrow {
		transform: translateX(5px);
	}
</style>
