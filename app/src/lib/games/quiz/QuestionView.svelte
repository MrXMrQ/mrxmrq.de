<script lang="ts">
	import Countdown from './Countdown.svelte';
	import { buzzerLabel, exclusive, modeLabel, statusLine } from './flow';
	import { COUNTDOWNS, type QuizMode, type QuizPlayer, type QuizQuestion } from './types';

	/**
	 * The open question. Players see it blurred until the host reveals it (the text isn't even
	 * sent before). Then the picker answers first (or passes it on), or the buzzer is free for
	 * everyone at once; the host sees the answer, judges and steers (solution, countdown).
	 */
	let {
		question,
		players,
		host,
		you,
		countdown,
		onaction,
		onbuzz,
		ontick
	}: {
		question: QuizQuestion;
		players: QuizPlayer[];
		host: boolean;
		you: string;
		/** the host's last countdown length */
		countdown: number;
		/** host actions, and "release" for the picker */
		onaction: (action: string, extra?: Record<string, unknown>) => void;
		onbuzz: () => void;
		ontick?: () => void;
	} = $props();

	const nameOf = (id: string | null) => players.find((p) => p.id === id)?.name ?? '';
	const locked = $derived(question.locked.includes(you));
	const canBuzz = $derived(!host && question.armed && !locked);
	const status = $derived(statusLine(question, players, you, host));
	const wrong = $derived(question.locked.map(nameOf).filter(Boolean));
	const first = $derived(exclusive(question));
	const live = $derived(question.revealed && !question.solved);
	// the host's choice for the next countdown, starting from the last one
	let seconds = $state(10);
	$effect.pre(() => {
		seconds = countdown;
	});

	const modes: { mode: QuizMode; label: string }[] = $derived([
		{ mode: 'picker', label: question.picker ? `${nameOf(question.picker)} zuerst` : 'Wähler zuerst' },
		{ mode: 'open', label: 'Alle buzzern' }
	]);
</script>

<section class="box question" class:blurred={!question.revealed && !host} aria-labelledby="q-h">
	<header>
		<span class="cat">{question.category}</span>
		<span class="mode" class:open={question.mode === 'open'}>{modeLabel(question, players)}</span>
		<span class="value num">{question.value}</span>
	</header>

	<div class="body">
		{#if question.text}
			<p id="q-h" class="text" class:veiled={host && !question.revealed}>{question.text}</p>
		{:else if !question.revealed}
			<p id="q-h" class="text placeholder" aria-label="Frage noch verdeckt">████ ███████ ██ ████ ██████ ███ ████████?</p>
		{/if}
		{#if question.image}
			<img class="main" class:veiled={host && !question.revealed} src={question.image} alt="Bild zur Frage" />
		{:else if question.type !== 'text' && !question.revealed}
			<span class="main placeholder-img" aria-hidden="true"></span>
		{/if}
		{#if question.hints.length}
			<div class="hints">
				{#each question.hints as hint, i (hint)}
					<img src={hint} alt="Hinweis {i + 1}" class:veiled={host && !question.solved && i >= question.hintsShown} />
				{/each}
			</div>
		{/if}
	</div>

	{#if question.countdown}
		<Countdown seconds={question.countdown.seconds} remaining={question.countdown.remaining} {ontick} />
	{/if}
	<p class="status" class:hot={status.hot} aria-live="polite">{status.text}</p>
	{#if wrong.length}<p class="wrong">Falsch: {wrong.join(', ')}</p>{/if}
	{#if question.solved}
		<p class="solution" aria-live="polite"><span>Lösung</span> {question.answer}</p>
	{/if}

	{#if host}
		<div class="host">
			{#if !question.solved}<p class="answer"><span>Antwort</span> {question.answer}</p>{/if}

			{#if !question.revealed}
				<div class="group" role="group" aria-label="Antwortrecht">
					<span class="group-label">Antwortrecht</span>
					<div class="segmented">
						{#each modes as m (m.mode)}
							<button class="seg" aria-pressed={question.mode === m.mode} onclick={() => onaction('mode', { mode: m.mode })}>{m.label}</button>
						{/each}
					</div>
				</div>
				<div class="controls">
					<button class="btn" data-tone="diamond" onclick={() => onaction('reveal')}>Aufdecken</button>
					<button class="btn small" onclick={() => onaction('close')}>Schließen, keine Punkte</button>
				</div>
			{:else}
				{#if question.answering}
					<div class="controls" role="group" aria-label="Bewerten">
						<button class="btn" data-tone="grass" onclick={() => onaction('judge', { correct: true })}>Richtig +{question.value}</button>
						<button class="btn" data-tone="redstone" onclick={() => onaction('judge', { correct: false })}>Falsch −{Math.floor(question.value / 2)}</button>
						{#if first}<button class="btn small" data-tone="gold" onclick={() => onaction('release')}>Buzzer für alle freigeben</button>{/if}
					</div>
				{/if}
				<div class="group" role="group" aria-label="Countdown">
					<span class="group-label">Countdown</span>
					<div class="controls">
						<select class="input seconds" bind:value={seconds} disabled={!live} aria-label="Sekunden">
							{#each COUNTDOWNS as s (s)}<option value={s}>{s} s</option>{/each}
						</select>
						<button class="btn small" data-tone="sky" disabled={!live} onclick={() => onaction('countdown', { seconds })}>
							{question.countdown ? 'Neu starten' : 'Countdown starten'}
						</button>
						{#if question.countdown}<button class="btn small" onclick={() => onaction('countdown-stop')}>Stoppen</button>{/if}
					</div>
				</div>
				<div class="controls">
					{#if !question.solved}
						<button
							class="btn small"
							data-tone="amethyst"
							disabled={!!question.answering}
							title={question.answering ? 'Erst die Antwort bewerten' : undefined}
							onclick={() => onaction('solve')}>Lösung anzeigen</button
						>
					{/if}
					{#if question.hintsShown < question.hintsTotal && !question.solved}
						<button class="btn small" onclick={() => onaction('hint')}>Hinweis {question.hintsShown + 1} zeigen</button>
					{/if}
					<button class="btn small" data-tone={question.solved ? 'grass' : undefined} onclick={() => onaction('close')}>
						{question.solved ? 'Weiter' : 'Schließen, keine Punkte'}
					</button>
				</div>
			{/if}
		</div>
	{:else}
		{#if first && question.answering === you}
			<button class="btn release" data-tone="gold" onclick={() => onaction('release')}>Buzzer für alle freigeben</button>
		{/if}
		<button class="buzzer" disabled={!canBuzz} onclick={onbuzz} aria-keyshortcuts="Space">
			<span class="label">Buzz</span>
			<span class="key">{buzzerLabel(question, players, you)}</span>
		</button>
	{/if}
</section>

<style>
	.question {
		display: grid;
		gap: 12px;
		width: min(100%, 860px);
		animation: rise var(--slow) var(--ease) both;
	}

	header {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}

	.cat {
		font-size: 0.85rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--ink-soft);
	}

	.mode {
		padding: 2px 8px;
		background: color-mix(in srgb, var(--gold) 55%, var(--white));
		box-shadow: var(--outline-thin);
		font-size: 0.8rem;
		font-weight: 800;
		text-align: center;
	}

	.mode.open {
		background: color-mix(in srgb, var(--grass) 45%, var(--white));
	}

	.value {
		padding: 4px 10px;
		background: var(--lapis);
		color: var(--gold);
		box-shadow: var(--bevel);
	}

	.body {
		display: grid;
		justify-items: center;
		gap: 12px;
	}

	.text {
		margin: 0;
		font-size: clamp(1.15rem, 2.4vw, 1.7rem);
		font-weight: 800;
		line-height: 1.3;
		text-align: center;
		text-wrap: balance;
	}

	.placeholder {
		filter: blur(7px);
		user-select: none;
	}

	/* the host sees it, a little veiled, until the players see it too */
	.veiled {
		opacity: 0.55;
	}

	.main {
		max-width: 100%;
		max-height: calc(var(--room, 520px) * 0.42);
		object-fit: contain;
		box-shadow: var(--outline-thin);
	}

	.placeholder-img {
		width: min(320px, 70%);
		aspect-ratio: 4 / 3;
		background: color-mix(in srgb, var(--ink) 12%, transparent);
		filter: blur(4px);
	}

	.hints {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 10px;
	}

	.hints img {
		max-height: 120px;
		box-shadow: var(--outline-thin);
	}

	.status {
		margin: 0;
		text-align: center;
		font-weight: 800;
	}

	.status.hot {
		color: var(--grass);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
	}

	.wrong {
		margin: 0;
		text-align: center;
		font-weight: 700;
		color: var(--redstone);
	}

	.solution {
		justify-self: center;
		margin: 0;
		padding: 8px 14px;
		background: color-mix(in srgb, var(--amethyst) 35%, var(--white));
		box-shadow: var(--outline-thin);
		font-size: 1.15rem;
		font-weight: 800;
		text-align: center;
		animation: pop var(--slow) var(--ease) both;
	}

	.solution span,
	.answer span {
		margin-right: 8px;
		padding: 2px 8px;
		background: var(--gold);
		color: var(--on-tone);
		font-size: 0.75rem;
		text-transform: uppercase;
	}

	.host {
		display: grid;
		gap: 10px;
		padding-top: 12px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.answer {
		margin: 0;
		font-size: 1.15rem;
		font-weight: 800;
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 4px;
	}

	.group {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 10px;
	}

	.group-label {
		min-width: 7.5rem;
		font-size: 0.8rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--ink-soft);
	}

	.segmented {
		display: flex;
		flex-wrap: wrap;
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

	.seconds {
		width: auto;
		height: 40px;
		padding-block: 0;
	}

	.release {
		justify-self: center;
	}

	.btn:disabled,
	.seconds:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}

	.buzzer {
		display: grid;
		justify-items: center;
		gap: 4px;
		justify-self: center;
		width: min(100%, 360px);
		padding: 16px;
		border: 0;
		background: var(--redstone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline), var(--drop);
		margin: 4px 12px 12px 4px;
		cursor: pointer;
		transition: transform var(--fast) var(--ease), filter var(--fast) var(--ease);
	}

	.buzzer:not(:disabled):active {
		transform: translate(4px, 4px);
		box-shadow: var(--bevel), var(--outline);
	}

	.buzzer:disabled {
		cursor: default;
		filter: grayscale(0.85);
		opacity: 0.6;
	}

	.buzzer .label {
		font-family: var(--font-display);
		font-size: var(--pix-5);
		line-height: 46px;
		text-transform: uppercase;
	}

	.buzzer .key {
		font-size: 0.8rem;
		font-weight: 800;
	}
</style>
