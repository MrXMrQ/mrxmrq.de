<script lang="ts">
	import { browser } from '$app/environment';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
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
	import { isLetter, LANGS, letterStates, type Lang } from '$lib/games/wordle/logic';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('wordle')!;
	const ticker = new Ticker();

	// English or German: each has its own word of the day, so its own run. The address says which
	// (`?lang=de`), so a link or reload stays there; without it the last choice of this browser counts.
	const LANG_STORE = 'wordle:lang';
	const LANG_NAMES: Record<Lang, string> = { en: 'English', de: 'Deutsch' };
	const runs: Record<Lang, GameRun<WordlePuzzle>> = {
		en: new GameRun<WordlePuzzle>('wordle', 'daily'),
		de: new GameRun<WordlePuzzle>('wordle', 'daily', 'de')
	};
	let stored = $state<Lang>('en');
	if (browser) {
		try {
			if (localStorage.getItem(LANG_STORE) === 'de') stored = 'de';
		} catch {
			// blocked storage: English, unless the address says otherwise
		}
	}
	const asked = $derived(browser ? page.url.searchParams.get('lang') : null);
	const lang = $derived<Lang>(asked === 'de' || asked === 'en' ? asked : stored);
	const run = $derived(runs[lang]);

	function choose(next: Lang) {
		if (next === lang) return;
		stored = next;
		try {
			localStorage.setItem(LANG_STORE, next);
		} catch {
			// the address still keeps it
		}
		message = null;
		goto(`?lang=${next}`, { replaceState: true, noScroll: true, keepFocus: true });
	}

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
		const current = run;
		typed = '';
		load(() => current.peek());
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
		if (isLetter(key, lang) && typed.length < puzzle.length) {
			typed += key.normalize('NFC');
			message = null;
		}
	}

	function onkeydown(event: KeyboardEvent) {
		if (event.ctrlKey || event.metaKey || event.altKey) return;
		const target = event.target as HTMLElement;
		if (target.closest('input, textarea, select, [contenteditable]')) return;
		const key = [...event.key].length <= 2 ? event.key.normalize('NFC').toLowerCase() : event.key;
		if (key === 'Enter' || key === 'Backspace' || isLetter(key, lang)) {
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
			'Jeden Tag ein Wort mit fünf Buchstaben, auf Englisch oder Deutsch, sechs Versuche. Mit Serien und Bestenlisten.',
			'A five-letter word every day, in English or German, six tries. With streaks and leaderboards.'
		)} />
</svelte:head>

<GameShell {game} eyebrow={puzzle ? tr(`Tägliches Rätsel #${puzzle.number}`, `Daily puzzle #${puzzle.number}`) : tr('Tägliches Rätsel', 'Daily puzzle')}>
	{#snippet status()}
		<!-- English | Deutsch: next to the figures, so the board keeps its height -->
		<div class="langs" role="group" aria-label={tr('Sprache des Worts', 'Language of the word')}>
			{#each LANGS as l (l)}
				<button class="lang" lang={l} aria-pressed={l === lang} onclick={() => choose(l)}>{LANG_NAMES[l]}</button>
			{/each}
		</div>
		{#if puzzle}
			<Stat label={tr('Versuch', 'Guess')} value="{Math.min(puzzle.guesses.length + (playing ? 1 : 0), puzzle.tries)}/{puzzle.tries}" />
			<Stat label={tr('Zeit', 'Time')} value={fmtTime(run.elapsed(ticker.now), false)} />
			{#if run.view?.streak}
				<Stat label={tr('Serie', 'Streak')} value={run.view.streak.current} tone={run.view.streak.current ? 'gold' : undefined} />
			{/if}
		{/if}
	{/snippet}

	{#snippet side()}
		<Activity runId={run.view?.run.id ?? null} token={run.token} {lang} />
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
				<p>
					{lang === 'de'
						? tr('Errate das deutsche Wort mit fünf Buchstaben. Jeder Versuch muss ein echtes Wort sein, Ä, Ö und Ü sind eigene Buchstaben.', 'Guess the five-letter German word. Every guess must be a real word; Ä, Ö and Ü are letters of their own.')
						: tr('Errate das englische Wort mit fünf Buchstaben. Jeder Versuch muss ein echtes Wort sein.', 'Guess the five-letter English word. Every guess must be a real word.')}
				</p>
				<ul>
					<li><span class="key g"></span> {tr('richtiger Buchstabe an der richtigen Stelle', 'right letter in the right spot')}</li>
					<li><span class="key y"></span> {tr('kommt vor, aber woanders', 'in the word, but elsewhere')}</li>
					<li><span class="key b"></span> {tr('kommt nicht (öfter) vor', 'not in the word (again)')}</li>
				</ul>
				<p class="soft">
					{tr(
						'Für alle dasselbe Wort, jeden Tag um Mitternacht ein neues, auf Englisch und auf Deutsch je eins. Die Zeit läuft ab deinem ersten Wort.',
						'The same word for everyone, a new one every day at midnight, one in English and one in German. The time runs from your first word.'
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
			<Keyboard {states} {lang} disabled={!playing || run.busy} onkey={press} />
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
		<Leaderboard game="wordle" tone={game.tone} {refresh} run={run.view?.run.guest ? run.view.run.id : null} prefer={lang === 'de' ? 'Deutsch' : 'Englisch'} />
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

	/* English | Deutsch, as high as the figures next to it */
	.langs {
		display: flex;
		align-items: stretch;
		gap: 2px;
		padding: 4px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.lang {
		min-height: 36px;
		padding: 6px 12px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	@media (hover: hover) {
		.lang:hover:not([aria-pressed='true']) {
			background: var(--white);
		}
	}

	.lang[aria-pressed='true'] {
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	/* narrow screens: a row of its own, the figures below it */
	@media (max-width: 700px) {
		.langs {
			flex: 1 0 100%;
		}

		.lang {
			flex: 1;
		}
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
