<script lang="ts">
	import { untrack } from 'svelte';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { Beeper, unlockAudio } from '$lib/games/beep';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import Avatar from '../Avatar.svelte';
	import Chip from '../Chip.svelte';
	import { gc, holdNews, setBalance } from '../store.svelte';
	import { coins } from '../texts';
	import type { RlRules, RlState } from '../types';
	import type { RouletteConnection } from './connection.svelte';
	import RouletteBoard from './RouletteBoard.svelte';
	import RouletteWheel from './RouletteWheel.svelte';
	import { colorOf, SEAT_TONES, spotLabel } from './spots';

	/**
	 * A Pixel-Roulette table: the wheel and the board on the felt, the chip tray in the rail, the
	 * bar with "Drehen" (alone) or "Fertig" (with others) and the countdown, and the table's
	 * standing. The bets are sent as a whole after every change; the server checks them, draws the
	 * number and pays (rouletteroutes.py), the wheel only plays the ball back.
	 */
	let { conn, rules }: { conn: RouletteConnection; rules: RlRules } = $props();

	const st = $derived(conn.state);
	const me = $derived(st ? st.seats[st.you] : null);
	const solo = $derived((st?.seats.length ?? 1) === 1);
	const betting = $derived(st?.phase === 'betting');

	// ----- the own bets: changed here, sent to the server a moment later -----
	let bets = $state<Record<string, number>>({});
	let undo = $state<{ spot: string; amount: number }[]>([]);
	let dirty = false;
	let sendTimer: ReturnType<typeof setTimeout> | undefined;
	let chip = $state(untrack(() => rules.chips[0]));
	let problem = $state<string | null>(null);

	const total = $derived(Object.values(bets).reduce((a, b) => a + b, 0));
	const anyBets = $derived(total > 0 || (st?.seats.some((s) => s.total > 0) ?? false));

	function sendBets() {
		clearTimeout(sendTimer);
		if (!st || !dirty) return;
		dirty = false;
		conn.send({ type: 'bets', round: st.round, bets });
	}

	function change(next: Record<string, number>) {
		bets = next;
		dirty = true;
		clearTimeout(sendTimer);
		sendTimer = setTimeout(sendBets, 150);
	}

	function add(spot: string) {
		if (!st || !betting || me?.ready) return;
		problem = null;
		if (total + chip > rules.max) return void (problem = tr(`Höchstens ${coins(rules.max)} Coins pro Runde.`, `At most ${coins(rules.max)} coins a round.`));
		if (total + chip > st.balance) return void (problem = tr('Dafür reichen deine Coins nicht.', 'You don’t have enough coins for that.'));
		unlockAudio();
		chipSound();
		undo = [...undo, { spot, amount: chip }];
		change({ ...bets, [spot]: (bets[spot] ?? 0) + chip });
	}

	function remove(spot: string) {
		if (!betting || !bets[spot] || me?.ready) return;
		const amount = Math.min(bets[spot], chip);
		const next = { ...bets, [spot]: bets[spot] - amount };
		if (!next[spot]) delete next[spot];
		chipSound();
		change(next);
	}

	function takeBack() {
		const last = undo.at(-1);
		if (!last || !betting) return;
		undo = undo.slice(0, -1);
		const next = { ...bets, [last.spot]: (bets[last.spot] ?? 0) - last.amount };
		if (next[last.spot] <= 0) delete next[last.spot];
		chipSound();
		change(next);
	}

	function clearAll() {
		if (!betting || !total) return;
		undo = [];
		change({});
	}

	function scaled(source: Record<string, number>, factor: number): Record<string, number> | null {
		const next = Object.fromEntries(Object.entries(source).map(([s, a]) => [s, a * factor]));
		const sum = Object.values(next).reduce((a, b) => a + b, 0);
		if (sum > rules.max) return void (problem = tr(`Höchstens ${coins(rules.max)} Coins pro Runde.`, `At most ${coins(rules.max)} coins a round.`)), null;
		if (st && sum > st.balance) return void (problem = tr('Dafür reichen deine Coins nicht.', 'You don’t have enough coins for that.')), null;
		return next;
	}

	function repeat() {
		if (!st || !betting) return;
		const next = scaled(st.lastBets, 1);
		if (!next) return;
		undo = Object.entries(next).map(([spot, amount]) => ({ spot, amount }));
		chipSound();
		change(next);
	}

	function double() {
		if (!betting || !total) return;
		const next = scaled(bets, 2);
		if (!next) return;
		undo = [...undo, ...Object.entries(bets).map(([spot, amount]) => ({ spot, amount }))];
		chipSound();
		change(next);
	}

	function ready() {
		if (!st || !betting) return;
		unlockAudio();
		sendBets();
		conn.send({ type: 'ready', round: st.round, ready: !me?.ready });
	}

	// ----- the server's state: the bets follow it unless something is on its way -----
	let spin = $state<{ key: number; number: number; ms: number } | null>(null);
	let rolling = $state(false);
	let landed = $state(true);

	function refused() {
		dirty = false;
		if (me) bets = { ...me.bets };
	}

	function onState(s: RlState, prev: RlState | null) {
		const mine = s.seats[s.you];
		if (!prev || s.round !== prev.round) {
			bets = { ...mine.bets };
			undo = [];
			dirty = false;
		} else if (!dirty) {
			bets = { ...mine.bets };
		}
		if (s.phase === 'spin' && s.number !== null && (!prev || prev.phase !== 'spin' || prev.round !== s.round)) {
			// the ball rolls only for those who saw the bets; who comes in later sees the result
			const watched = prev !== null && prev.round === s.round;
			const won = mine.last && mine.last.round === s.round ? mine.last.payout : 0;
			landed = false;
			holdNews(true);
			setBalance(s.balance - won);
			spin = { key: s.round, number: s.number, ms: watched ? Math.max(0, s.spinMs - 400) : 0 };
		} else if (landed) {
			setBalance(s.balance);
		}
	}

	// this table listens to its connection; the state that came before it mounted counts as new
	$effect(() => {
		const c = conn;
		c.onRefused = refused;
		c.onState = onState;
		const s = untrack(() => c.state);
		if (s) untrack(() => onState(s, null));
	});

	// leaving the page mid-roll: the store polls again
	$effect(() => () => holdNews(false));

	function onlanded() {
		landed = true;
		holdNews(false);
		if (st) setBalance(st.balance);
		const mine = me?.last;
		if (mine && st && mine.round === st.round && !mine.skipped) {
			resultSound(mine.payout - mine.staked);
		} else {
			beeper.tone(330, 0.08, 0, 'triangle', 0.04);
		}
		dispatchEvent(new CustomEvent('gc:refresh'));
	}

	// what this seat got from the round just played (once the ball lies)
	const outcome = $derived.by(() => {
		if (!st || !me || st.phase !== 'spin' || !landed) return null;
		const last = me.last && me.last.round === st.round ? me.last : null;
		if (!last) return { tone: 'sky', text: tr('Du hast diese Runde zugeschaut.', 'You watched this round.'), net: null };
		if (last.skipped) return { tone: 'redstone', text: tr('Deine Chips zählten nicht: zu wenig Coins.', 'Your chips didn’t count: not enough coins.'), net: null };
		const net = last.payout - last.staked;
		const spots = Object.keys(last.wins).map(spotLabel).join(', ');
		if (net > 0) return { tone: 'grass', text: tr(`Gewonnen mit ${spots}`, `Won with ${spots}`), net };
		if (net === 0) return { tone: 'sky', text: tr(`Plus minus null (${spots})`, `Break even (${spots})`), net };
		return { tone: 'redstone', text: last.payout ? tr(`Teilweise zurück: ${spots}`, `Some back: ${spots}`) : tr('Diesmal nichts.', 'Nothing this time.'), net };
	});

	// ----- the countdown -----
	let now = $state(performance.now());
	$effect(() => {
		const timer = setInterval(() => (now = performance.now()), 250);
		return () => clearInterval(timer);
	});
	const left = $derived(st?.left != null ? Math.max(0, Math.ceil((st.left - (now - conn.at)) / 1000)) : null);

	// ----- sounds (roulette:muted) -----
	const beeper = new Beeper('roulette:muted');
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
	let lastTick = 0;
	function onTick(speed: number) {
		const t = performance.now();
		if (t - lastTick < 45) return;
		lastTick = t;
		beeper.tone(700 + speed * 500, 0.015, 0, 'square', 0.012 + speed * 0.02);
	}
	function resultSound(net: number) {
		const notes = (list: number[], step: number, len = 0.12) => list.forEach((f, i) => beeper.tone(f, len, i * step, 'square', 0.05));
		beeper.tone(160, 0.08, 0, 'square', 0.06);
		if (net > 0) notes([523, 659, 784, 1047], 0.09);
		else if (net < 0) notes([330, 262], 0.14, 0.16);
	}

	// ----- keys: Space spins (alone) or says "Fertig", Backspace takes the last chip back -----
	let wrap = $state<HTMLElement>();
	function onKeydown(event: KeyboardEvent) {
		if (event.ctrlKey || event.metaKey || event.altKey || event.repeat || !wrap) return;
		const target = event.target as HTMLElement | null;
		if (target?.closest('input, textarea, select, [contenteditable]')) return;
		const box = wrap.getBoundingClientRect();
		if (box.bottom < 0 || box.top > innerHeight) return;
		if (event.key === ' ' && !target?.closest('button, a')) {
			event.preventDefault();
			if (anyBets) ready();
		} else if (event.key === 'Backspace') {
			event.preventDefault();
			takeBack();
		}
	}

	const others = $derived(
		st ? st.seats.map((s, i) => ({ tone: SEAT_TONES[i % SEAT_TONES.length], name: s.name, bets: s.bets })).filter((_, i) => i !== st!.you) : []
	);
	// while the ball rolls the standing still shows the state before it (no spoiler)
	const standing = $derived(
		st
			? st.seats
					.map((s, i) => {
						const fresh = st!.phase === 'spin' && !landed && s.last && s.last.round === st!.round;
						return { ...s, i, tone: SEAT_TONES[i % SEAT_TONES.length], net: fresh ? s.net - (s.last!.payout - s.last!.staked) : s.net };
					})
					.sort((a, b) => b.net - a.net)
			: []
	);
	const result = $derived(st && st.phase === 'spin' && landed ? st.number : null);
	const wins = $derived(st && me?.last && me.last.round === st.round && landed && st.phase === 'spin' ? me.last.wins : {});
	const COLOR_NAME = { green: () => tr('Null', 'Zero'), red: () => tr('Rot', 'Red'), black: () => tr('Schwarz', 'Black') };

	function kick(name: string) {
		conn.send({ type: 'kick', name });
	}
</script>

<svelte:window onkeydown={onKeydown} />

{#if st && me}
	<div class="rl" bind:this={wrap}>
		<div class="rail">
			<div class="felt">
				<div class="wheel-side">
					<RouletteWheel wheel={rules.wheel} number={st.number} {spin} bind:rolling {onlanded} ontick={onTick} />
					<div class="history" aria-label={tr('Letzte Zahlen', 'Last numbers')}>
						{#each st.history.slice(rolling ? 1 : 0, rolling ? 11 : 10) as n, i (i)}
							<span class="hist" data-color={colorOf(n)}>{n}</span>
						{:else}
							<span class="hist-empty">{tr('Noch keine Zahl', 'No number yet')}</span>
						{/each}
					</div>
				</div>

				<div class="board-side">
					<!-- what is happening: the call, the countdown, the result -->
					<div class="call" aria-live="polite">
						{#if st.phase === 'spin' && !landed}
							<p class="call-big">{tr('Nichts geht mehr', 'No more bets')}</p>
						{:else if outcome && st.number !== null}
							<div class="banner" data-tone={outcome.tone}>
								<span class="b-num" data-color={colorOf(st.number)}>{st.number}</span>
								<span class="b-text">
									<strong class="b-net">{outcome.net === null ? COLOR_NAME[colorOf(st.number)]() : outcome.net > 0 ? `+${coins(outcome.net)}` : outcome.net < 0 ? `−${coins(-outcome.net)}` : '±0'}</strong>
									<span>{outcome.text}</span>
								</span>
							</div>
						{:else if left !== null}
							<p class="call-big">{tr(`Die Kugel rollt in ${left} s`, `The ball rolls in ${left} s`)}</p>
						{:else}
							<p class="call-big">{solo ? tr('Setz deine Chips', 'Place your chips') : tr('Setzt eure Chips', 'Place your chips')}</p>
						{/if}
					</div>
					<RouletteBoard
						{bets}
						{others}
						chips={rules.chips}
						{result}
						{wins}
						disabled={!betting || me.ready}
						onadd={add}
						onremove={remove}
					/>
				</div>
			</div>

			<!-- the chip tray: pick the chip a click lays down -->
			<div class="tray" role="radiogroup" aria-label={tr('Chip wählen', 'Choose a chip')}>
				{#each rules.chips as value (value)}
					<button
						type="button"
						class="tray-chip"
						role="radio"
						aria-checked={chip === value}
						aria-label={tr(`Chip ${coins(value)}`, `Chip ${coins(value)}`)}
						onclick={() => {
							chip = value;
							chipSound();
						}}
					>
						<Chip {value} />
					</button>
				{/each}
			</div>
		</div>

		<div class="bar">
			<div class="wallet">
				<span class="w-line"><PixelIcon name="coin" size={16} />{tr('Guthaben', 'Balance')} <strong class="num">{coins(gc.ready ? gc.balance : st.balance)}</strong></span>
				<span class="w-line soft">{tr('Einsatz', 'Bet')} <strong class="num">{coins(total)}</strong></span>
			</div>
			<div class="buttons">
				<button class="btn small" aria-disabled={!betting || !undo.length || me.ready} onclick={takeBack}>{tr('Zurück', 'Undo')}</button>
				<button class="btn small" aria-disabled={!betting || !total || me.ready} onclick={clearAll}>{tr('Leeren', 'Clear')}</button>
				<button class="btn small" aria-disabled={!betting || !Object.keys(st.lastBets).length || me.ready} onclick={repeat}>{tr('Wiederholen', 'Repeat')}</button>
				<button class="btn small" aria-disabled={!betting || !total || me.ready} onclick={double}>×2</button>
				{#if solo}
					<button class="btn go" data-tone="gold" aria-disabled={!betting || !total} onclick={ready}>
						{st.phase === 'spin' ? tr('Rollt …', 'Rolling …') : tr(`Drehen · ${coins(total)}`, `Spin · ${coins(total)}`)}
					</button>
				{:else}
					<button class="btn go" data-tone={me.ready ? 'grass' : 'gold'} aria-disabled={!betting || !anyBets} onclick={ready}>
						{me.ready ? tr('Fertig ✓', 'Ready ✓') : tr('Fertig', 'Ready')}
					</button>
				{/if}
			</div>
			<div class="tools"><MediaToggle kind="sound" on={soundOn} onclick={toggleSound} /></div>
			<p class="note" role={problem ? 'alert' : 'status'}>
				{#if problem}
					<strong>{problem}</strong>
				{:else if betting && !total}
					{tr('Wähl unten einen Chip und klick aufs Feld. Rechtsklick nimmt einen Chip zurück.', 'Pick a chip below and click the board. A right click takes a chip back.')}
				{:else if betting && !solo}
					{me.ready ? tr('Warte auf die anderen oder den Countdown.', 'Waiting for the others or the countdown.') : tr('„Fertig“, wenn deine Chips liegen. Wenn alle fertig sind, rollt die Kugel sofort.', '“Ready” once your chips lie. When everyone is ready the ball rolls at once.')}
				{:else}&nbsp;{/if}
			</p>
		</div>

		<p class="keys">
			<span class="keys-h">{tr('Tastatur', 'Keyboard')}</span>
			<span><kbd>{tr('Leertaste', 'Space')}</kbd> {solo ? tr('Drehen', 'Spin') : tr('Fertig', 'Ready')}</span>
			<span><kbd>←</kbd> {tr('(Rücktaste) letzten Chip zurück', '(Backspace) take the last chip back')}</span>
			<span>{tr('Rechtsklick auf ein Feld: Chip zurück', 'Right click on a spot: chip back')}</span>
		</p>

		<!-- the table's standing: profit since sitting down -->
		<section class="box flat standing" aria-labelledby="rl-standing-h">
			<h3 id="rl-standing-h" class="part-h">
				<PixelIcon name="trophy" size={16} />{tr('Tischwertung', 'Table standing')}
				<span class="soft-h">{tr(`${st.seats.length} von ${st.max} Plätzen`, `${st.seats.length} of ${st.max} seats`)}</span>
			</h3>
			<ol>
				{#each standing as s, rank (s.name)}
					<li class:me={s.i === st.you} class:off={!s.connected}>
						<span class="rank num">{rank + 1}</span>
						<span class="who">
							<span class="tone" data-tone={s.tone}></span>
							<Avatar name={s.name} size={32} />
							<span class="name">
								<strong>{s.name}</strong>
								<span class="tags">
									{#if s.i === st.you}<span>{tr('du', 'you')}</span>{/if}
									{#if s.host}<span>Host</span>{/if}
									{#if !s.connected}<span>{tr('offline', 'offline')}</span>{/if}
									{#if st.phase === 'betting' && s.ready}<span class="ready">{tr('fertig', 'ready')}</span>{/if}
								</span>
							</span>
						</span>
						<span class="now">
							{#if st.phase === 'betting'}
								{s.total ? tr(`setzt ${coins(s.total)}`, `bets ${coins(s.total)}`) : '–'}
							{:else if s.last && s.last.round === st.round && landed}
								{s.last.payout - s.last.staked >= 0 ? '+' : '−'}{coins(Math.abs(s.last.payout - s.last.staked))}
							{:else}
								–
							{/if}
						</span>
						<span class="net num" class:plus={s.net > 0} class:minus={s.net < 0}>{s.net > 0 ? '+' : s.net < 0 ? '−' : '±'}{coins(Math.abs(s.net))}</span>
						{#if st.host && s.i !== st.you}
							<button class="kick" aria-label={tr(`${s.name} vom Tisch nehmen`, `Remove ${s.name} from the table`)} onclick={() => kick(s.name)}><PixelIcon name="cross" size={16} /></button>
						{/if}
					</li>
				{/each}
			</ol>
			{#if solo}
				<p class="fine">{tr('Du spielst allein gegen die Bank. Schick anderen den Code oder Link, dann setzen alle auf dieselbe Kugel und ihr spielt um die Tischwertung.', 'You play alone against the bank. Send others the code or link: then everyone bets on the same ball and you play for the table standing.')}</p>
			{:else}
				<p class="fine">{tr(`Jeder spielt gegen die Bank. Die Wertung zählt, was jeder seit dem Hinsetzen gewonnen oder verloren hat.`, 'Everyone plays against the bank. The standing counts what each player won or lost since sitting down.')}</p>
			{/if}
		</section>
	</div>
{/if}

<style>
	.rl {
		display: grid;
		gap: 0;
		width: min(100%, 1160px);
		margin-inline: auto;
	}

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
		display: grid;
		grid-template-columns: auto minmax(0, 1fr);
		align-items: start;
		gap: 22px;
		padding: 20px;
		background:
			radial-gradient(ellipse at 30% 40%, rgb(255 255 255 / 0.08), transparent 60%),
			linear-gradient(90deg, rgb(255 255 255 / 0.03) 2px, transparent 0) 0 0 / 12px 12px,
			linear-gradient(rgb(255 255 255 / 0.03) 2px, transparent 0) 0 0 / 12px 12px,
			#17643f;
		color: #fff6e0;
		box-shadow:
			0 0 0 3px var(--wood-dark),
			inset 0 0 0 3px rgb(0 0 0 / 0.25),
			inset 0 10px 24px rgb(0 0 0 / 0.25);
	}

	.wheel-side {
		display: grid;
		justify-items: center;
		gap: 14px;
	}

	.history {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 4px;
		max-width: 300px;
		min-height: 30px;
	}

	.hist {
		display: grid;
		place-items: center;
		min-width: 30px;
		height: 28px;
		background: #1d1a17;
		box-shadow: 0 0 0 2px #16120f;
		margin: 2px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	.hist[data-color='red'] {
		background: #c92f27;
	}

	.hist[data-color='green'] {
		background: #17803d;
	}

	.hist:first-child {
		box-shadow:
			0 0 0 2px #16120f,
			0 0 0 4px var(--gold);
	}

	.hist-empty {
		color: rgb(255 246 224 / 0.7);
		font-size: 0.85rem;
		font-weight: 700;
	}

	.board-side {
		display: grid;
		gap: 14px;
		min-width: 0;
	}

	/* the call above the board, always the same height */
	.call {
		display: grid;
		place-items: center;
		min-height: 76px;
	}

	.call-big {
		margin: 0;
		color: var(--gold);
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-align: center;
		text-transform: uppercase;
	}

	.banner {
		display: flex;
		align-items: center;
		gap: 14px;
		padding: 8px 16px 8px 8px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow:
			var(--bevel),
			0 0 0 3px #16120f,
			6px 6px 0 0 rgb(0 0 0 / 0.35);
		animation: rise var(--fast) var(--ease) both;
	}

	.b-num {
		display: grid;
		place-items: center;
		min-width: 56px;
		height: 56px;
		background: #1d1a17;
		color: #fff6e0;
		box-shadow: 0 0 0 3px #16120f;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
	}

	.b-num[data-color='red'] {
		background: #c92f27;
	}

	.b-num[data-color='green'] {
		background: #17803d;
	}

	.b-text {
		display: grid;
		gap: 2px;
		font-weight: 700;
	}

	.b-net {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		font-weight: 400;
		line-height: 28px;
	}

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

	/* the chosen chip lifts and gets a gold ring */
	.tray-chip[aria-checked='true'] {
		transform: translateY(-6px);
		filter: drop-shadow(0 0 0 var(--gold)) drop-shadow(0 3px 0 var(--gold)) drop-shadow(0 -3px 0 var(--gold)) drop-shadow(3px 0 0 var(--gold))
			drop-shadow(-3px 0 0 var(--gold)) drop-shadow(0 6px 0 rgb(0 0 0 / 0.4));
	}

	@media (hover: hover) {
		.tray-chip:not([aria-checked='true']):hover {
			transform: translateY(-3px);
		}
	}

	.tray-chip:focus-visible {
		outline: 3px solid var(--gold);
		outline-offset: 4px;
	}

	.bar {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto minmax(0, auto);
		grid-template-areas:
			'wallet buttons tools'
			'note note note';
		align-items: center;
		gap: 8px 16px;
		padding: 10px 14px 8px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		margin: 0 calc(var(--px) * 2) calc(var(--px) * 2) 0;
	}

	.wallet {
		grid-area: wallet;
		display: flex;
		flex-wrap: wrap;
		gap: 4px 20px;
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

	.buttons {
		grid-area: buttons;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 8px;
	}

	.buttons .btn {
		margin-block: 0;
	}

	.btn[aria-disabled='true'] {
		opacity: 0.5;
		cursor: default;
		transform: none;
	}

	.tools {
		grid-area: tools;
		display: flex;
		justify-content: flex-end;
	}

	.note {
		grid-area: note;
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

	.keys {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 6px 16px;
		margin: 14px 0 0;
		font-size: 0.82rem;
		font-weight: 700;
		opacity: 0.85;
	}

	.keys-h {
		text-transform: uppercase;
		letter-spacing: 0.06em;
	}

	kbd {
		margin: 0 2px 0 0;
		padding: 1px 5px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	@media (hover: none) {
		.keys {
			display: none;
		}
	}

	/* ----- the standing ----- */
	.standing {
		display: grid;
		gap: 10px;
		margin-top: 20px;
	}

	.part-h {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 18px;
		text-transform: uppercase;
	}

	.soft-h {
		margin-left: auto;
		color: var(--ink-soft);
		font-family: var(--font-body);
		font-size: 0.8rem;
		font-weight: 700;
		text-transform: none;
	}

	.standing ol {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.standing li {
		display: grid;
		grid-template-columns: 28px minmax(0, 1fr) auto auto auto;
		align-items: center;
		gap: 12px;
		padding: 6px 8px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.standing li.me {
		background: color-mix(in srgb, var(--gold) 30%, var(--paper-2));
	}

	.standing li.off {
		opacity: 0.6;
	}

	.rank {
		text-align: center;
	}

	.who {
		display: flex;
		align-items: center;
		gap: 10px;
		min-width: 0;
	}

	.tone {
		flex: none;
		width: 10px;
		height: 32px;
		background: var(--tone);
		box-shadow: var(--outline-thin);
	}

	.name {
		display: grid;
		min-width: 0;
	}

	.name strong {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		color: var(--ink-soft);
		font-size: 0.75rem;
		font-weight: 700;
	}

	.tags .ready {
		color: var(--ink);
	}

	.now {
		color: var(--ink-soft);
		font-size: 0.85rem;
		font-weight: 700;
		white-space: nowrap;
	}

	.net {
		min-width: 6ch;
		text-align: right;
	}

	.kick {
		display: grid;
		place-items: center;
		width: 32px;
		height: 32px;
		padding: 0;
		border: 0;
		background: none;
		color: var(--ink-soft);
		cursor: pointer;
	}

	.kick:hover {
		color: var(--redstone);
	}

	.fine {
		margin: 0;
		color: var(--ink-soft);
		font-size: 0.85rem;
	}

	/* ----- smaller screens: the wheel above the board ----- */
	@media (max-width: 980px) {
		.felt {
			grid-template-columns: minmax(0, 1fr);
			justify-items: center;
		}

		.board-side {
			width: 100%;
		}
	}

	@media (max-width: 720px) {
		.rail {
			padding: 8px;
		}

		.felt {
			padding: 12px 8px;
			--wheel: 248px;
		}

		.tray {
			gap: 4px 2px;
			padding: 8px 2px;
		}

		.bar {
			grid-template-columns: minmax(0, 1fr) auto;
			grid-template-areas:
				'wallet tools'
				'buttons buttons'
				'note note';
		}

		.standing li {
			grid-template-columns: 22px minmax(0, 1fr) auto auto;
			gap: 8px;
		}

		.now {
			display: none;
		}
	}
</style>
