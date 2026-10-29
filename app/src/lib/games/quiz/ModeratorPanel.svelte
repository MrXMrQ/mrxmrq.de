<script lang="ts">
	import { tr } from '$lib/i18n';
	import ConfirmButton from './ConfirmButton.svelte';
	import Countdown from './Countdown.svelte';
	import { buzzerStatus, exclusive, timerControls } from './flow';
	import type { QuizMode, QuizPlayer, QuizQuestion, TimerOp } from './types';

	/**
	 * The host's console for the open question: who answers, the buzzer, the countdown with its
	 * buttons, and the next step first. Only the actions that fit the moment are offered (the
	 * server refuses the others anyway); clicks name the player and countdown they mean.
	 */
	let {
		question,
		players,
		times,
		pending,
		onaction,
		ontick
	}: {
		question: QuizQuestion;
		players: QuizPlayer[];
		/** the lobby's countdown lengths */
		times: { answer: number; buzzer: number };
		/** an action is on its way: buttons wait for the answer */
		pending: boolean;
		onaction: (action: string, extra?: Record<string, unknown>) => void;
		ontick?: () => void;
	} = $props();

	const nameOf = (id: string | null) => players.find((p) => p.id === id)?.name ?? '';
	const first = $derived(exclusive(question));
	const buzzer = $derived(buzzerStatus(question, players));
	const timer = $derived(question.timer);
	const can = $derived(timerControls(timer));
	const nobodyLeft = $derived(question.revealed && !question.solved && !question.answering && !question.armed);
	// before anyone answers: when the countdown will start, and how long it runs
	const upcoming = $derived(
		question.mode === 'picker' && !question.revealed
			? tr(`Startet beim Aufdecken: ${times.answer} s Antwortzeit`, `Starts on reveal: ${times.answer} s answer time`)
			: question.solved || nobodyLeft
				? tr('Kein Countdown mehr bei dieser Frage', 'No more countdown for this question')
				: tr(`Startet beim nächsten Buzz: ${times.buzzer} s Buzzer-Zeit`, `Starts on the next buzz: ${times.buzzer} s buzzer time`)
	);

	const modes: { mode: QuizMode; label: string }[] = $derived([
		{ mode: 'picker', label: question.picker ? tr(`${nameOf(question.picker)} zuerst`, `${nameOf(question.picker)} first`) : tr('Wähler zuerst', 'Picker first') },
		{ mode: 'open', label: tr('Alle buzzern', 'Everyone buzzes') }
	]);

	function judge(correct: boolean) {
		onaction('judge', { correct, player: question.answering });
	}

	function control(op: TimerOp) {
		if (timer) onaction('countdown', { op, timer: timer.id });
	}
</script>

<section class="box panel" aria-labelledby="mod-h">
	<h2 id="mod-h" class="eyebrow">{tr('Moderation', 'Moderation')}</h2>

	<div class="facts">
		<div class="fact" class:hot={!!question.answering}>
			<span class="label">{tr('Antwortet', 'Answering')}</span>
			{#if question.answering}
				<span class="value">{nameOf(question.answering)}</span>
				<span class="sub">{first ? tr('hat die Frage gewählt, antwortet allein', 'picked the question, answers alone') : tr('hat gebuzzert', 'buzzed')}</span>
			{:else}
				<span class="value none">{tr('niemand', 'nobody')}</span>
				<span class="sub">
					{#if !question.revealed}{question.mode === 'picker'
							? tr(`${nameOf(question.picker)} antwortet zuerst`, `${nameOf(question.picker)} answers first`)
							: tr('alle dürfen buzzern', 'everyone may buzz')}
					{:else if question.armed}{tr('wartet auf den ersten Buzz', 'waiting for the first buzz')}
					{:else}–{/if}
				</span>
			{/if}
		</div>
		<div class="fact buzzer {buzzer.state}">
			<span class="label">Buzzer</span>
			<span class="value">{{ locked: tr('Gesperrt', 'Locked'), open: tr('Frei', 'Open'), claimed: tr('Gedrückt', 'Pressed'), closed: tr('Aus', 'Off') }[buzzer.state]}</span>
			<span class="sub">{buzzer.text}</span>
		</div>
	</div>

	<div class="timer" class:alert={timer?.status === 'expired'} role="group" aria-label="Countdown">
		{#if timer}
			<Countdown {timer} name={nameOf(timer.player)} big {ontick} />
			<div class="controls fill quarter">
				<button class="btn small" data-tone="sky" disabled={pending || !can.start} onclick={() => control('start')}>{can.startLabel}</button>
				<button class="btn small" disabled={pending || !can.pause} onclick={() => control('pause')}>Pause</button>
				<button class="btn small" disabled={pending || !can.reset} onclick={() => control('reset')}>{tr('Zurücksetzen', 'Reset')}</button>
				<button class="btn small" disabled={pending || !can.cancel} onclick={() => control('cancel')}>{tr('Abbrechen', 'Cancel')}</button>
			</div>
			<p class="note">{tr('Zeigt nur die Zeit: wenn sie um ist, entscheidest du.', 'Only shows the time: when it’s up, you decide.')}</p>
		{:else}
			<p class="idle"><span class="label">Countdown</span> {upcoming}</p>
		{/if}
	</div>

	<div class="next" role="group" aria-label={tr('Nächster Schritt', 'Next step')}>
		<span class="label">{tr('Nächster Schritt', 'Next step')}</span>
		{#if !question.revealed}
			<div class="segmented" role="group" aria-label={tr('Antwortrecht', 'Right to answer')}>
				{#each modes as m (m.mode)}
					<button class="seg" aria-pressed={question.mode === m.mode} disabled={pending} onclick={() => onaction('mode', { mode: m.mode })}>{m.label}</button>
				{/each}
			</div>
			<div class="controls">
				<button class="btn" data-tone="diamond" disabled={pending} onclick={() => onaction('reveal')}>{tr('Aufdecken', 'Reveal')}</button>
			</div>
		{:else if question.answering}
			<div class="controls fill">
				<button class="btn" data-tone="grass" disabled={pending} onclick={() => judge(true)}>{tr('Richtig', 'Right')} +{question.value}</button>
				<button class="btn" data-tone="redstone" disabled={pending} onclick={() => judge(false)}>{tr('Falsch', 'Wrong')} −{Math.floor(question.value / 2)}</button>
			</div>
			{#if first}
				<div class="controls">
					<button class="btn small" data-tone="gold" disabled={pending} onclick={() => onaction('release')}>{tr('Buzzer für alle freigeben', 'Open the buzzer for everyone')}</button>
				</div>
			{/if}
		{:else if question.solved}
			<p class="note">{tr('Geschlossen: der Buzzer ist aus, alle sehen die Lösung.', 'Closed: the buzzer is off, everyone sees the solution.')}</p>
			<div class="controls">
				<button class="btn" data-tone="grass" disabled={pending} onclick={() => onaction('close')}>{tr('Endgültig schließen', 'Close for good')}</button>
			</div>
		{:else if question.armed}
			<p class="waiting">{tr('Warte auf einen Buzz …', 'Waiting for a buzz …')}</p>
		{:else}
			<div class="controls">
				<button class="btn" data-tone="amethyst" disabled={pending} onclick={() => onaction('solve')}>{tr('Frage schließen, Lösung zeigen', 'Close question, show solution')}</button>
			</div>
		{/if}
	</div>

	{#if !question.solved}
		<div class="more" role="group" aria-label={tr('Weitere Aktionen', 'More actions')}>
			{#if question.revealed && question.hintsShown < question.hintsTotal}
				<button class="btn small" disabled={pending} onclick={() => onaction('hint')}>{tr(`Hinweis ${question.hintsShown + 1} zeigen`, `Show hint ${question.hintsShown + 1}`)}</button>
			{/if}
			<span class="spacer"></span>
			{#if !question.revealed}
				<!-- nobody saw it yet: away at once, no points -->
				<ConfirmButton label={tr('Schließen, keine Punkte', 'Close, no points')} confirm={tr('Wirklich schließen?', 'Really close?')} disabled={pending} onconfirm={() => onaction('close')} />
			{:else if !nobodyLeft}
				<!-- step 1 of 2: buzzer off, a running answer ends without points, everyone sees the solution -->
				<ConfirmButton label={tr('Frage schließen', 'Close question')} confirm={tr('Wirklich schließen?', 'Really close?')} disabled={pending} onconfirm={() => onaction('solve')} />
			{/if}
		</div>
	{/if}
</section>

<style>
	.panel {
		display: grid;
		gap: 14px;
		width: min(100%, 860px);
		align-content: start;
	}

	.eyebrow {
		margin: 0;
	}

	.label {
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--ink-soft);
	}

	.facts {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
		gap: 10px;
	}

	.fact {
		display: grid;
		align-content: start;
		gap: 2px;
		padding: 8px 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.fact.hot {
		background: color-mix(in srgb, var(--gold) 45%, var(--white));
	}

	.value {
		font-size: 1.15rem;
		font-weight: 800;
		overflow-wrap: anywhere;
	}

	.value.none {
		color: var(--ink-soft);
	}

	.sub {
		font-size: 0.8rem;
		font-weight: 600;
	}

	.buzzer.open {
		background: color-mix(in srgb, var(--grass) 40%, var(--white));
	}

	.buzzer.claimed {
		background: color-mix(in srgb, var(--gold) 45%, var(--white));
	}


	.timer {
		display: grid;
		gap: 8px;
		padding: 10px;
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.timer.alert {
		box-shadow: var(--outline-thin), inset 0 0 0 3px var(--redstone);
	}

	.idle {
		display: grid;
		gap: 2px;
		margin: 0;
		font-weight: 700;
	}

	.note {
		margin: 0;
		font-size: 0.8rem;
		font-weight: 600;
		color: var(--ink-soft);
	}

	.next {
		display: grid;
		gap: 6px;
		padding-top: 12px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.waiting {
		margin: 0;
		font-weight: 800;
		color: var(--grass);
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 4px;
	}

	/* buttons share the row; the countdown's four make two rows of two */
	.fill > .btn {
		flex: 1 1 auto;
	}

	.quarter > .btn {
		flex-basis: 40%;
	}

	.more {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 4px;
		padding-top: 10px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.spacer {
		flex: 1;
	}

	.segmented {
		display: flex;
		flex-wrap: wrap;
		justify-self: start;
		margin: 2px;
		box-shadow: var(--outline-thin);
	}

	.seg {
		padding: 8px 12px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		font: inherit;
		font-weight: 800;
		cursor: pointer;
	}

	.seg + .seg {
		box-shadow: inset 2px 0 0 var(--line);
	}

	.seg[aria-pressed='true'] {
		background: var(--gold);
		color: var(--on-tone);
	}

	.btn:disabled,
	.seg:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}
</style>
