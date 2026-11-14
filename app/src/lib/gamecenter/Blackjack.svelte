<script lang="ts">
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { locale, tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { Beeper, unlockAudio } from '$lib/games/beep';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import Chip from './Chip.svelte';
	import PlayingCard from './PlayingCard.svelte';
	import { gc, holdNews, setBalance } from './store.svelte';
	import { ago, coins, coinsLabel } from './texts';
	import type { BjAction, BjAnswer, BjHand, BjResult, BjRow, BjTable } from './types';

	/**
	 * Blackjack against the house. The server shuffles, deals, plays the dealer and pays
	 * (blackjack.py); this table only sends the bet and the moves and deals the cards it gets back
	 * one after the other.
	 */
	let {
		table,
		hand: start = null,
		rows = $bindable([])
	}: { table: BjTable; hand?: BjHand | null; rows?: BjRow[] } = $props();

	const STEP = 320; // ms between two cards
	const HISTORY = 8;
	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
	const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

	// an open hand from before a reload goes on where it was
	let hand = $state<BjHand | null>(untrack(() => start));
	// the chips on the betting spot, in the order they were put there (the last one comes off
	// first); they stay after a hand, so "deal" plays the same bet again
	let stack = $state<number[]>(untrack(() => (start ? chipsFor(start.bet) : [])));

	/** an amount as chips, the biggest first (the bet of a hand that was open before a reload) */
	function chipsFor(amount: number): number[] {
		const out: number[] = [];
		for (const chip of [...table.chips].sort((a, b) => b - a)) {
			while (amount >= chip) {
				out.push(chip);
				amount -= chip;
			}
		}
		return out;
	}
	let busy = $state(false); // a request or the cards of its answer are on their way
	let dealing = $state(false); // cards are still arriving: totals and results wait
	let problem = $state<string | null>(null);
	// for every card that just arrived: how it arrives and when
	let motion = $state<Map<string, { kind: 'deal' | 'reveal'; delay: number }>>(new Map());

	const bet = $derived(stack.reduce((a, b) => a + b, 0));
	const balance = $derived(gc.balance);
	const playing = $derived(hand !== null && hand.phase !== 'done');
	const canBet = $derived(!playing && !busy && !!account.user);

	// ----- sounds (games/beep.ts; muting is remembered as blackjack:muted) -----
	const beeper = new Beeper('blackjack:muted');
	let soundOn = $state(!beeper.muted);
	function toggleSound() {
		beeper.setMuted(soundOn);
		soundOn = !beeper.muted;
		if (soundOn) {
			unlockAudio();
			beeper.tone(880, 0.08);
		}
	}
	const chipSound = () => {
		beeper.tone(1900, 0.03, 0, 'square', 0.03);
		beeper.tone(2500, 0.03, 0.03, 'square', 0.025);
	};
	const cardSound = (at: number) => {
		beeper.tone(260, 0.03, at, 'sawtooth', 0.03);
		beeper.tone(820, 0.02, at + 0.015, 'square', 0.02);
	};
	function resultSound(label: string | null) {
		const notes = (list: number[], step: number, len = 0.12, type: OscillatorType = 'square') =>
			list.forEach((f, i) => beeper.tone(f, len, i * step, type, 0.05));
		if (label === 'blackjack') {
			notes([523, 659, 784, 1047, 1319], 0.09, 0.16);
			notes([1047, 1568], 0.14, 0.3, 'triangle');
		} else if (label === 'win') notes([659, 784, 1047], 0.09);
		else if (label === 'push') notes([440, 440], 0.14, 0.08, 'triangle');
		else notes([330, 262, 196], 0.13, 0.18, 'triangle');
	}

	// ----- the cards: keys, and which ones are new -----
	const pKey = (h: number, i: number, card: string) => `p${h}-${i}-${card}`;
	const dKey = (i: number, card: string | null) => `d${i}-${card ?? 'x'}`;

	function keysOf(view: BjHand | null): string[] {
		if (!view) return [];
		return [...view.hands.flatMap((h, hi) => h.cards.map((c, i) => pKey(hi, i, c))), ...view.dealer.map((c, i) => dKey(i, c))];
	}

	/** Shows a new state of the hand: the cards that weren't there come one after the other. */
	async function show(next: BjHand) {
		const before = new Set(hand?.id === next.id ? keysOf(hand) : []);
		const fresh = keysOf(next).filter((k) => !before.has(k));
		let order: string[];
		if (!hand || hand.id !== next.id) {
			// a new deal: player, dealer, player, dealer, then whatever followed at once
			const first = [pKey(0, 0, next.hands[0].cards[0]), dKey(0, next.dealer[0]), pKey(0, 1, next.hands[0].cards[1]), dKey(1, next.dealer[1])];
			order = [...first.filter((k) => fresh.includes(k)), ...fresh.filter((k) => !first.includes(k))];
		} else {
			// the player's new cards first, then the dealer turns the hidden card and draws
			order = [...fresh.filter((k) => k.startsWith('p')), ...fresh.filter((k) => k.startsWith('d'))];
		}
		const map = new Map<string, { kind: 'deal' | 'reveal'; delay: number }>();
		order.forEach((k, i) => {
			const reveal = k.startsWith('d1-') && hand?.id === next.id && hand.dealer[1] === null;
			map.set(k, { kind: reduced ? 'deal' : reveal ? 'reveal' : 'deal', delay: reduced ? 0 : i * STEP });
			if (!reduced) cardSound((i * STEP) / 1000);
		});
		motion = map;
		dealing = order.length > 0 && !reduced;
		hand = next;
		if (dealing) await sleep(order.length * STEP + 120);
		dealing = false;
	}

	/** One request (a deal or a move) and its answer played out on the table. */
	async function send(path: string, body: object, cost: number) {
		if (busy) return;
		unlockAudio();
		busy = true;
		problem = null;
		holdNews(true);
		// coins on the table leave the balance right away
		if (cost) setBalance(Math.max(0, gc.balance - cost));
		try {
			const res = await api<BjAnswer>(path, body);
			const done = res.hand.phase === 'done';
			const questCoins = res.quests.reduce((sum, q) => sum + q.coins, 0);
			// what came back shows once the cards are there
			setBalance(done ? res.balance - (res.hand.payout ?? 0) - questCoins : res.balance);
			await show(res.hand);
			setBalance(res.balance);
			if (done) {
				resultSound(res.hand.label);
				rows = [toRow(res.hand), ...rows].slice(0, HISTORY);
			}
			if (res.quests.length || done) dispatchEvent(new CustomEvent('gc:refresh'));
		} catch (err) {
			problem = errorText(err);
			if (cost) setBalance(gc.balance + cost);
		} finally {
			holdNews(false);
			busy = false;
		}
	}

	function toRow(h: BjHand): BjRow {
		const total = (cards: (string | null)[]) => cardTotal(cards.filter((c): c is string => !!c)).total;
		return {
			id: h.id, bet: h.bet, staked: h.staked, payout: h.payout ?? 0, label: h.label ?? 'lose',
			dealer: total(h.dealer), hands: h.hands.map((x) => x.total), at: Date.now()
		};
	}

	function deal() {
		if (!canBet || bet < table.min || bet > balance) return;
		send('gc/blackjack/deal', { bet }, bet);
	}

	function act(action: BjAction) {
		if (!hand || busy || !hand.actions.includes(action)) return;
		const cost =
			action === 'insure' ? hand.hands[0].bet / 2 : action === 'double' || action === 'split' ? hand.hands[hand.active].bet : 0;
		send('gc/blackjack/act', { hand: hand.id, action }, cost);
	}

	// ----- chips -----
	function addChip(value: number) {
		if (!canBet) return;
		problem = null;
		if (bet + value > table.max) {
			problem = tr(`Höchstens ${coins(table.max)} Coins pro Hand.`, `At most ${coins(table.max)} coins a hand.`);
			return;
		}
		if (bet + value > balance) {
			problem = tr('Dafür reichen deine Coins nicht.', 'You don’t have enough coins for that.');
			return;
		}
		unlockAudio();
		chipSound();
		stack = [...stack, value];
	}

	function undoChip() {
		if (!canBet || !stack.length) return;
		stack = stack.slice(0, -1);
		chipSound();
	}

	function clearChips() {
		if (!canBet) return;
		stack = [];
		problem = null;
	}

	/** chips that fit nicely in a stack: the biggest first, at most 12 shown */
	const pile = $derived([...stack].sort((a, b) => b - a));

	// ----- the hand's totals and results -----
	function cardTotal(cards: string[]): { total: number; soft: boolean } {
		let total = 0;
		let aces = 0;
		for (const c of cards) {
			if (c[0] === 'A') {
				total += 11;
				aces++;
			} else total += 'TJQK'.includes(c[0]) ? 10 : Number(c[0]);
		}
		while (total > 21 && aces) {
			total -= 10;
			aces--;
		}
		return { total, soft: aces > 0 };
	}

	const totalText = (total: number, soft: boolean) => (soft && total < 21 ? `${total - 10}/${total}` : String(total));

	const RESULT: Record<BjResult, { tone: string; text: () => string }> = {
		blackjack: { tone: 'gold', text: () => 'Blackjack!' },
		win: { tone: 'grass', text: () => tr('Gewonnen', 'Won') },
		push: { tone: 'sky', text: () => tr('Unentschieden', 'Push') },
		lose: { tone: 'redstone', text: () => tr('Verloren', 'Lost') },
		bust: { tone: 'redstone', text: () => tr('Überkauft', 'Bust') }
	};

	const message = $derived.by(() => {
		if (!hand || dealing) return null;
		if (hand.phase === 'insurance') {
			return { tone: 'lava', big: tr('Versicherung?', 'Insurance?'), small: tr(`Die Bank zeigt ein Ass. Versicherung kostet ${coins(hand.hands[0].bet / 2)} und zahlt 2:1, falls sie Blackjack hat.`, `The dealer shows an ace. Insurance costs ${coins(hand.hands[0].bet / 2)} and pays 2:1 if it has blackjack.`) };
		}
		if (hand.phase === 'player') {
			const h = hand.hands[hand.active];
			const which = hand.hands.length > 1 ? tr(`Hand ${hand.active + 1}: `, `Hand ${hand.active + 1}: `) : '';
			return { tone: null, big: `${which}${totalText(h.total, h.soft)}`, small: tr('Karte oder halten?', 'Hit or stand?') };
		}
		const net = (hand.payout ?? 0) - hand.staked;
		const ins = hand.insurancePay ? tr(` · Versicherung zahlt ${coins(hand.insurancePay)}`, ` · insurance pays ${coins(hand.insurancePay)}`) : '';
		if (hand.label === 'blackjack') return { tone: 'gold', big: 'Blackjack!', small: `+${coinsLabel(net)}${ins}` };
		if (hand.label === 'win') return { tone: 'grass', big: `+${coins(net)}`, small: tr(`Gewonnen${ins}`, `You win${ins}`) };
		if (hand.label === 'push') return { tone: 'sky', big: tr('Unentschieden', 'Push'), small: tr(`Einsatz zurück${ins}`, `Bet back${ins}`) };
		const bust = hand.hands.every((h) => h.result === 'bust');
		return {
			tone: 'redstone',
			big: hand.dealerBlackjack ? tr('Bank: Blackjack', 'Dealer: blackjack') : bust ? tr('Überkauft', 'Bust') : tr('Die Bank gewinnt', 'Dealer wins'),
			small: `−${coinsLabel(-net)}${ins}`
		};
	});

	// ----- keys: H S D P (I/N for insurance), Space deals -----
	let felt = $state<HTMLElement>();
	let inView = $state(false);
	$effect(() => {
		if (!felt) return;
		const observer = new IntersectionObserver(([entry]) => (inView = entry.isIntersecting), { threshold: 0.3 });
		observer.observe(felt);
		return () => observer.disconnect();
	});

	function onKeydown(event: KeyboardEvent) {
		if (event.ctrlKey || event.metaKey || event.altKey || !inView || !account.user || event.repeat) return;
		const target = event.target as HTMLElement | null;
		if (target?.closest('input, textarea, select, [contenteditable]')) return;
		const key = event.key.toLowerCase();
		const moves: Record<string, BjAction> = { h: 'hit', s: 'stand', d: 'double', p: 'split', i: 'insure', n: 'no-insure' };
		if (key === ' ') {
			// a focused button handles Space itself, except a chip: Space after the chips deals
			if (target?.closest('button, a') && !target.closest('.chip-btn')) return;
			event.preventDefault();
			if (!playing) deal();
			return;
		}
		if (playing && moves[key]) {
			event.preventDefault();
			act(moves[key]);
		}
	}

	const MOVES: { action: BjAction; key: string; tone: string; label: () => string }[] = [
		{ action: 'hit', key: 'H', tone: 'grass', label: () => tr('Karte', 'Hit') },
		{ action: 'stand', key: 'S', tone: 'redstone', label: () => tr('Halten', 'Stand') },
		{ action: 'double', key: 'D', tone: 'gold', label: () => tr('Verdoppeln', 'Double') },
		{ action: 'split', key: 'P', tone: 'sky', label: () => tr('Teilen', 'Split') }
	];

	const pct = (x: number) => `${(x * 100).toLocaleString(locale(), { maximumFractionDigits: 2 })} %`;
	const LABEL: Record<BjRow['label'], () => string> = {
		blackjack: () => 'Blackjack',
		win: () => tr('Gewonnen', 'Won'),
		push: () => tr('Unentschieden', 'Push'),
		lose: () => tr('Verloren', 'Lost')
	};
	const LABEL_TONE: Record<BjRow['label'], string> = { blackjack: 'gold', win: 'grass', push: 'sky', lose: 'redstone' };
</script>

<svelte:window onkeydown={onKeydown} />

<div class="blackjack">
	<div class="cabinet box" data-tone="emerald">
		<div class="top">
			<p class="marquee"><PixelIcon name="spade" size={16} /> Pixel-Jack <PixelIcon name="heart" size={16} /></p>
			<span class="sound"><MediaToggle kind="sound" on={soundOn} onclick={toggleSound} /></span>
		</div>

		<div class="felt" bind:this={felt} class:over={hand?.phase === 'done' && !dealing && !busy}>
			<span class="shoe" aria-hidden="true"></span>
			<!-- the dealer -->
			<div class="side dealer" aria-label={tr('Bank', 'Dealer')} role="group">
				<p class="who">
					{tr('Bank', 'Dealer')}
					{#if hand && !dealing}<span class="total num">{hand.dealerTotal}</span>{/if}
				</p>
				<div class="cards">
					{#if hand}
						<!-- a new hand: new cards, every one dealt again -->
						{#key hand.id}
							{#each hand.dealer as card, i (dKey(i, card))}
								{@const m = motion.get(dKey(i, card))}
								<PlayingCard {card} motion={m?.kind ?? 'none'} delay={m?.delay ?? 0} />
							{/each}
						{/key}
					{:else}
						<span class="slot"></span><span class="slot"></span>
					{/if}
				</div>
			</div>

			<p class="print" aria-hidden="true">
				<span class="print-big">{tr('Blackjack zahlt 3 zu 2', 'Blackjack pays 3 to 2')}</span>
				<span class="print-small">{tr('Bank steht auf allen 17 · Versicherung zahlt 2 zu 1', 'Dealer stands on all 17s · insurance pays 2 to 1')}</span>
			</p>

			<!-- the player: one hand, or up to four after splitting -->
			<div class="side player" role="group" aria-label={tr('Deine Hand', 'Your hand')}>
				{#if hand}
					{#key hand.id}
					<div class="hands" class:many={hand.hands.length > 1}>
						{#each hand.hands as h, hi (hi)}
							<div class="hand" class:active={playing && hand.active === hi && hand.phase === 'player' && !dealing}>
								<div class="cards">
									{#each h.cards as card, i (pKey(hi, i, card))}
										{@const m = motion.get(pKey(hi, i, card))}
										<PlayingCard {card} motion={m?.kind ?? 'none'} delay={m?.delay ?? 0} />
									{/each}
								</div>
								<p class="hand-foot">
									{#if !dealing}<span class="total num">{hand.phase === 'done' ? h.total : totalText(h.total, h.soft)}</span>{/if}
									<span class="stake"><PixelIcon name="coin" size={16} />{coins(h.bet)}</span>
									{#if h.doubled}<span class="doubled">{tr('verdoppelt', 'doubled')}</span>{/if}
									{#if h.result && !dealing}
										<span class="res" data-tone={RESULT[h.result].tone}>{RESULT[h.result].text()}</span>
									{/if}
								</p>
							</div>
						{/each}
					</div>
					{/key}
				{/if}
				{#if !playing}
					<div class="spot" class:empty={!stack.length} aria-live="polite">
						<span class="pile" aria-hidden="true">
							{#each pile.slice(0, 12) as value, i (i)}
								<span class="in-pile" style:--i={i}><Chip {value} size={42} /></span>
							{/each}
						</span>
						<span class="spot-sum">
							{#if stack.length}
								<strong class="num">{coins(bet)}</strong>
							{:else}
								{tr('Einsatz', 'Bet')}
							{/if}
						</span>
					</div>
				{/if}
			</div>
		</div>

		<div class="result" aria-live="polite">
			{#if message}
				<p class="big" data-tone={message.tone}>{message.big}</p>
				<p class="small">{message.small}</p>
			{:else if busy}
				<p class="big">…</p>
			{:else}
				<p class="small">{tr('Leg Chips auf den Einsatz und teil aus. Wer näher an 21 ist, gewinnt.', 'Put chips on the bet and deal. Closest to 21 wins.')}</p>
				{#if account.user}<p class="key">{tr('Leertaste: austeilen · H, S, D, P: Karte, Halten, Verdoppeln, Teilen', 'Space: deal · H, S, D, P: hit, stand, double, split')}</p>{/if}
			{/if}
		</div>

		{#if !account.user}
			<a class="btn deal" data-tone="gold" href="/account/">{tr('Anmelden zum Spielen', 'Sign in to play')}</a>
		{:else if hand?.phase === 'insurance'}
			<div class="moves">
				<button class="btn" data-tone="lava" aria-disabled={busy || dealing || !hand.actions.includes('insure')} onclick={() => act('insure')}>
					{tr(`Versichern · ${coins(hand.hands[0].bet / 2)}`, `Insure · ${coins(hand.hands[0].bet / 2)}`)} <kbd>I</kbd>
				</button>
				<button class="btn" aria-disabled={busy || dealing} onclick={() => act('no-insure')}>
					{tr('Ohne Versicherung', 'No insurance')} <kbd>N</kbd>
				</button>
			</div>
		{:else if playing && hand}
			<div class="moves">
				{#each MOVES as move (move.action)}
					<button
						class="btn"
						data-tone={move.tone}
						aria-disabled={busy || dealing || !hand.actions.includes(move.action)}
						onclick={() => act(move.action)}
					>
						{move.label()}
						{#if move.action === 'double' || move.action === 'split'}<span class="cost">+{coins(hand.hands[hand.active].bet)}</span>{/if}
						<kbd>{move.key}</kbd>
					</button>
				{/each}
			</div>
		{:else}
			<div class="rack" role="group" aria-label={tr('Chips', 'Chips')}>
				{#each table.chips as value (value)}
					<button
						class="chip-btn"
						aria-label={tr(`${coins(value)} setzen`, `Bet ${coins(value)}`)}
						aria-disabled={!canBet || bet + value > balance || bet + value > table.max}
						onclick={() => addChip(value)}
					>
						<Chip {value} size={70} />
					</button>
				{/each}
			</div>
			<div class="bet-row">
				<button class="btn small" aria-disabled={!canBet || !stack.length} onclick={undoChip}>{tr('Zurück', 'Undo')}</button>
				<button class="btn small" aria-disabled={!canBet || !stack.length} onclick={clearChips}>{tr('Leeren', 'Clear')}</button>
				<button class="btn deal" data-tone="gold" aria-disabled={!canBet || bet < table.min || bet > balance} onclick={deal}>
					{busy ? tr('Teilt aus …', 'Dealing …') : bet ? tr(`Austeilen · ${coins(bet)}`, `Deal · ${coins(bet)}`) : tr('Austeilen', 'Deal')}
				</button>
			</div>
		{/if}

		{#if account.user}
			<p class="wallet">
				<PixelIcon name="coin" size={16} />
				{tr('Guthaben', 'Balance')}: <strong class="num">{coins(balance)}</strong>
				{#if gc.ready && balance < table.min && !playing}<span class="poor">· {tr('zu wenig für eine Hand', 'not enough for a hand')}</span>{/if}
			</p>
		{/if}
		{#if problem}<p class="problem" role="alert">{problem}</p>{/if}
	</div>

	<div class="aside">
		<section class="box flat rules" aria-labelledby="bj-rules-h">
			<h3 id="bj-rules-h" class="eyebrow">{tr('Regeln', 'Rules')}</h3>
			<ul>
				<li><span class="mark"><PixelIcon name="spade" size={16} /></span>{tr('Komm näher an 21 als die Bank, ohne drüber zu gehen. Bildkarten zählen 10, das Ass 1 oder 11.', 'Get closer to 21 than the dealer without going over. Face cards count 10, the ace 1 or 11.')}</li>
				<li><span class="mark"><PixelIcon name="crown" size={16} /></span>{tr('Blackjack (Ass und 10 als erste Karten) zahlt 3:2, ein Sieg 1:1, Gleichstand gibt den Einsatz zurück.', 'Blackjack (an ace and a 10 as the first cards) pays 3:2, a win 1:1, a tie gives the bet back.')}</li>
				<li><span class="mark"><PixelIcon name="heart" size={16} /></span>{tr('Die Bank zieht bis 16 und steht auf jeder 17. Unter Ass oder 10 schaut sie nach Blackjack.', 'The dealer draws to 16 and stands on every 17. Under an ace or a 10 it checks for blackjack.')}</li>
				<li><span class="mark"><PixelIcon name="coin" size={16} /></span>{tr('Verdoppeln auf den ersten zwei Karten (auch nach dem Teilen): doppelter Einsatz, genau eine Karte.', 'Double on the first two cards (also after a split): twice the bet, exactly one card.')}</li>
				<li><span class="mark"><PixelIcon name="club" size={16} /></span>{tr(`Teilen bei zwei gleichwertigen Karten, bis zu ${table.maxHands} Hände. Geteilte Asse bekommen je eine Karte.`, `Split two cards of the same value, up to ${table.maxHands} hands. Split aces get one card each.`)}</li>
				<li><span class="mark"><PixelIcon name="shield" size={16} /></span>{tr('Zeigt die Bank ein Ass, kannst du dich für den halben Einsatz versichern (zahlt 2:1).', 'If the dealer shows an ace, you can insure for half the bet (pays 2:1).')}</li>
			</ul>
			<p class="fine">
				{tr(
					`${table.decks} Decks, vor jeder Hand neu gemischt. Einsätze ${coins(table.min)} bis ${coins(table.max)}. Mit Grundstrategie behält die Bank auf lange Sicht etwa ${pct(table.edge)} der Einsätze.`,
					`${table.decks} decks, shuffled before every hand. Bets ${coins(table.min)} to ${coins(table.max)}. With basic strategy the house keeps about ${pct(table.edge)} of the bets in the long run.`
				)}
			</p>
			<p class="fine">{tr('Nur Spielgeld: Coins kann man weder kaufen noch auszahlen.', 'Play money only: coins can’t be bought or cashed out.')}</p>
		</section>

		{#if account.user}
			<section class="box flat history" aria-labelledby="bj-hist-h">
				<h3 id="bj-hist-h" class="eyebrow">{tr('Letzte Hände', 'Recent hands')}</h3>
				<ol>
					{#each rows.slice(0, HISTORY) as r (r.id)}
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

<style>
	.blackjack {
		display: grid;
		grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr);
		gap: 24px;
		align-items: start;
	}

	@media (max-width: 960px) {
		.blackjack {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.cabinet {
		display: grid;
		justify-items: center;
		gap: 16px;
		text-align: center;
	}

	.top {
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 100%;
	}

	.marquee {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.sound {
		position: absolute;
		right: 0;
	}

	@media (max-width: 480px) {
		.top {
			flex-direction: column;
			gap: 8px;
		}

		.sound {
			position: static;
		}
	}

	/* the green table */
	.felt {
		--felt: #17643f;
		position: relative;
		display: grid;
		grid-template-rows: auto auto auto;
		gap: 14px;
		width: 100%;
		min-height: 440px;
		padding: 18px 12px 22px;
		overflow: hidden;
		background:
			linear-gradient(90deg, rgb(255 255 255 / 0.035) 2px, transparent 0) 0 0 / 12px 12px,
			linear-gradient(rgb(255 255 255 / 0.035) 2px, transparent 0) 0 0 / 12px 12px,
			var(--felt);
		color: #fff6e0;
		box-shadow:
			var(--outline),
			inset 0 0 0 6px #6b3d1e,
			inset 0 0 0 8px rgb(0 0 0 / 0.35);
	}

	/* the shoe the cards come from */
	.shoe {
		position: absolute;
		top: 14px;
		right: 16px;
		width: 44px;
		height: 56px;
		background: #2e62c9;
		box-shadow:
			0 0 0 2px #16120f,
			inset 0 0 0 3px #fffaf0,
			4px 4px 0 0 #3a2414;
	}

	@media (max-width: 600px) {
		.shoe {
			display: none;
		}
	}

	.side {
		display: grid;
		justify-items: center;
		gap: 8px;
	}

	.who {
		display: flex;
		align-items: center;
		gap: 8px;
		margin: 0;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.total {
		display: inline-block;
		min-width: 36px;
		padding: 2px 6px;
		background: #fffaf0;
		color: #16120f;
		box-shadow: 0 0 0 2px #16120f;
		margin: 2px;
	}

	.cards {
		display: flex;
		min-height: var(--card-h, 104px);
	}

	/* cards in a hand lie on top of each other, each one moved to the right */
	.cards > :global(.card + .card) {
		margin-left: calc(var(--card-w, 72px) * -0.55);
	}

	.dealer .cards > :global(.card + .card) {
		margin-left: 10px;
	}

	.dealer .cards > :global(.card + .card + .card) {
		margin-left: calc(var(--card-w, 72px) * -0.45);
	}

	.slot {
		width: var(--card-w, 72px);
		height: var(--card-h, 104px);
		box-shadow: inset 0 0 0 2px rgb(255 255 255 / 0.25);
	}

	.slot + .slot {
		margin-left: 10px;
	}

	.print {
		display: grid;
		gap: 4px;
		margin: 0;
		color: rgb(255 216 63 / 0.75);
		pointer-events: none;
	}

	.print-big {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-transform: uppercase;
	}

	.print-small {
		color: rgb(255 246 224 / 0.7);
		font-size: 0.8rem;
		font-weight: 700;
	}

	.hands {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 14px 18px;
	}

	.hand {
		display: grid;
		justify-items: center;
		gap: 8px;
		padding: 8px;
	}

	.hand.active {
		background: rgb(255 216 63 / 0.12);
		box-shadow: inset 0 0 0 3px var(--gold);
	}

	.hands.many {
		--card-w: 60px;
		--card-h: 88px;
	}

	.hand-foot {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 6px;
		min-height: 30px;
		margin: 0;
		font-weight: 800;
	}

	.stake {
		display: inline-flex;
		align-items: center;
		gap: 4px;
		color: var(--gold);
	}

	.doubled {
		color: var(--gold);
		font-size: 0.8rem;
		text-transform: uppercase;
	}

	.res {
		padding: 2px 6px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: 0 0 0 2px #16120f;
		margin: 2px;
		animation: rise var(--fast) var(--ease) both;
	}

	/* the finished hand fades back a little while the next bet is put down */
	.felt.over .hands,
	.felt.over .dealer .cards {
		opacity: 0.8;
	}

	/* the betting spot: a ring with the chips on it */
	.spot {
		display: grid;
		justify-items: center;
		align-content: end;
		gap: 6px;
		width: 132px;
		height: 132px;
		margin-top: 4px;
		padding-bottom: 14px;
		border-radius: 50%;
		box-shadow:
			inset 0 0 0 3px rgb(255 216 63 / 0.7),
			inset 0 0 0 9px rgb(0 0 0 / 0.12);
	}

	.pile {
		position: relative;
		width: 42px;
		height: 72px;
	}

	.in-pile {
		position: absolute;
		left: 0;
		bottom: calc(var(--i) * 6px);
		animation: drop 140ms var(--ease) both;
	}

	@keyframes drop {
		from {
			opacity: 0;
			transform: translateY(-14px);
		}
	}

	.spot-sum {
		font-weight: 800;
		color: #fff6e0;
	}

	.spot.empty .spot-sum {
		color: rgb(255 246 224 / 0.7);
		text-transform: uppercase;
		font-size: 0.85rem;
		letter-spacing: 0.06em;
	}

	/* always the same height, so nothing below moves when a result appears */
	.result {
		display: grid;
		align-content: center;
		justify-items: center;
		min-height: 92px;
	}

	.big {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.big[data-tone] {
		display: inline-block;
		padding: 6px 12px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
		animation: rise var(--fast) var(--ease) both;
	}

	.small {
		max-width: 52ch;
		margin: 6px 0 0;
		font-weight: 700;
	}

	.key {
		margin: 6px 0 0;
		font-size: 0.8rem;
		font-weight: 700;
		opacity: 0.75;
	}

	@media (hover: none) {
		.key,
		kbd {
			display: none;
		}
	}

	.moves,
	.bet-row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 10px;
	}

	.moves .btn,
	.bet-row .btn {
		margin-block: 0;
	}

	kbd {
		margin-left: 6px;
		padding: 0 4px;
		background: rgb(0 0 0 / 0.12);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	.cost {
		margin-left: 4px;
		font-size: 0.82rem;
		opacity: 0.85;
	}

	.btn[aria-disabled='true'],
	.chip-btn[aria-disabled='true'] {
		opacity: 0.5;
		cursor: default;
		transform: none;
	}

	.rack {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 4px;
		/* nine chips as five and four */
		max-width: 400px;
	}

	.chip-btn {
		display: grid;
		place-items: center;
		padding: 2px;
		border: 0;
		background: none;
		cursor: pointer;
		transition: transform var(--fast) var(--ease);
	}

	.chip-btn:hover:not([aria-disabled='true']) {
		transform: translateY(-3px);
	}

	.chip-btn:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.wallet {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 6px;
		margin: 0;
		font-weight: 700;
	}

	.poor {
		opacity: 0.85;
	}

	.problem {
		margin: 0;
		font-weight: 800;
	}

	.aside {
		display: grid;
		gap: 16px;
	}

	.rules ul,
	.history ol {
		display: grid;
		gap: 8px;
		margin: 10px 0;
		padding: 0;
		list-style: none;
	}

	.rules li {
		display: flex;
		align-items: flex-start;
		gap: 10px;
		font-size: 0.92rem;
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

	.fine {
		margin: 8px 0 0;
		color: var(--ink-soft);
		font-size: 0.82rem;
	}

	/* room for every row from the first hand on: the page below never moves */
	.history ol {
		align-content: start;
		gap: 4px;
		height: calc(8 * 34px);
		overflow: hidden;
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

	@media (max-width: 600px) {
		.felt {
			min-height: 400px;
			--card-w: 56px;
			--card-h: 80px;
		}

		.hands.many {
			--card-w: 48px;
			--card-h: 70px;
		}

		.chip-btn :global(.chip) {
			--size: 56px;
		}
	}

	/* small cards: one corner, the suit moves to the bottom right (two corners would touch) */
	.hands.many :global(.corner.bottom) {
		display: none;
	}

	.hands.many :global(.pip) {
		place-self: end;
		margin: 6px;
	}

	@media (max-width: 600px) {
		.felt :global(.corner.bottom) {
			display: none;
		}

		.felt :global(.pip) {
			place-self: end;
			margin: 6px;
		}

		.moves {
			display: grid;
			grid-template-columns: repeat(2, minmax(0, 1fr));
			width: 100%;
		}
	}
</style>
