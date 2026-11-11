<script lang="ts">
	import { tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import { account, ApiError, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { getGame } from '$lib/games';
	import { fmtTime } from '$lib/games/format';
	import GameShell from '$lib/games/GameShell.svelte';
	import Leaderboard from '$lib/games/Leaderboard.svelte';
	import PlayerStats from '$lib/games/PlayerStats.svelte';
	import ResultCard from '$lib/games/ResultCard.svelte';
	import { GameRun, Ticker } from '$lib/games/run.svelte';
	import Stat from '$lib/games/Stat.svelte';
	import type { WordlePuzzle } from '$lib/games/types';
	import Activity from '$lib/games/wordle/Activity.svelte';
	import Grid from '$lib/games/wordle/Grid.svelte';
	import Keyboard from '$lib/games/wordle/Keyboard.svelte';
	import { letterStates } from '$lib/games/wordle/logic';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('wordle')!;
	const run = new GameRun<WordlePuzzle>('wordle', 'daily');
	const ticker = new Ticker();

	let typed = $state('');
	let message = $state<string | null>(null);
	let shake = $state(false);
	let loadError = $state<string | null>(null);
	// bumped when a game ends: leaderboards and statistics load again
	let refresh = $state(0);

	// before the first word there is no run yet, only the empty board: that word starts it and the clock
	const puzzle = $derived(run.view?.puzzle ?? run.blank);
	const playing = $derived(run.view ? run.view.run.status === 'playing' : run.waiting);
	const states = $derived(puzzle ? letterStates(puzzle.guesses, puzzle.marks) : {});
	const solved = $derived(run.view?.run.status === 'won');

	useFooter(() => ({
		links: [
			{ href: '#game-title', label: tr('Spiel', 'Game') },
			{ href: '#bestenlisten', label: tr('Bestenlisten', 'Leaderboards') },
			{ href: '#statistik', label: tr('Statistik', 'Statistics') }
		]
	}));

	$effect(() => ticker.start());

	const load = (action: () => Promise<unknown>) =>
		action()
			.then(() => (loadError = null))
			.catch((err) => (loadError = errorText(err)));

	// continue what is going once it is known who is playing; again after logging in or out
	$effect(() => {
		if (!account.ready) return;
		void account.user?.name;
		typed = '';
		load(() => run.peek());
	});

	function say(text: string) {
		message = text;
		shake = true;
		setTimeout(() => (shake = false), 340);
	}

	async function submit() {
		if (!puzzle || !playing || run.busy) return;
		if (typed.length < puzzle.length) return say(tr('Zu kurz: fünf Buchstaben.', 'Too short: five letters.'));
		try {
			const view = run.view ? await run.act('guess', { word: typed }) : await run.start({ guess: typed });
			typed = '';
			message = null;
			if (view.run.status !== 'playing') refresh++;
		} catch (err) {
			say(err instanceof ApiError && err.status === 422 ? tr('Dieses Wort kennen wir nicht.', 'We don’t know that word.') : errorText(err));
		}
	}

	function press(key: string) {
		if (!puzzle || !playing) return;
		if (key === 'Enter') return void submit();
		if (key === 'Backspace') {
			typed = typed.slice(0, -1);
			return;
		}
		if (/^[a-z]$/.test(key) && typed.length < puzzle.length) {
			typed += key;
			message = null;
		}
	}

	function onkeydown(event: KeyboardEvent) {
		if (event.ctrlKey || event.metaKey || event.altKey) return;
		const target = event.target as HTMLElement;
		if (target.closest('input, textarea, select, [contenteditable]')) return;
		const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
		if (key === 'Enter' || key === 'Backspace' || /^[a-z]$/.test(key)) {
			// Enter on a focused button presses that button instead
			if (key === 'Enter' && target.closest('button, a')) return;
			event.preventDefault();
			press(key);
		}
	}
</script>

<svelte:window {onkeydown} />

<svelte:head>
	<title>Wordle · Games · mrxmrq</title>
	<meta name="description" content={tr(
			'Jeden Tag ein englisches Wort mit fünf Buchstaben, sechs Versuche. Mit Serien und Bestenlisten.',
			'An English five-letter word every day, six tries. With streaks and leaderboards.'
		)} />
</svelte:head>

<GameShell {game} eyebrow={puzzle ? tr(`Tägliches Rätsel #${puzzle.number}`, `Daily puzzle #${puzzle.number}`) : tr('Tägliches Rätsel', 'Daily puzzle')}>
	{#snippet status()}
		{#if puzzle}
			<Stat label={tr('Versuch', 'Guess')} value="{Math.min(puzzle.guesses.length + (playing ? 1 : 0), puzzle.tries)}/{puzzle.tries}" />
			<Stat label={tr('Zeit', 'Time')} value={fmtTime(run.elapsed(ticker.now), false)} />
			{#if run.view?.streak}
				<Stat label={tr('Serie', 'Streak')} value={run.view.streak.current} tone={run.view.streak.current ? 'gold' : undefined} />
			{/if}
		{/if}
	{/snippet}

	{#snippet side()}
		<Activity runId={run.view?.run.id ?? null} token={run.token} />
	{/snippet}

	{#snippet aside()}
		{#if run.view && puzzle && !playing}
			<ResultCard
				reward={run.view.reward}
				{solved}
				title={solved ? tr(`In ${puzzle.guesses.length} von ${puzzle.tries}`, `In ${puzzle.guesses.length} of ${puzzle.tries}`) : (puzzle.answer ?? '').toUpperCase()}
				figures={[
					{ label: tr('Zeit', 'Time'), value: fmtTime(run.view.run.durationMs) },
					...(run.view.streak ? [{ label: tr('Serie', 'Streak'), value: String(run.view.streak.current) }] : [])
				]}
				untilNext={run.untilNext(ticker.now)}
			>
				{#if !solved}<p class="answer">{tr('Das Wort war', 'The word was')} <strong>{puzzle.answer?.toUpperCase()}</strong>.</p>{/if}
				{#if run.view.run.guest}<p class="answer">
						{tr('Als Gast stehst du auf der Gäste-Bestenliste als', 'As a guest you are on the guest leaderboard as')} „{st(run.view.run.guestName)}“.
					</p>{/if}
			</ResultCard>
		{:else}
			<section class="rules" aria-labelledby="rules-h">
				<h2 id="rules-h" class="eyebrow">{tr('So geht’s', 'How to play')}</h2>
				<p>{tr('Errate das englische Wort mit fünf Buchstaben. Jeder Versuch muss ein echtes Wort sein.', 'Guess the five-letter English word. Every guess must be a real word.')}</p>
				<ul>
					<li><span class="key g"></span> {tr('richtiger Buchstabe an der richtigen Stelle', 'right letter in the right spot')}</li>
					<li><span class="key y"></span> {tr('kommt vor, aber woanders', 'in the word, but elsewhere')}</li>
					<li><span class="key b"></span> {tr('kommt nicht (öfter) vor', 'not in the word (again)')}</li>
				</ul>
				<p class="soft">
					{tr(
						'Für alle dasselbe Wort, jeden Tag um Mitternacht ein neues. Die Zeit läuft ab deinem ersten Wort.',
						'The same word for everyone, a new one every day at midnight. The time runs from your first word.'
					)}
					{#if account.ready && !account.user}
						{tr('Als Gast zählt dein Ergebnis nur für die Gäste-Bestenliste.', 'As a guest your result only counts for the guest leaderboard.')}
					{/if}
				</p>
			</section>
		{/if}
	{/snippet}

	<div class="play">
		{#if loadError}
			<div class="box flat problem" role="alert">
				<p>{loadError}</p>
				<button class="btn small" onclick={() => load(() => run.peek())}>{tr('Nochmal', 'Try again')}</button>
			</div>
		{:else if !puzzle}
			<div class="loading" aria-busy="true" aria-label={tr('Wird geladen', 'Loading')}><span class="skeleton"></span></div>
		{:else}
			<Grid tries={puzzle.tries} length={puzzle.length} guesses={puzzle.guesses} marks={puzzle.marks} {typed} {shake} />
			<p class="message" role="status">
				{#if run.offline}{tr('Keine Verbindung, es geht gleich weiter …', 'No connection, back in a moment …')}{:else}{message ??
					(run.view ? '' : tr('Die Zeit startet mit deinem ersten Wort.', 'The clock starts with your first word.'))}{/if}
			</p>
			<Keyboard {states} disabled={!playing || run.busy} onkey={press} />
		{/if}
	</div>
</GameShell>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">{tr('Bestenlisten', 'Leaderboards')}</h2>
				<p class="soft">{tr('Nur gelöste Rätsel zählen für die Zeit. Gleichstand: wer zuerst fertig war.', 'Only solved puzzles count for the time. Tie: whoever finished first.')}</p>
			</div>
			<a class="btn small" href="/bestenliste/#wordle">{tr('Alle Rekorde →', 'All records →')}</a>
		</div>
		<Leaderboard game="wordle" tone={game.tone} {refresh} run={run.view?.run.guest ? run.view.run.id : null} />
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={71} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">{tr('Deine Statistik', 'Your statistics')}</h2>
				<p class="soft">{tr('Serie, Bestzeit und wie oft du es in wie vielen Versuchen geschafft hast', 'Streak, best time and how often you made it in how many tries')}</p>
			</div>
		</div>
		<PlayerStats game="wordle" tone="grass" {refresh}>
			{#snippet extra(stats)}
				{#if stats.distribution}
					{@const most = Math.max(1, ...stats.distribution)}
					<div class="box flat dist" use:reveal>
						<h3 class="eyebrow">{tr('Versuche bis zur Lösung', 'Guesses to solve')}</h3>
						<ol>
							{#each stats.distribution as count, i (i)}
								<li>
									<span class="num">{i + 1}</span>
									<span class="bar" style:--w={count / most}><span class="num">{count}</span></span>
								</li>
							{/each}
						</ol>
					</div>
				{/if}
			{/snippet}
		</PlayerStats>
	</div>
</section>

<style>
	.play {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 10px;
		width: 100%;
	}

	.message {
		min-height: 24px;
		margin: 0;
		font-weight: 700;
		text-align: center;
	}

	.loading .skeleton {
		width: min(340px, 80vw);
		height: 400px;
	}

	.problem {
		max-width: 480px;
	}

	.problem p {
		margin: 0 0 8px;
		font-weight: 600;
	}

	.rules p {
		margin: 0 0 12px;
		font-weight: 600;
	}

	.rules ul {
		display: grid;
		gap: 8px;
		margin: 0 0 12px;
		padding: 0;
		list-style: none;
	}

	.rules li {
		display: flex;
		align-items: center;
		gap: 10px;
		font-weight: 600;
	}

	.rules .key {
		flex: none;
		width: 22px;
		height: 22px;
		box-shadow: var(--bevel);
	}

	.key.g {
		background: var(--grass);
	}

	.key.y {
		background: var(--gold);
	}

	.key.b {
		background: #3b3a48;
	}

	.answer {
		margin: 0 0 10px;
		font-weight: 600;
	}

	.dist {
		max-width: 560px;
		margin-top: 20px;
	}

	.dist ol {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.dist li {
		display: grid;
		grid-template-columns: 1.5rem 1fr;
		align-items: center;
		gap: 8px;
	}

	.bar {
		display: flex;
		justify-content: flex-end;
		width: max(36px, calc(var(--w) * 100%));
		padding: 4px 8px;
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: var(--bevel);
		transition: width var(--slow) var(--ease);
	}
</style>
