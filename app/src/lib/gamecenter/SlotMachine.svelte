<script lang="ts">
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { locale, tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { Beeper, unlockAudio } from '$lib/games/beep';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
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
	const HISTORY = 8; // spins in the list, which keeps this height from the start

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

	// pixel sounds from Web Audio (games/beep.ts); muting is remembered (slots:muted)
	const beeper = new Beeper('slots:muted');
	let soundOn = $state(!beeper.muted);
	function toggleSound() {
		beeper.setMuted(soundOn);
		soundOn = !beeper.muted;
		if (soundOn) {
			unlockAudio();
			beeper.tone(880, 0.08);
		}
	}

	/** lever and coin, then a tick for every symbol passing, a thud as each reel stops */
	function spinSounds() {
		beeper.tone(220, 0.06, 0, 'square', 0.05);
		beeper.tone(1320, 0.05, 0.05, 'square', 0.04);
		beeper.tone(1760, 0.08, 0.1, 'square', 0.04);
		const end = SPIN_MS[2] / 1000;
		for (let t = 0.12, gap = 0.05; t < end - 0.05; t += gap, gap *= 1.035) {
			const left = SPIN_MS.filter((ms) => ms / 1000 > t).length;
			if (left) beeper.tone(300 + left * 90, 0.02, t, 'square', 0.025);
		}
		SPIN_MS.forEach((ms, i) => beeper.tone(140 - i * 15, 0.12, ms / 1000, 'square', 0.07));
	}

	/** what the line paid: a short arpeggio, a fanfare, the jackpot, or a fall for three skulls */
	function resultSounds(line: string | null, times: number) {
		const notes = (list: number[], step: number, len = 0.12, type: OscillatorType = 'square') =>
			list.forEach((f, i) => beeper.tone(f, len, i * step, type, 0.05));
		if (line === 'jackpot') {
			notes([523, 659, 784, 1047, 784, 1047, 1319, 1568], 0.11, 0.14);
			notes([1047, 1319, 1568, 2093], 0.09, 0.3, 'triangle');
		} else if (line === 'died') {
			notes([392, 330, 262, 196, 131], 0.16, 0.22, 'sawtooth');
		} else if (line === 'three') {
			notes([523, 659, 784, 1047, 1319], 0.08, 0.14);
		} else if (times > 0) {
			notes(times > 1 ? [659, 784, 1047] : [659, 880], 0.08);
		} else {
			beeper.tone(196, 0.1, 0, 'triangle', 0.04);
		}
	}

	// Space spins while the machine is on screen (and nothing else that takes Space has the focus)
	let cabinet = $state<HTMLElement>();
	let inView = $state(false);
	$effect(() => {
		if (!cabinet) return;
		const observer = new IntersectionObserver(([entry]) => (inView = entry.isIntersecting), { threshold: 0.4 });
		observer.observe(cabinet);
		return () => observer.disconnect();
	});

	function onKeydown(event: KeyboardEvent) {
		if (event.key !== ' ' || event.ctrlKey || event.metaKey || event.altKey || !inView || !account.user) return;
		const target = event.target as HTMLElement | null;
		if (target?.closest('input, textarea, select, [contenteditable], a')) return;
		// a focused button handles Space itself; the spin button must not spin twice
		if (target?.closest('button') && !target.closest('.spin')) return;
		event.preventDefault(); // no scrolling, also while the reels turn
		if (event.repeat) return;
		if (autoLeft) return stopAuto(tr('Angehalten.', 'Stopped.'));
		if (target?.closest('.spin')) return;
		spin();
	}

	const balance = $derived(gc.balance);
	const tooPoor = $derived(gc.ready && balance < bet);

	const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

	type SpinAnswer = { spin: Spin; times: number; balance: number };

	/** One spin; its answer, or null if it didn't happen (busy, too poor, an error). */
	async function spin(): Promise<SpinAnswer | null> {
		if (spinning || !account.user || tooPoor) return null;
		unlockAudio();
		problem = null;
		result = null;
		spinning = true;
		// the answer decides where the reels stop; they start with it
		const request = api<SpinAnswer>('gc/slots/spin', { bet });
		// the bet leaves the balance right away, like a real coin slot
		setBalance(Math.max(0, gc.balance - bet));
		let res: Awaited<typeof request>;
		try {
			res = await request;
		} catch (err) {
			problem = errorText(err);
			spinning = false;
			setBalance(gc.balance + bet);
			return null;
		}
		const final = res.spin.reels;
		if (reduced) {
			strips = final.map((s) => [randomSymbol(), s, randomSymbol()]);
		} else {
			strips = strips.map((strip, i) => [strip[0], strip[1], strip[2], ...Array.from({ length: FILL + i * 4 }, randomSymbol), randomSymbol(), final[i], randomSymbol()]);
			offsets = [0, 0, 0];
			await sleep(20);
			spinSounds();
			moving = [true, true, true];
			offsets = strips.map((strip) => (strip.length - 3) * CELL);
			await sleep(SPIN_MS[2] + 80);
			// settle: the strip becomes just what is visible, back at the top without moving
			moving = [false, false, false];
			strips = strips.map((strip) => strip.slice(-3));
			offsets = [0, 0, 0];
		}
		result = { spin: res.spin, times: res.times };
		resultSounds(res.spin.line, res.times);
		setBalance(res.balance);
		spins = [res.spin, ...spins].slice(0, HISTORY);
		spinning = false;
		if (res.spin.line === 'jackpot' || res.times > 0) dispatchEvent(new CustomEvent('gc:refresh'));
		return res;
	}

	// ----- autospin: spin after spin until the count runs out, a stop, or a reason to stop -----
	const AUTO_COUNTS = [10, 25, 50, 100];
	const BIG = 20; // "stop on a big win": from this many times the bet (and the jackpot)
	let autoCount = $state(25);
	let autoLeft = $state(0); // > 0 while it runs
	let stopOnBig = $state(true);
	let autoNote = $state<string | null>(null);

	function stopAuto(note: string | null = null) {
		autoLeft = 0;
		autoNote = note;
	}

	async function autoSpin() {
		if (autoLeft || spinning || !account.user) return;
		if (tooPoor) return stopAuto(tr('Zu wenig Coins für diesen Einsatz.', 'Not enough coins for this bet.'));
		unlockAudio();
		autoNote = null;
		autoLeft = autoCount;
		while (autoLeft > 0) {
			if (document.hidden) return stopAuto(tr('Angehalten: der Tab war im Hintergrund.', 'Stopped: the tab went to the background.'));
			if (tooPoor) return stopAuto(tr('Angehalten: zu wenig Coins für den Einsatz.', 'Stopped: not enough coins for the bet.'));
			const started = performance.now();
			const res = await spin();
			if (!autoLeft) return; // stopped while the reels turned
			if (!res) return stopAuto(tr('Angehalten.', 'Stopped.'));
			autoLeft--;
			if (stopOnBig && (res.spin.line === 'jackpot' || res.times >= BIG)) {
				return stopAuto(tr('Angehalten: großer Gewinn!', 'Stopped: big win!'));
			}
			if (!autoLeft) return stopAuto(tr(`${autoCount} Drehungen fertig.`, `${autoCount} spins done.`));
			// a moment to see the result (longer after a win); never faster than the server allows
			await sleep(Math.max(res.times > 0 ? 900 : 350, table.gapMs - (performance.now() - started)));
		}
	}

	// leaving the page ends it
	$effect(() => () => {
		autoLeft = 0;
	});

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

<svelte:window onkeydown={onKeydown} />

<div class="machine">
	<div class="cabinet box" data-tone="pink" class:jackpot={result?.spin.line === 'jackpot'} bind:this={cabinet}>
		<div class="top">
			<p class="marquee"><PixelIcon name="diamond" size={16} /> Pixel-Bandit <PixelIcon name="diamond" size={16} /></p>
			<span class="sound"><MediaToggle kind="sound" on={soundOn} onclick={toggleSound} /></span>
		</div>
		<div class="window" style:--cell="{CELL}px" role="group" aria-label={tr('Walzen', 'Reels')}>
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
				{#if account.user}<p class="key">{tr('Leertaste: drehen', 'Space: spin')}</p>{/if}
			{/if}
		</div>

		<div class="controls">
			<div class="bets" role="radiogroup" aria-label={tr('Einsatz', 'Bet')}>
				{#each table.bets as b (b)}
					<button
						class="bet"
						role="radio"
						aria-checked={bet === b}
						aria-disabled={spinning || autoLeft > 0}
						onclick={() => !spinning && !autoLeft && (bet = b)}
					>
						{b}
					</button>
				{/each}
			</div>
			{#if account.user}
				<!-- aria-disabled, not disabled: the button keeps the focus, so Space spins again instead of scrolling the page -->
				<button class="btn spin" data-tone="gold" aria-disabled={spinning || tooPoor || autoLeft > 0} onclick={() => !autoLeft && spin()}>
					{spinning ? tr('Dreht …', 'Spinning …') : tr(`Drehen · ${bet}`, `Spin · ${bet}`)}
				</button>
			{:else}
				<a class="btn spin" data-tone="gold" href="/account/">{tr('Anmelden zum Spielen', 'Sign in to play')}</a>
			{/if}
		</div>
		{#if account.user}
			<div class="auto">
				{#if autoLeft}
					<button class="btn small stop" data-tone="redstone" onclick={() => stopAuto(tr('Angehalten.', 'Stopped.'))}>
						{tr(`Stopp · noch ${autoLeft}`, `Stop · ${autoLeft} left`)}
					</button>
				{:else}
					<div class="counts" role="radiogroup" aria-label={tr('Autospin: Anzahl', 'Autospin: count')}>
						{#each AUTO_COUNTS as n (n)}
							<button class="count" role="radio" aria-checked={autoCount === n} onclick={() => (autoCount = n)}>{n}×</button>
						{/each}
					</div>
					<button class="btn small" data-tone="lava" aria-disabled={spinning || tooPoor} onclick={autoSpin}>Auto</button>
				{/if}
				<label class="check">
					<input type="checkbox" bind:checked={stopOnBig} />
					<span>{tr(`Bei großem Gewinn stoppen (ab ${BIG}×)`, `Stop on a big win (${BIG}× or more)`)}</span>
				</label>
				{#if autoNote}<p class="auto-note" role="status">{autoNote}</p>{/if}
			</div>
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
				<ol>
					{#each spins.slice(0, HISTORY) as s (s.id)}
						<li class:won={s.payout > 0}>
							<span class="combo">
								{#each s.reels as symbol, k (k)}<span class="mini" data-tone={TONES[symbol]}><PixelIcon name={symbol} size={16} /></span>{/each}
							</span>
							<span class="num delta">{s.payout ? `+${coins(s.payout - s.bet)}` : `−${coins(s.bet)}`}</span>
							<span class="when">{ago(s.at)}</span>
						</li>
					{:else}
						<li class="fine">{tr('Noch keine Drehung.', 'No spins yet.')}</li>
					{/each}
				</ol>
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
	}

	/* a layer of its own only while it moves: at rest the pixel icons stay sharp */
	.strip.moving {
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

	/* always the same height, so nothing below moves when a result appears */
	.result {
		display: grid;
		align-content: center;
		justify-items: center;
		height: 84px;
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

	.small:not(.btn) {
		margin: 6px 0 0;
		font-weight: 700;
	}

	.key {
		margin: 6px 0 0;
		font-size: 0.8rem;
		font-weight: 700;
		opacity: 0.75;
	}

	/* touch screens have no Space */
	@media (hover: none) {
		.key {
			display: none;
		}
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

	.spin[aria-disabled='true'] {
		opacity: 0.6;
		cursor: default;
		transform: none;
	}

	.bet[aria-disabled='true'] {
		cursor: default;
	}

	.top {
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 100%;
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

	.auto {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 8px 12px;
		font-size: 0.88rem;
		font-weight: 700;
	}

	.counts {
		display: flex;
		gap: 2px;
		padding: 3px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.count {
		min-width: 40px;
		min-height: 32px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.count[aria-checked='true'] {
		background: var(--lava);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.auto .btn {
		margin-block: 0;
	}

	.auto .btn[aria-disabled='true'] {
		opacity: 0.6;
		cursor: default;
		transform: none;
	}

	.auto-note {
		flex-basis: 100%;
		margin: 0;
		text-align: center;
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

	/* room for every row from the first spin on: the page below never moves */
	.history ol {
		align-content: start;
		height: calc(8 * 34px);
		overflow: hidden;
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
