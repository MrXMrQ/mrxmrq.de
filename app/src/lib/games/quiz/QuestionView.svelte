<script lang="ts">
	import type { QuizPlayer, QuizQuestion } from './types';

	/**
	 * The open question. Players see it blurred until the host reveals it (the text isn't even
	 * sent before), then the buzzer; the host sees the answer and steers.
	 */
	let {
		question,
		players,
		host,
		you,
		onaction,
		onbuzz
	}: {
		question: QuizQuestion;
		players: QuizPlayer[];
		host: boolean;
		you: string;
		onaction: (action: string, extra?: Record<string, unknown>) => void;
		onbuzz: () => void;
	} = $props();

	const nameOf = (id: string | null) => players.find((p) => p.id === id)?.name ?? '';
	const locked = $derived(question.locked.includes(you));
	const canBuzz = $derived(!host && question.armed && !locked && !question.answering);
	const status = $derived(
		question.answering
			? `${nameOf(question.answering)} antwortet …`
			: question.armed
				? 'Buzzer frei!'
				: question.revealed
					? 'Gleich geht der Buzzer auf.'
					: 'Die Frage wird gleich aufgedeckt.'
	);
	const wrong = $derived(question.locked.map(nameOf).filter(Boolean));
</script>

<section class="box question" class:blurred={!question.revealed && !host} aria-labelledby="q-h" aria-live="polite">
	<header>
		<span class="cat">{question.category}</span>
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
					<img src={hint} alt="Hinweis {i + 1}" class:veiled={host && i >= question.hintsShown} />
				{/each}
			</div>
		{/if}
	</div>

	<p class="status" class:hot={question.armed}>{status}</p>
	{#if wrong.length}<p class="wrong">Falsch: {wrong.join(', ')}</p>{/if}

	{#if host}
		<div class="host">
			<p class="answer"><span>Antwort</span> {question.answer}</p>
			<div class="controls">
				{#if !question.revealed}
					<button class="btn" data-tone="diamond" onclick={() => onaction('reveal')}>Aufdecken</button>
				{:else if question.answering}
					<button class="btn" data-tone="grass" onclick={() => onaction('judge', { correct: true })}>Richtig +{question.value}</button>
					<button class="btn" data-tone="redstone" onclick={() => onaction('judge', { correct: false })}>Falsch −{Math.floor(question.value / 2)}</button>
				{:else if !question.armed}
					<button class="btn" data-tone="gold" onclick={() => onaction('release')}>Buzzer freigeben</button>
				{/if}
				{#if question.revealed && question.hintsShown < question.hintsTotal}
					<button class="btn small" onclick={() => onaction('hint')}>Hinweis {question.hintsShown + 1} zeigen</button>
				{/if}
				<button class="btn small" onclick={() => onaction('close')}>Schließen, keine Punkte</button>
			</div>
		</div>
	{:else}
		<button class="buzzer" disabled={!canBuzz} onclick={onbuzz} aria-keyshortcuts="Space">
			<span class="label">Buzz</span>
			<span class="key">{locked ? 'Für diese Frage gesperrt' : canBuzz ? 'oder Leertaste' : question.answering === you ? 'Du antwortest!' : 'Noch nicht'}</span>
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

	.answer span {
		margin-right: 8px;
		padding: 2px 8px;
		background: var(--gold);
		color: var(--on-tone);
		font-size: 0.75rem;
		text-transform: uppercase;
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 4px;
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
