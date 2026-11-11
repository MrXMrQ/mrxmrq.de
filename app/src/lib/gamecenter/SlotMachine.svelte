<script lang="ts">
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { locale, tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { gc, setBalance } from './store.svelte';
	import { ago, coins, coinsLabel } from './texts';
	import type { Spin, SlotTable } from './types';

	/**
	 * The slot machine. The server draws the symbols and pays (slots.py); the reels here only show
	 * it: they spin until the answer is there and stop one after the other on what was drawn.
	 */
	let { table, spins = $bindable([]) }: { table: SlotTable; spins?: Spin[] } = $props();

	const CELL = 72; // px per symbol on a reel
	const SPIN_MS = [900, 1250, 1600]; // when each reel stops
	const FILL = 14; // symbols that pass before the result

	const TONES: Record<string, string> = {
		diamond: 'diamond',
		emerald: 'emerald',
		star: 'gold',
		bell: 'lava',
		heart: 'redstone',
		skull: 'dirt'
	};

	const NAMES: Record<string, () => string> = {
		diamond: () => tr('Diamant', 'Diamond'),
		emerald: () => tr('Smaragd', 'Emerald'),
		star: () => tr('Stern', 'Star'),
		bell: () => tr('Glocke', 'Bell'),
		heart: () => tr('Herz', 'Heart'),
		skull: () => tr('Schädel', 'Skull')
	};

	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
	const randomSymbol = () => table.symbols[Math.floor(Math.random() * table.symbols.length)];

	// the table is fixed for a page view: the first value is the one to start with
	let bet = $state(untrack(() => table.bets[1] ?? table.bets[0]));
	// each reel: the symbols on its strip and how far it has moved
	let strips = $state<string[][]>([0, 1, 2].map(() => [randomSymbol(), randomSymbol(), randomSymbol()]));
	let offsets = $state([0, 0, 0]);
	let moving = $state([false, false, false]);
	let spinning = $state(false);
	let result = $state<{ spin: Spin; times: number } | null>(null);
	let problem = $state<string | null>(null);

	const balance = $derived(gc.balance);
	const tooPoor = $derived(gc.ready && balance < bet);

	const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

	async function spin() {
		if (spinning || !account.user) return;
		problem = null;
		result = null;
		spinning = true;
		// the answer decides where the reels stop; they start with it
		const request = api<{ spin: Spin; times: number; balance: number }>('gc/slots/spin', { bet });
		// the bet leaves the balance right away, like a real coin slot
		setBalance(Math.max(0, gc.balance - bet));
		let res: Awaited<typeof request>;
		try {
			res = await request;
		} catch (err) {
			problem = errorText(err);
			spinning = false;
			setBalance(gc.balance + bet);
			return;
		}
		const final = res.spin.reels;
		if (reduced) {
			strips = final.map((s) => [randomSymbol(), s, randomSymbol()]);
		} else {
			strips = strips.map((strip, i) => [strip[0], strip[1], strip[2], ...Array.from({ length: FILL + i * 4 }, randomSymbol), randomSymbol(), final[i], randomSymbol()]);
			offsets = [0, 0, 0];
			await sleep(20);
			moving = [true, true, true];
			offsets = strips.map((strip) => (strip.length - 3) * CELL);
			await sleep(SPIN_MS[2] + 80);
			// settle: the strip becomes just what is visible, back at the top without moving
			moving = [false, false, false];
			strips = strips.map((strip) => strip.slice(-3));
			offsets = [0, 0, 0];
		}
		result = { spin: res.spin, times: res.times };
		setBalance(res.balance);
		spins = [res.spin, ...spins].slice(0, 12);
		spinning = false;
		if (res.spin.line === 'jackpot' || res.times > 0) dispatchEvent(new CustomEvent('gc:refresh'));
	}

	const message = $derived.by(() => {
		if (!result) return null;
		const { spin, times } = result;
		if (spin.line === 'jackpot') return { tone: 'diamond', big: 'Jackpot!', small: tr(`+${coinsLabel(spin.payout)}`, `+${coinsLabel(spin.payout)}`) };
		if (spin.line === 'died') return { tone: 'redstone', big: tr('Du bist gestorben', 'You died'), small: tr('Drei Schädel. Nichts gewonnen.', 'Three skulls. Nothing won.') };
		if (times > 0) return { tone: 'grass', big: `+${coins(spin.payout)}`, small: tr(`${times}× Einsatz`, `${times}× the bet`) };
		return { tone: null, big: tr('Leider nichts', 'Nothing this time'), small: tr('Nochmal?', 'Again?') };
	});

	const pct = (x: number) => `${(x * 100).toLocaleString(locale(), { maximumFractionDigits: 1 })} %`;
</script>

<div class="machine">
	<div class="cabinet box" data-tone="pink" class:jackpot={result?.spin.line === 'jackpot'}>
		<p class="marquee"><PixelIcon name="diamond" size={16} /> Pixel-Slots <PixelIcon name="diamond" size={16} /></p>
		<div class="window" style:--cell="{CELL}px" aria-live="polite" aria-label={tr('Walzen', 'Reels')}>
			{#each strips as strip, i (i)}
				<div class="reel">
					<div
						class="strip"
						class:moving={moving[i]}
						style:transform="translateY(-{offsets[i]}px)"
						style:transition-duration="{moving[i] ? SPIN_MS[i] : 0}ms"
					>
						{#each strip as symbol, j (j)}
							<span class="sym" data-tone={TONES[symbol]} aria-hidden={j !== strip.length - 2}>
								<PixelIcon name={symbol} size={40} />
								<span class="visually-hidden">{NAMES[symbol]?.()}</span>
							</span>
						{/each}
					</div>
				</div>
			{/each}
			<span class="line" aria-hidden="true"></span>
		</div>

		<div class="result" aria-live="polite">
			{#if message}
				<p class="big" data-tone={message.tone}>{message.big}</p>
				<p class="small">{message.small}</p>
			{:else if spinning}
				<p class="big">…</p>
			{:else}
				<p class="small">{tr('Drei gleiche auf der Linie gewinnen.', 'Three of a kind on the line win.')}</p>
			{/if}
		</div>

		<div class="controls">
			<div class="bets" role="radiogroup" aria-label={tr('Einsatz', 'Bet')}>
				{#each table.bets as b (b)}
					<button
						class="bet"
						role="radio"
						aria-checked={bet === b}
						disabled={spinning}
						onclick={() => (bet = b)}
					>
						{b}
					</button>
				{/each}
			</div>
			{#if account.user}
				<button class="btn spin" data-tone="gold" disabled={spinning || tooPoor} onclick={spin}>
					{spinning ? tr('Dreht …', 'Spinning …') : tr(`Drehen · ${bet}`, `Spin · ${bet}`)}
				</button>
			{:else}
				<a class="btn spin" data-tone="gold" href="/account/">{tr('Anmelden zum Spielen', 'Sign in to play')}</a>
			{/if}
		</div>
		{#if account.user}
			<p class="wallet">
				<PixelIcon name="coin" size={16} />
				{tr('Guthaben', 'Balance')}: <strong class="num">{coins(balance)}</strong>
				{#if tooPoor && !spinning}<span class="poor">· {tr('zu wenig für diesen Einsatz', 'not enough for this bet')}</span>{/if}
			</p>
		{/if}
		{#if problem}<p class="problem" role="alert">{problem}</p>{/if}
	</div>

	<div class="side">
		<section class="box flat pays" aria-labelledby="pays-h">
			<h3 id="pays-h" class="eyebrow">{tr('Gewinnplan', 'Paytable')}</h3>
			<ul>
				{#each table.three as row (row.symbol)}
					<li>
						<span class="combo">
							{#each [0, 1, 2] as k (k)}<span class="mini" data-tone={TONES[row.symbol]}><PixelIcon name={row.symbol} size={16} /></span>{/each}
						</span>
						<span class="num times">{row.pays}×</span>
					</li>
				{/each}
				{#each table.pair as row (row.symbol)}
					<li>
						<span class="combo">
							{#each [0, 1] as k (k)}<span class="mini" data-tone={TONES[row.symbol]}><PixelIcon name={row.symbol} size={16} /></span>{/each}
							<span class="mini any">?</span>
						</span>
						<span class="num times">{row.pays}×</span>
					</li>
				{/each}
				<li>
					<span class="combo">
						<span class="mini" data-tone="diamond"><PixelIcon name="diamond" size={16} /></span>
						<span class="mini any">?</span><span class="mini any">?</span>
					</span>
					<span class="num times">{table.diamondFirst}×</span>
				</li>
			</ul>
			<p class="fine">
				{tr(
					`Paare zählen auf den ersten beiden Walzen. Jackpot-Chance 1 zu ${Math.round(1 / table.three[0].chance).toLocaleString(locale())}. Auf lange Sicht zahlt der Automat ${pct(table.rtp)} der Einsätze zurück, in ${pct(table.hitRate)} der Drehungen gewinnst du etwas.`,
					`Pairs count on the first two reels. Jackpot chance 1 in ${Math.round(1 / table.three[0].chance).toLocaleString(locale())}. In the long run the machine pays back ${pct(table.rtp)} of the bets; ${pct(table.hitRate)} of spins win something.`
				)}
			</p>
			<p class="fine">{tr('Nur Spielgeld: Coins kann man weder kaufen noch auszahlen.', 'Play money only: coins can’t be bought or cashed out.')}</p>
		</section>

		{#if account.user}
			<section class="box flat history" aria-labelledby="hist-h">
				<h3 id="hist-h" class="eyebrow">{tr('Letzte Drehungen', 'Recent spins')}</h3>
				{#if spins.length}
					<ol>
						{#each spins as s (s.id)}
							<li class:won={s.payout > 0}>
								<span class="combo">
									{#each s.reels as symbol, k (k)}<span class="mini" data-tone={TONES[symbol]}><PixelIcon name={symbol} size={16} /></span>{/each}
								</span>
								<span class="num delta">{s.payout ? `+${coins(s.payout - s.bet)}` : `−${coins(s.bet)}`}</span>
								<span class="when">{ago(s.at)}</span>
							</li>
						{/each}
					</ol>
				{:else}
					<p class="fine">{tr('Noch keine Drehung.', 'No spins yet.')}</p>
				{/if}
			</section>
		{/if}
	</div>
</div>

<style>
	.machine {
		display: grid;
		grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
		gap: 24px;
		align-items: start;
	}

	@media (max-width: 900px) {
		.machine {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.cabinet {
		display: grid;
		justify-items: center;
		gap: 16px;
		text-align: center;
	}

	.cabinet.jackpot {
		animation: flash 0.5s steps(2) 6;
	}

	@keyframes flash {
		50% {
			background: var(--gold);
		}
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

	.window {
		position: relative;
		display: grid;
		grid-template-columns: repeat(3, var(--cell));
		gap: 10px;
		padding: 12px;
		background: var(--night);
		box-shadow: var(--outline), inset 0 0 0 4px rgb(0 0 0 / 0.25);
	}

	.reel {
		height: calc(var(--cell) * 3);
		overflow: hidden;
		background: var(--white);
		box-shadow: var(--outline-thin);
	}

	.strip {
		display: grid;
		transition-property: transform;
		transition-timing-function: cubic-bezier(0.2, 0.6, 0.25, 1.04);
		will-change: transform;
	}

	.sym {
		display: grid;
		place-items: center;
		height: var(--cell);
		color: var(--tone);
		filter: drop-shadow(2px 2px 0 color-mix(in srgb, var(--tone) 40%, #000));
	}

	.sym[data-tone='dirt'] {
		color: var(--ink);
		filter: none;
	}

	.moving .sym {
		filter: blur(1px);
	}

	/* the winning line across the middle row */
	.line {
		position: absolute;
		inset: calc(12px + var(--cell)) 4px auto;
		height: var(--cell);
		box-shadow:
			0 -3px 0 var(--gold),
			0 3px 0 var(--gold);
		pointer-events: none;
	}

	.result {
		min-height: 56px;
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
		margin: 6px 0 0;
		font-weight: 700;
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 12px;
	}

	.bets {
		display: flex;
		gap: 2px;
		padding: 4px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.bet {
		min-width: 44px;
		min-height: 40px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.bet[aria-checked='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.bet:disabled {
		cursor: default;
	}

	.spin:disabled {
		opacity: 0.6;
		cursor: default;
		transform: none;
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

	.side {
		display: grid;
		gap: 16px;
	}

	.side ul,
	.side ol {
		display: grid;
		gap: 4px;
		margin: 10px 0;
		padding: 0;
		list-style: none;
	}

	.side li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}

	.combo {
		display: flex;
		gap: 2px;
	}

	.mini {
		display: grid;
		place-items: center;
		width: 26px;
		height: 26px;
		background: var(--paper-2);
		color: var(--tone);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.mini[data-tone='dirt'] {
		color: var(--ink);
	}

	.mini.any {
		color: var(--ink-soft);
		font-weight: 800;
	}

	.times {
		font-weight: 800;
	}

	.fine {
		margin: 8px 0 0;
		color: var(--ink-soft);
		font-size: 0.82rem;
	}

	.history li {
		padding: 2px 4px;
	}

	.history li.won {
		background: color-mix(in srgb, var(--grass) 22%, transparent);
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

	@media (prefers-reduced-motion: reduce) {
		.cabinet.jackpot {
			animation: none;
		}
	}
</style>
