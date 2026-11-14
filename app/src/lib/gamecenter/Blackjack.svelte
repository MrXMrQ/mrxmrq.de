<script lang="ts">
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { Beeper, unlockAudio } from '$lib/games/beep';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import Chip from './Chip.svelte';
	import ChipStack from './ChipStack.svelte';
	import PlayingCard from './PlayingCard.svelte';
	import { gc, holdNews, setBalance } from './store.svelte';
	import { coins, coinsLabel } from './texts';
	import type { BjAction, BjAnswer, BjHand, BjResult, BjRow, BjTable } from './types';

	/**
	 * The Blackjack table: the green felt in its wooden rail with the dealer, the cards, the betting
	 * spot and the chip tray, and the bar with the moves below it. The server shuffles, deals, plays
	 * the dealer and pays (blackjack.py); this only sends the bet and the moves and deals the cards
	 * it gets back one after the other from the shoe.
	 */
	let {
		table,
		hand: start = null,
		rows = $bindable([])
	}: { table: BjTable; hand?: BjHand | null; rows?: BjRow[] } = $props();

	const STEP = 340; // ms between two cards
	const HISTORY = 8;
	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
	const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

	// an open hand from before a reload goes on where it was
	let hand = $state<BjHand | null>(untrack(() => start));
	// the chips on the betting spot in the order they were put there (the last one comes off
	// first); they stay after a hand, so "deal" plays the same bet again
	let stack = $state<number[]>(untrack(() => (start ? chipsFor(start.bet) : [])));
	let busy = $state(false); // a request or the cards of its answer are on their way
	let dealing = $state(false); // cards are still arriving: totals and results wait
	let problem = $state<string | null>(null);
	// for every card that just arrived: how it arrives and when
	let motion = $state<Map<string, { kind: 'deal' | 'reveal'; delay: number }>>(new Map());

	const bet = $derived(stack.reduce((a, b) => a + b, 0));
	const balance = $derived(gc.balance);
	const playing = $derived(hand !== null && hand.phase !== 'done');
	const canBet = $derived(!playing && !busy && !!account.user);
	const canDeal = $derived(canBet && bet >= table.min && bet <= balance);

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

	// ----- the cards: keys, which ones are new, where they come from -----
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
			map.set(k, { kind: reveal ? 'reveal' : 'deal', delay: reduced ? 0 : i * STEP });
			if (!reduced) cardSound((i * STEP) / 1000);
		});
		motion = map;
		dealing = order.length > 0 && !reduced;
		hand = next;
		if (dealing) await sleep(order.length * STEP + 160);
		dealing = false;
	}

	/** A card starts at the shoe: its offset from there, set before the first frame. */
	let felt = $state<HTMLElement>();
	function fromShoe(node: HTMLElement) {
		const shoe = felt?.querySelector('.shoe');
		if (!shoe) return;
		const a = shoe.getBoundingClientRect();
		const b = node.getBoundingClientRect();
		node.style.setProperty('--from-x', `${Math.round(a.left - b.left)}px`);
		node.style.setProperty('--from-y', `${Math.round(a.top - b.top)}px`);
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
		return {
			id: h.id, bet: h.bet, staked: h.staked, payout: h.payout ?? 0, label: h.label ?? 'lose',
			dealer: h.dealerTotal, hands: h.hands.map((x) => x.total), at: Date.now()
		};
	}

	function deal() {
		if (!canDeal) return;
		send('gc/blackjack/deal', { bet }, bet);
	}

	function act(action: BjAction) {
		if (!hand || busy || dealing || !hand.actions.includes(action)) return;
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

	// ----- totals and results -----
	const totalText = (total: number, soft: boolean) => (soft && total < 21 ? `${total - 10}/${total}` : String(total));

	const RESULT: Record<BjResult, { tone: string; text: () => string }> = {
		blackjack: { tone: 'gold', text: () => 'Blackjack!' },
		win: { tone: 'grass', text: () => tr('Gewonnen', 'Won') },
		push: { tone: 'sky', text: () => tr('Unentschieden', 'Push') },
		lose: { tone: 'redstone', text: () => tr('Verloren', 'Lost') },
		bust: { tone: 'redstone', text: () => tr('Überkauft', 'Bust') }
	};

	/** the line in the middle of the felt: a result, the insurance question or a hint */
	const message = $derived.by(() => {
		if (!hand || dealing || busy) return null;
		if (hand.phase === 'insurance') {
			return {
				tone: 'lava',
				big: tr('Versicherung?', 'Insurance?'),
				small: tr(`Die Bank zeigt ein Ass. Kostet ${coins(hand.hands[0].bet / 2)}, zahlt 2:1, wenn sie Blackjack hat.`, `The dealer shows an ace. Costs ${coins(hand.hands[0].bet / 2)}, pays 2:1 if it has blackjack.`)
			};
		}
		if (hand.phase === 'player') return null;
		const net = (hand.payout ?? 0) - hand.staked;
		const ins = hand.insurancePay ? tr(` · Versicherung zahlt ${coins(hand.insurancePay)}`, ` · insurance pays ${coins(hand.insurancePay)}`) : '';
		if (hand.label === 'blackjack') return { tone: 'gold', big: 'Blackjack!', small: `+${coinsLabel(net)}${ins}` };
		if (hand.label === 'win') return { tone: 'grass', big: `+${coins(net)}`, small: tr(`Gewonnen${ins}`, `You win${ins}`) };
		if (hand.label === 'push') return { tone: 'sky', big: tr('Unentschieden', 'Push'), small: tr(`Einsatz zurück${ins}`, `Bet back${ins}`) };
		const bust = hand.hands.every((h) => h.result === 'bust');
		return {
			tone: 'redstone',
			big: hand.dealerBlackjack ? tr('Bank: Blackjack', 'Dealer: blackjack') : bust ? tr('Überkauft', 'Bust') : tr('Bank gewinnt', 'Dealer wins'),
			small: `−${coinsLabel(-net)}${ins}`
		};
	});

	const hint = $derived.by(() => {
		if (!account.user) return tr('Melde dich an, um Coins zu setzen.', 'Sign in to bet coins.');
		if (playing && hand?.phase === 'player' && !dealing && !busy) {
			const h = hand.hands[hand.active];
			const which = hand.hands.length > 1 ? tr(`Hand ${hand.active + 1}: `, `Hand ${hand.active + 1}: `) : '';
			return tr(`${which}${totalText(h.total, h.soft)} · Karte oder halten?`, `${which}${totalText(h.total, h.soft)} · hit or stand?`);
		}
		if (!playing && !stack.length) return tr('Klick Chips aus der Ablage auf den Einsatz.', 'Click chips from the tray onto the bet.');
		return null;
	});

	// ----- keys: H S D P (I/N for insurance), Space deals -----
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
			if (target?.closest('button, a') && !target.closest('.tray-chip')) return;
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
</script>

<svelte:window onkeydown={onKeydown} />

<div class="bj">
	<div class="rail">
		<div class="felt" bind:this={felt} class:over={hand?.phase === 'done' && !dealing && !busy}>
			<span class="shoe" aria-hidden="true"><span class="shoe-card"></span></span>
			<span class="arc" aria-hidden="true"></span>

			<!-- the dealer -->
			<div class="zone dealer" role="group" aria-label={tr('Bank', 'Dealer')}>
				<p class="who">
					<span>{tr('Bank', 'Dealer')}</span>
					{#if hand && !dealing}<span class="total num">{hand.dealerTotal}</span>{/if}
				</p>
				<div class="cards">
					{#if hand}
						<!-- a new hand: new cards, every one dealt again -->
						{#key hand.id}
							{#each hand.dealer as card, i (dKey(i, card))}
								{@const m = motion.get(dKey(i, card))}
								<span class="slot-card" use:fromShoe><PlayingCard {card} motion={m?.kind ?? 'none'} delay={m?.delay ?? 0} /></span>
							{/each}
						{/key}
					{:else}
						<span class="ghost"></span><span class="ghost"></span>
					{/if}
				</div>
			</div>

			<!-- the middle of the table: the print, or what just happened -->
			<div class="middle" aria-live="polite">
				{#if message}
					<div class="banner" data-tone={message.tone}>
						<p class="big">{message.big}</p>
						<p class="small">{message.small}</p>
					</div>
				{:else}
					<p class="print" aria-hidden="true">
						<span class="print-big">{tr('Blackjack zahlt 3 zu 2', 'Blackjack pays 3 to 2')}</span>
						<span class="print-small">{tr('Bank steht auf allen 17 · Versicherung zahlt 2 zu 1', 'Dealer stands on all 17s · insurance pays 2 to 1')}</span>
					</p>
				{/if}
			</div>

			<!-- the player's seat: the betting spot beside the hands -->
			<div class="seat">
				<!-- the betting spot with the chips on it -->
				<div class="spot" class:empty={!stack.length} class:live={playing}>
					<span class="spot-chips">{#if stack.length}<ChipStack chips={stack} unit={4} />{/if}</span>
					<span class="spot-sum">
						{#if stack.length}<strong class="num">{coins(bet)}</strong>{:else}{tr('Einsatz', 'Bet')}{/if}
					</span>
				</div>

				<!-- the player: one hand, or up to four after splitting -->
				<div class="zone player" role="group" aria-label={tr('Deine Hand', 'Your hand')}>
					{#if hand}
						{#key hand.id}
							<div class="hands" class:many={hand.hands.length > 1}>
								{#each hand.hands as h, hi (hi)}
									<div class="hand" class:active={hand.phase === 'player' && hand.active === hi && !dealing}>
										<div class="cards">
											{#each h.cards as card, i (pKey(hi, i, card))}
												{@const m = motion.get(pKey(hi, i, card))}
												<span class="slot-card" use:fromShoe><PlayingCard {card} motion={m?.kind ?? 'none'} delay={m?.delay ?? 0} /></span>
											{/each}
										</div>
										<p class="hand-foot">
											{#if !dealing}<span class="total num">{hand.phase === 'done' ? h.total : totalText(h.total, h.soft)}</span>{/if}
											{#if hand.hands.length > 1 || h.doubled}
												<span class="stake"><PixelIcon name="coin" size={16} />{coins(h.bet)}{#if h.doubled}<span class="doubled">{tr('verdoppelt', 'doubled')}</span>{/if}</span>
											{/if}
											{#if h.result && !dealing}<span class="res" data-tone={RESULT[h.result].tone}>{RESULT[h.result].text()}</span>{/if}
										</p>
									</div>
								{/each}
							</div>
						{/key}
					{:else}
						<div class="cards"><span class="ghost"></span><span class="ghost"></span></div>
					{/if}
				</div>
			</div>
		</div>

		<!-- the chip tray in the rail -->
		<div class="tray" role="group" aria-label={tr('Chips', 'Chips')}>
			{#each table.chips as value (value)}
				<button
					class="tray-chip"
					aria-label={tr(`${coins(value)} setzen`, `Bet ${coins(value)}`)}
					aria-disabled={!canBet || bet + value > balance || bet + value > table.max}
					onclick={() => addChip(value)}
				>
					<Chip {value} />
				</button>
			{/each}
		</div>
	</div>

	<!-- the bar below the table: balance, the moves, the sound -->
	<div class="bar">
		<div class="wallet">
			{#if account.user}
				<span class="w-line"><PixelIcon name="coin" size={16} />{tr('Guthaben', 'Balance')} <strong class="num">{coins(balance)}</strong></span>
				<span class="w-line soft">{tr('Einsatz', 'Bet')} <strong class="num">{coins(playing && hand ? hand.staked : bet)}</strong></span>
			{/if}
		</div>

		<div class="moves">
			{#if !account.user}
				<a class="btn" data-tone="gold" href="/account/">{tr('Anmelden zum Spielen', 'Sign in to play')}</a>
			{:else if hand?.phase === 'insurance'}
				<button class="btn" data-tone="lava" aria-disabled={busy || dealing || !hand.actions.includes('insure')} onclick={() => act('insure')}>
					{tr(`Versichern · ${coins(hand.hands[0].bet / 2)}`, `Insure · ${coins(hand.hands[0].bet / 2)}`)}<kbd>I</kbd>
				</button>
				<button class="btn" aria-disabled={busy || dealing} onclick={() => act('no-insure')}>
					{tr('Ohne', 'No insurance')}<kbd>N</kbd>
				</button>
			{:else if playing && hand}
				{#each MOVES as move (move.action)}
					<button class="btn" data-tone={move.tone} aria-disabled={busy || dealing || !hand.actions.includes(move.action)} onclick={() => act(move.action)}>
						{move.label()}<kbd>{move.key}</kbd>
					</button>
				{/each}
			{:else}
				<button class="btn small" aria-disabled={!canBet || !stack.length} onclick={undoChip}>{tr('Zurück', 'Undo')}</button>
				<button class="btn small" aria-disabled={!canBet || !stack.length} onclick={clearChips}>{tr('Leeren', 'Clear')}</button>
				<button class="btn deal" data-tone="gold" aria-disabled={!canDeal} onclick={deal}>
					{busy ? tr('Teilt aus …', 'Dealing …') : bet ? tr(`Austeilen · ${coins(bet)}`, `Deal · ${coins(bet)}`) : tr('Austeilen', 'Deal')}
				</button>
			{/if}
		</div>

		<div class="tools">
			<MediaToggle kind="sound" on={soundOn} onclick={toggleSound} />
		</div>

		<p class="note" role={problem ? 'alert' : 'status'}>
			{#if problem}<strong>{problem}</strong>{:else if hint}{hint}{:else}&nbsp;{/if}
		</p>
	</div>
</div>

<style>
	.bj {
		display: grid;
		gap: 0;
		width: min(100%, 1060px);
		margin-inline: auto;
	}

	/* ----- the table: a wooden rail around the felt, the chip tray at the bottom ----- */
	.rail {
		--wood: #7a4521;
		--wood-dark: #4f2a12;
		display: grid;
		gap: 10px;
		padding: 14px 14px 12px;
		background:
			linear-gradient(90deg, rgb(0 0 0 / 0.08) 3px, transparent 0) 0 0 / 18px 6px,
			var(--wood);
		box-shadow:
			var(--outline),
			inset 0 4px 0 rgb(255 255 255 / 0.18),
			inset 0 -4px 0 rgb(0 0 0 / 0.25);
	}

	.felt {
		--felt: #17643f;
		--card-w: 84px;
		--card-h: 120px;
		position: relative;
		display: grid;
		grid-template-rows: auto 104px auto;
		justify-items: center;
		gap: 8px;
		padding: 20px 16px 22px;
		overflow: hidden;
		background:
			radial-gradient(ellipse at 50% 38%, rgb(255 255 255 / 0.09), transparent 62%),
			linear-gradient(90deg, rgb(255 255 255 / 0.03) 2px, transparent 0) 0 0 / 12px 12px,
			linear-gradient(rgb(255 255 255 / 0.03) 2px, transparent 0) 0 0 / 12px 12px,
			var(--felt);
		color: #fff6e0;
		box-shadow:
			0 0 0 3px var(--wood-dark),
			inset 0 0 0 3px rgb(0 0 0 / 0.25),
			inset 0 10px 24px rgb(0 0 0 / 0.25);
	}

	/* the gold line of the insurance arc, as on a real table */
	.arc {
		position: absolute;
		left: 50%;
		top: 118px;
		width: min(84%, 720px);
		height: 176px;
		transform: translateX(-50%);
		border: 3px solid rgb(255 216 63 / 0.35);
		border-top: 0;
		border-radius: 0 0 50% 50% / 0 0 100% 100%;
		pointer-events: none;
	}

	/* the shoe the cards come from */
	.shoe {
		position: absolute;
		top: 18px;
		right: 22px;
		display: grid;
		place-items: center;
		width: 72px;
		height: 64px;
		background: #3a2414;
		box-shadow:
			0 0 0 3px #16120f,
			inset 0 4px 0 rgb(255 255 255 / 0.15),
			4px 4px 0 0 rgb(0 0 0 / 0.35);
	}

	.shoe-card {
		width: 40px;
		height: 48px;
		background:
			linear-gradient(45deg, rgb(255 255 255 / 0.14) 25%, transparent 25% 75%, rgb(255 255 255 / 0.14) 75%) 0 0 / 8px 8px,
			#2e62c9;
		box-shadow:
			0 0 0 2px #16120f,
			inset 0 0 0 3px #fffaf0;
	}

	.zone {
		position: relative;
		display: grid;
		justify-items: center;
		gap: 10px;
	}

	.who {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-transform: uppercase;
	}

	.total {
		display: inline-block;
		min-width: 40px;
		padding: 3px 8px;
		background: #fffaf0;
		color: #16120f;
		box-shadow: 0 0 0 2px #16120f;
		margin: 2px;
		text-align: center;
	}

	.cards {
		display: flex;
		min-height: var(--card-h);
	}

	.slot-card {
		display: block;
	}

	/* cards in a hand lie on top of each other, each one moved to the right */
	.player .slot-card + .slot-card {
		margin-left: calc(var(--card-w) * -0.55);
	}

	.dealer .slot-card + .slot-card {
		margin-left: 12px;
	}

	.dealer .slot-card + .slot-card + .slot-card {
		margin-left: calc(var(--card-w) * -0.45);
	}

	.ghost {
		width: var(--card-w);
		height: var(--card-h);
		box-shadow: inset 0 0 0 2px rgb(255 255 255 / 0.22);
	}

	.ghost + .ghost {
		margin-left: 12px;
	}

	/* ----- the middle: the print or the result, always the same height ----- */
	.middle {
		position: relative;
		z-index: 1;
		display: grid;
		place-items: center;
		width: 100%;
	}

	.print {
		display: grid;
		gap: 6px;
		margin: 0;
		text-align: center;
		pointer-events: none;
	}

	.print-big {
		color: rgb(255 216 63 / 0.8);
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.print-small {
		color: rgb(255 246 224 / 0.72);
		font-size: 0.85rem;
		font-weight: 700;
	}

	.banner {
		display: grid;
		justify-items: center;
		gap: 6px;
		max-width: min(100%, 560px);
		padding: 10px 18px 12px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow:
			var(--bevel),
			0 0 0 3px #16120f,
			6px 6px 0 0 rgb(0 0 0 / 0.35);
		text-align: center;
		animation: rise var(--fast) var(--ease) both;
	}

	.big {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
		text-transform: uppercase;
	}

	.small {
		margin: 0;
		font-weight: 800;
	}

	/* ----- the player's hands ----- */
	.hands {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 12px 20px;
	}

	.hands.many {
		--card-w: 66px;
		--card-h: 96px;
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

	.hand-foot {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 6px;
		min-height: 32px;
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
		margin-left: 6px;
		font-size: 0.78rem;
		text-transform: uppercase;
	}

	.res {
		padding: 2px 8px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: 0 0 0 2px #16120f;
		margin: 2px;
		animation: rise var(--fast) var(--ease) both;
	}

	/* the finished hand fades back a little while the next bet goes down */
	.felt.over .hands,
	.felt.over .dealer .cards {
		opacity: 0.82;
	}

	/* ----- the seat: the betting spot to the left of the hands, which stay in the middle ----- */
	.seat {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
		align-items: center;
		gap: 16px;
		width: 100%;
	}

	.seat .spot {
		justify-self: end;
	}

	.seat .player {
		grid-column: 2;
		grid-row: 1;
	}

	.seat .spot {
		grid-column: 1;
		grid-row: 1;
	}

	/* ----- the betting spot ----- */
	.spot {
		display: grid;
		grid-template-rows: 1fr auto;
		justify-items: center;
		align-items: end;
		gap: 4px;
		width: 188px;
		height: 188px;
		padding: 18px 0 22px;
		border-radius: 50%;
		box-shadow:
			inset 0 0 0 3px rgb(255 216 63 / 0.75),
			inset 0 0 0 10px rgb(0 0 0 / 0.12);
	}

	.spot.live {
		box-shadow:
			inset 0 0 0 3px var(--gold),
			inset 0 0 0 10px rgb(255 216 63 / 0.12);
	}

	.spot-chips {
		display: flex;
		align-items: flex-end;
	}


	.spot-sum {
		font-weight: 800;
	}

	.spot.empty .spot-sum {
		align-self: center;
		color: rgb(255 246 224 / 0.75);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-transform: uppercase;
	}

	/* ----- the chip tray ----- */
	.tray {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 6px 10px;
		padding: 10px 12px;
		background: var(--wood-dark);
		box-shadow:
			inset 0 4px 0 rgb(0 0 0 / 0.35),
			inset 0 -2px 0 rgb(255 255 255 / 0.1);
	}

	.tray-chip {
		display: grid;
		place-items: center;
		padding: 0;
		border: 0;
		border-radius: 50%;
		background: none;
		cursor: pointer;
		filter: drop-shadow(0 4px 0 rgb(0 0 0 / 0.45));
		transition:
			transform var(--fast) var(--ease),
			filter var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.tray-chip:hover:not([aria-disabled='true']) {
			transform: translateY(-4px);
			filter: drop-shadow(0 8px 0 rgb(0 0 0 / 0.4));
		}
	}

	.tray-chip:active:not([aria-disabled='true']) {
		transform: translateY(2px);
		filter: drop-shadow(0 2px 0 rgb(0 0 0 / 0.45));
	}

	.tray-chip:focus-visible {
		outline: 3px solid var(--gold);
		outline-offset: 2px;
	}

	.tray-chip[aria-disabled='true'] {
		opacity: 0.4;
		cursor: default;
	}

	/* ----- the bar below the table ----- */
	.bar {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
		align-items: center;
		gap: 10px 16px;
		padding: 14px 16px 12px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		margin: 0 calc(var(--px) * 2) calc(var(--px) * 2) 0;
	}

	.wallet {
		display: grid;
		gap: 2px;
		font-weight: 700;
	}

	.w-line {
		display: flex;
		align-items: center;
		gap: 6px;
	}

	.w-line.soft {
		color: var(--ink-soft);
		font-size: 0.88rem;
	}

	.moves {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 8px;
	}

	.moves .btn {
		margin-block: 0;
	}

	.tools {
		display: flex;
		justify-content: flex-end;
	}

	.note {
		grid-column: 1 / -1;
		min-height: 22px;
		margin: 0;
		color: var(--ink-soft);
		font-size: 0.88rem;
		font-weight: 700;
		text-align: center;
	}

	.note strong {
		color: var(--ink);
	}

	kbd {
		margin-left: 8px;
		padding: 0 4px;
		background: rgb(0 0 0 / 0.12);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	.btn[aria-disabled='true'] {
		opacity: 0.5;
		cursor: default;
		transform: none;
	}

	@media (hover: none) {
		kbd {
			display: none;
		}
	}

	/* ----- small screens ----- */
	@media (max-width: 720px) {
		.felt {
			--card-w: 64px;
			--card-h: 92px;
			grid-template-rows: auto 112px auto;
			padding: 16px 8px 20px;
		}

		/* phones: the spot goes below the hands */
		.seat {
			grid-template-columns: minmax(0, 1fr);
			justify-items: center;
		}

		.seat .player,
		.seat .spot {
			grid-column: 1;
			justify-self: center;
		}

		.seat .spot {
			grid-row: 2;
			width: 160px;
			height: 160px;
		}

		.hands.many {
			--card-w: 52px;
			--card-h: 76px;
		}

		.shoe {
			top: 12px;
			right: 10px;
			width: 52px;
			height: 48px;
		}

		.shoe-card {
			width: 28px;
			height: 34px;
		}

		.arc {
			top: 96px;
			width: 94%;
			height: 150px;
		}

		.print-big {
			font-size: var(--pix-2);
			line-height: 18px;
		}

		.bar {
			grid-template-columns: minmax(0, 1fr) auto;
		}

		.moves {
			grid-column: 1 / -1;
			grid-row: 2;
		}
	}

	@media (max-width: 480px) {
		.rail {
			padding: 8px 8px 8px;
		}

		.moves {
			display: grid;
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}

		.moves .deal {
			grid-column: 1 / -1;
		}

		/* five and four chips */
		.tray {
			gap: 4px 2px;
			padding: 8px 2px;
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

	@media (max-width: 720px) {
		.felt :global(.corner.bottom) {
			display: none;
		}

		.felt :global(.pip) {
			place-self: end;
			margin: 6px;
		}
	}
</style>
