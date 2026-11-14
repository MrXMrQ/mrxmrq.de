<script lang="ts">
	import { untrack } from 'svelte';
	import { tr } from '$lib/i18n';
	import { ANSWER_MAX, clock, missingFields, ruleOf, STOP_HELP } from './rules';
	import { sounds } from './sounds';
	import type { GameView } from './types';

	/**
	 * One round: first the roll, a few seconds to read the categories while a letter spins (only
	 * for show: the real one stays on the server until the round starts), then the fields. What
	 * stands in them goes to the server a moment after every change, and the fields come from it
	 * after a refresh, so what is written stays written. Only the server's lock counts: a field
	 * that closes here has only followed it.
	 */
	let {
		view,
		left,
		connected,
		send
	}: {
		view: GameView;
		left: number;
		connected: boolean;
		send: (type: string, extra: Record<string, unknown>) => void;
	} = $props();

	const DEBOUNCE_MS = 300;
	/** a last round of what stands in the fields, just before the server locks them */
	const LAST_CALL_MS = 1200;
	/** as long as the server's roll (ROLL_MS in slfgame.py): how far the spin has slowed down */
	const ROLL_MS = 4000;

	// svelte-ignore state_referenced_locally
	let fields = $state<string[]>(view.mine ? [...view.mine.answers] : view.categories.map(() => ''));
	let timer: ReturnType<typeof setTimeout> | undefined;
	let inputs = $state<HTMLInputElement[]>([]);
	let lastCall = false;
	let wasConnected = true;
	let started = false;
	/** the letter on show while it spins */
	let reel = $state('?');

	const rolling = $derived(view.phase === 'roll');
	const count = $derived(Math.max(1, Math.ceil(left / 1000)));
	const submitted = $derived(view.mine?.submitted ?? false);
	const missing = $derived(missingFields(fields, view.letter));
	const rule = $derived(view.settings.stopRule);
	const stopper = $derived(view.stoppedBy !== null ? view.players[view.stoppedBy]?.name : null);

	const flush = () => {
		clearTimeout(timer);
		send('answers', { round: view.round, answers: [...fields] });
	};

	function typed() {
		clearTimeout(timer);
		timer = setTimeout(flush, DEBOUNCE_MS);
	}

	function next(event: KeyboardEvent, index: number) {
		if (event.key !== 'Enter') return;
		event.preventDefault();
		inputs[index + 1]?.focus();
	}

	// the spin slows down towards the end; letters already played don't come up
	$effect(() => {
		if (!rolling || matchMedia('(prefers-reduced-motion: reduce)').matches) return;
		const pool = untrack(() => [...view.settings.letters].filter((c) => view.settings.repeatLetters || !view.letters.includes(c)));
		const end = performance.now() + untrack(() => left);
		let timer: ReturnType<typeof setTimeout>;
		const spin = () => {
			const others = pool.filter((c) => c !== reel);
			reel = others[Math.floor(Math.random() * others.length)] ?? reel;
			sounds.reel();
			const rest = Math.max(0, end - performance.now()) / ROLL_MS;
			timer = setTimeout(spin, 120 + 300 * (1 - rest) ** 3);
		};
		untrack(spin); // it reads and writes `reel`: that must not start this effect again
		return () => clearTimeout(timer);
	});

	// the seconds before the start are heard
	let counted = 0;
	$effect(() => {
		if (rolling && count !== counted) {
			if (counted) sounds.tick();
			counted = count;
		}
	});

	// the first free field is ready when the letter lands
	$effect(() => {
		if (rolling || started) return;
		started = true;
		untrack(() => {
			if (!submitted) inputs[fields.findIndex((f) => !f)]?.focus({ preventScroll: true });
		});
	});

	$effect(() => {
		if (!rolling && left <= LAST_CALL_MS && !lastCall && !submitted) {
			lastCall = true;
			flush();
		}
	});

	// back after a lost connection: what was written meanwhile goes up
	$effect(() => {
		if (connected && !wasConnected && !submitted) flush();
		wasConnected = connected;
	});

	$effect(() => () => clearTimeout(timer));

	const handIn = () => {
		clearTimeout(timer);
		sounds.vote();
		send(rule === 'stop' ? 'stop' : 'submit', { round: view.round, answers: [...fields] });
	};
</script>

<div class="round">
	<div class="letter-col">
		<p class="eyebrow">{tr('Buchstabe', 'Letter')}</p>
		{#if rolling}
			<span class="letter rolling" aria-label={tr('Der Buchstabe wird ausgelost', 'The letter is being drawn')}>{#key reel}<span class="face">{reel}</span>{/key}</span>
		{:else}
			<span class="letter landed" aria-live="polite">{view.letter}</span>
		{/if}
		<p class="time num" class:hurry={!rolling && left <= 10_000} role="timer" aria-label={tr('Verbleibende Zeit', 'Time left')}>{clock(rolling ? view.settings.roundSeconds * 1000 : left)}</p>
		<p class="count soft">{tr(`Runde ${view.round} von ${view.rounds}`, `Round ${view.round} of ${view.rounds}`)}</p>
		{#if view.letters.length > 1}
			<p class="played soft" title={tr('Schon gespielt', 'Played already')}>{view.letters.slice(0, -1).join(' ')}</p>
		{/if}
	</div>

	<div class="sheet">
		<!-- one fixed slot: the fields never move, also not under someone who is typing -->
		{#if rolling}
			<div class="slot ready" role="status">
				<div>
					<p class="strong">{view.round === 1 ? tr('Macht euch bereit!', 'Get ready!') : tr(`Runde ${view.round}: bereit?`, `Round ${view.round}: ready?`)}</p>
					<p class="small">{tr('Lies die Kategorien, gleich fällt der Buchstabe.', 'Read the categories, the letter is about to land.')}</p>
				</div>
				{#key count}<span class="number">{count}</span>{/key}
			</div>
		{:else if stopper}
			<p class="slot stopped" role="alert">{tr(`${stopper} ruft Stopp!`, `${stopper} calls stop!`)}</p>
		{:else}
			<p class="slot go">{tr(`Los! Alles mit ${view.letter}.`, `Go! Everything with ${view.letter}.`)}</p>
		{/if}
		<div class="fields">
			{#each view.categories as category, i (i)}
				{@const state = ruleOf(fields[i] ?? '', view.letter)}
				<label class="field" class:good={state === 'ok'} class:bad={state === 'letter'}>
					<span class="name">{category}</span>
					<input
						class="input"
						bind:this={inputs[i]}
						bind:value={fields[i]}
						maxlength={ANSWER_MAX}
						disabled={submitted || rolling}
						autocomplete="off"
						autocapitalize="words"
						spellcheck="false"
						enterkeyhint={i === view.categories.length - 1 ? 'done' : 'next'}
						oninput={typed}
						onkeydown={(e) => next(e, i)}
					/>
					{#if state === 'letter'}<span class="hint">{tr(`Muss mit ${view.letter} beginnen`, `Must start with ${view.letter}`)}</span>{/if}
				</label>
			{/each}
		</div>

		<div class="actions">
			{#if rolling}
				<p class="soft small">{tr('Die Uhr startet mit dem Buchstaben.', 'The clock starts with the letter.')}</p>
			{:else if rule === 'stop'}
				<button class="btn" data-tone="redstone" disabled={missing > 0 || view.stoppedBy !== null || submitted || !connected} onclick={handIn}>{tr('Stopp!', 'Stop!')}</button>
				<p class="soft small">
					{#if view.stoppedBy !== null}{tr('Gleich ist Schluss.', 'Almost over.')}{:else if missing}{tr(
							`Noch ${missing} ${missing === 1 ? 'Feld' : 'Felder'} bis zum Stopp.`,
							`${missing} ${missing === 1 ? 'field' : 'fields'} left until you can stop.`
						)}{:else}{tr('Alles ausgefüllt: ruf Stopp!', 'All filled in: call stop!')}{/if}
				</p>
			{:else if rule === 'all'}
				<button class="btn" data-tone="grass" disabled={submitted || !connected} onclick={handIn}>{submitted ? tr('Abgegeben ✓', 'Handed in ✓') : tr('Abgeben', 'Hand in')}</button>
				<p class="soft small">{submitted ? tr('Warte auf die anderen …', 'Waiting for the others …') : STOP_HELP.all}</p>
			{:else}
				<p class="soft small">{STOP_HELP.timer}</p>
			{/if}
		</div>
	</div>
</div>

<style>
	.round {
		display: grid;
		gap: 12px 24px;
	}

	@media (min-width: 760px) {
		.round {
			grid-template-columns: 170px minmax(0, 1fr);
			align-items: start;
		}
	}

	.letter-col {
		display: grid;
		justify-items: center;
		gap: 6px;
	}

	/* the list can be long: letter and time stay beside it */
	@media (min-width: 760px) {
		.letter-col {
			position: sticky;
			top: calc(var(--header-h) + 12px);
		}
	}

	.letter-col p {
		margin: 0;
	}

	.letter {
		display: grid;
		place-items: center;
		width: 144px;
		height: 144px;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline), var(--drop);
		font-family: var(--font-display);
		font-size: var(--pix-12);
		line-height: 1;
		overflow: hidden;
	}

	/* each letter drops into the tile from above, in whole steps */
	.face {
		display: block;
		animation: drop 40ms steps(2) both;
	}

	@keyframes drop {
		from {
			translate: 0 -40%;
		}
	}

	/* the tile pulses while the letters run through it */
	.rolling {
		animation: glow 1s steps(1) infinite;
	}

	@keyframes glow {
		50% {
			box-shadow: var(--bevel), var(--outline), var(--drop), 0 0 0 6px color-mix(in srgb, var(--gold) 45%, transparent);
		}
	}

	/* the real one lands: big, then in place, with a ring running out */
	.landed {
		overflow: visible;
		animation:
			land 420ms var(--ease) both,
			ring 700ms var(--ease) both;
	}

	@keyframes land {
		from {
			scale: 1.45;
		}
		60% {
			scale: 0.94;
		}
	}

	@keyframes ring {
		from {
			box-shadow: var(--bevel), var(--outline), var(--drop), 0 0 0 0 color-mix(in srgb, var(--gold) 80%, transparent);
		}
		to {
			box-shadow: var(--bevel), var(--outline), var(--drop), 0 0 0 28px transparent;
		}
	}

	.time {
		font-size: var(--pix-4);
		line-height: 1;
	}

	.time.hurry {
		color: var(--redstone);
	}

	.count {
		font-size: 0.85rem;
		font-weight: 700;
	}

	.played {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1.4;
		text-align: center;
		text-decoration: line-through;
	}

	/* phones: letter and time stay in sight while the fields scroll under them (no grid around
	   them here: sticky would end at the edge of their grid row) */
	@media (max-width: 759px) {
		.round {
			display: block;
		}

		.letter-col {
			position: sticky;
			top: 6px;
			z-index: 6;
			grid-template-columns: auto auto minmax(0, 1fr);
			align-items: center;
			justify-items: start;
			gap: 0 14px;
			padding: 6px 10px;
			background: var(--white);
			color: var(--ink);
			box-shadow: var(--outline-thin);
			margin: 2px 2px 14px;
		}

		.letter-col .eyebrow,
		.played {
			display: none;
		}

		.letter {
			width: 54px;
			height: 54px;
			font-size: var(--pix-4);
			box-shadow: var(--bevel), var(--outline-thin);
		}

		.count {
			justify-self: end;
		}
	}

	.sheet {
		display: grid;
		gap: 12px;
		min-width: 0;
	}

	.slot {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		min-height: 62px;
		margin: 2px;
		padding: 6px 14px;
		box-sizing: border-box;
		font-weight: 800;
	}

	.slot p {
		margin: 0;
	}

	.ready {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.go {
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.stopped {
		background: var(--redstone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		animation: pop var(--fast) var(--ease) both;
	}

	.strong {
		font-weight: 800;
	}

	.number {
		font-family: var(--font-display);
		font-size: var(--pix-5);
		line-height: 46px;
		animation: pop var(--fast) var(--ease) both;
	}

	/* one category per row: name on the left, the field beside it (above it on phones) */
	.fields {
		display: grid;
		gap: 8px;
	}

	.field {
		display: grid;
		grid-template-columns: 190px minmax(0, 1fr);
		align-items: center;
		gap: 2px 14px;
		min-width: 0;
	}

	.name {
		font-weight: 800;
		overflow-wrap: anywhere;
	}

	.field .input {
		width: calc(100% - 6px);
		max-width: none;
		box-sizing: border-box;
		margin: 3px;
		padding-block: 8px;
	}

	@media (max-width: 759px) {
		.field {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.field.good .input {
		box-shadow:
			var(--outline),
			inset 4px 0 0 var(--grass);
	}

	.field.bad .input {
		box-shadow:
			var(--outline),
			inset 4px 0 0 var(--redstone);
	}

	.field .input:focus {
		box-shadow: var(--outline), 0 0 0 calc(var(--px) + 3px) var(--gold);
	}

	.field .input:disabled {
		background: var(--paper-2);
		color: var(--ink-soft);
	}

	.hint {
		grid-column: -2 / -1;
		color: var(--redstone);
		font-size: 0.78rem;
		font-weight: 800;
		line-height: 1.1;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 16px;
	}

	.actions .btn {
		margin-block: 0 8px;
	}

	.actions .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}

	.actions p {
		margin: 0;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
		font-weight: 600;
	}
</style>
