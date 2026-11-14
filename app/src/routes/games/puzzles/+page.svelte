<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
	import { account, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { getGame } from '$lib/games';
	import { fmtTime } from '$lib/games/format';
	import GameShell from '$lib/games/GameShell.svelte';
	import StartGate from '$lib/games/StartGate.svelte';
	import Leaderboard from '$lib/games/Leaderboard.svelte';
	import PlayerStats from '$lib/games/PlayerStats.svelte';
	import ResultCard from '$lib/games/ResultCard.svelte';
	import { GameRun, Saver, Ticker } from '$lib/games/run.svelte';
	import Stat from '$lib/games/Stat.svelte';
	import type { RunView, ZipPuzzle } from '$lib/games/types';
	import Board from '$lib/games/zip/Board.svelte';
	import { rules as makeRules, solved } from '$lib/games/zip/logic';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('puzzles')!;
	const run = new GameRun<ZipPuzzle>('puzzles', 'daily');
	const saver = new Saver(run as GameRun<unknown>, 600);
	const ticker = new Ticker();

	let path = $state<number[]>([]);
	let message = $state<string | null>(null);
	let loadError = $state<string | null>(null);
	let confirmGiveUp = $state(false);
	let refresh = $state(0);

	const view = $derived(run.view);
	const puzzle = $derived(view?.puzzle);
	const playing = $derived(view?.run.status === 'playing');
	const rules = $derived(puzzle ? makeRules(puzzle.size, puzzle.numbers, puzzle.walls) : null);

	useFooter(() => ({
		links: [
			{ href: '#game-title', label: tr('Rätsel', 'Puzzle') },
			{ href: '#bestenlisten', label: tr('Bestenlisten', 'Leaderboards') },
			{ href: '#statistik', label: tr('Statistik', 'Statistics') }
		]
	}));

	$effect(() => ticker.start());
	$effect(() => saver.watch());

	function take(next: RunView<ZipPuzzle>) {
		path = next.puzzle.path;
	}

	async function load() {
		loadError = null;
		try {
			const next = await run.peek();
			if (next) take(next);
		} catch (err) {
			loadError = errorText(err);
		}
	}

	async function begin() {
		loadError = null;
		try {
			take(await run.start());
		} catch (err) {
			loadError = errorText(err);
		}
	}

	$effect(() => {
		if (!account.ready) return;
		void account.user?.name;
		load();
	});

	function change(next: number[]) {
		path = next;
		message = null;
		confirmGiveUp = false;
		saver.queue({ path: next });
		if (rules && solved(rules, next)) submit(next);
	}

	async function submit(full: number[]) {
		try {
			await run.act('path', { path: full });
			refresh++;
		} catch (err) {
			message = errorText(err);
		}
	}

	async function hint() {
		try {
			take(await run.act('hint', { path }));
			message = tr('Der nächste Abschnitt ist eingezeichnet.', 'The next stretch is drawn in.');
		} catch (err) {
			message = errorText(err);
		}
	}

	async function giveUp() {
		if (!confirmGiveUp) {
			confirmGiveUp = true;
			return;
		}
		try {
			await run.act('give-up');
			refresh++;
		} catch (err) {
			message = errorText(err);
		}
		confirmGiveUp = false;
	}
</script>

<svelte:head>
	<title>{tr('Logikrätsel', 'Logic puzzles')} · Games · mrxmrq</title>
	<meta name="description" content={tr(
			'Zip: jeden Tag ein Pfad-Rätsel für alle. Ein Weg durch jedes Feld, die Zahlen der Reihe nach.',
			'Zip: a path puzzle for everyone every day. One way through every cell, the numbers in order.'
		)} />
</svelte:head>

<GameShell {game} eyebrow={puzzle ? `Zip #${puzzle.number}` : 'Zip'}>
	{#snippet status()}
		{#if view && puzzle}
			<Stat label={tr('Raster', 'Grid')} value="{puzzle.size}×{puzzle.size}" />
			<Stat label={tr('Zeit', 'Time')} value={fmtTime(run.elapsed(ticker.now), false)} />
			<Stat label={tr('Hinweise', 'Hints')} value={view.run.hints} />
			{#if view.streak}<Stat label={tr('Serie', 'Streak')} value={view.streak.current} tone={view.streak.current ? 'gold' : undefined} />{/if}
		{/if}
	{/snippet}

	{#snippet aside()}
		{#if view && puzzle && !playing}
			<ResultCard
				reward={view.reward}
				solved={view.run.status === 'won'}
				title={view.run.status === 'won' ? tr('Pfad gefunden', 'Path found') : tr('Aufgegeben', 'Given up')}
				figures={[
					{ label: tr('Zeit', 'Time'), value: fmtTime(view.run.durationMs) },
					{ label: tr('Hinweise', 'Hints'), value: String(view.run.hints) },
					...(view.streak ? [{ label: tr('Serie', 'Streak'), value: String(view.streak.current) }] : [])
				]}
				untilNext={run.untilNext(ticker.now)}
			>
				{#if view.run.status !== 'won'}<p class="note">{tr('Die Lösung ist jetzt eingezeichnet.', 'The solution is drawn in now.')}</p>{/if}
			</ResultCard>
		{:else}
			<section class="rules" aria-labelledby="rules-h">
				<h2 id="rules-h" class="eyebrow">{tr('So geht’s', 'How to play')}</h2>
				<ol>
					{#if i18n.lang === 'en'}
						<li>Draw a path that visits <strong>every cell exactly once</strong>.</li>
						<li>It starts at <strong>1</strong> and passes the numbers <strong>in order</strong>.</li>
						<li>It ends on the highest number. It can’t cross <strong>walls</strong>.</li>
					{:else}
						<li>Zieh einen Pfad, der <strong>jedes Feld genau einmal</strong> besucht.</li>
					<li>Er beginnt bei <strong>1</strong> und läuft die Zahlen <strong>der Reihe nach</strong> ab.</li>
					<li>Er endet auf der höchsten Zahl. <strong>Wände</strong> kann er nicht queren.</li>
					{/if}
				</ol>
				<p class="soft">{tr('Zurück über den Pfad zieht ihn zurück. Tastatur: Pfeile und Rücktaste.', 'Dragging back over the path takes it back. Keyboard: arrows and Backspace.')}</p>
			</section>
			{#if puzzle}
				<div class="actions">
					<button class="btn small" disabled={!playing || !path.length} onclick={() => change(path.slice(0, -1))}>{tr('Zurück', 'Undo')}</button>
					<button class="btn small" disabled={!playing || !path.length} onclick={() => change([])}>{tr('Neu anfangen', 'Start over')}</button>
					<button class="btn small" data-tone="pink" disabled={!playing || run.busy} onclick={hint}>{tr('Hinweis', 'Hint')}</button>
					<button class="btn small" disabled={!playing || run.busy} onclick={giveUp}>{confirmGiveUp ? tr('Wirklich?', 'Really?') : tr('Aufgeben', 'Give up')}</button>
				</div>
				<p class="soft small">{tr('Ein Hinweis zeichnet den nächsten Abschnitt ein und wird gezählt.', 'A hint draws in the next stretch and is counted.')}</p>
			{/if}
		{/if}
	{/snippet}

	<div class="play">
		{#if loadError}
			<div class="box flat problem" role="alert">
				<p>{loadError}</p>
				<button class="btn small" onclick={load}>{tr('Nochmal', 'Try again')}</button>
			</div>
		{:else if run.waiting}
			<StartGate kind="zip" day={run.today} tone={game.tone} busy={run.busy} onstart={begin} />
		{:else if !puzzle || !rules}
			<div class="loading" aria-busy="true" aria-label={tr('Wird geladen', 'Loading')}><span class="skeleton"></span></div>
		{:else}
			<Board {rules} {path} solution={playing ? null : puzzle.solution} disabled={!playing || run.busy} onchange={change} />
			<p class="message" role="status">
				{#if run.offline}{tr('Keine Verbindung, es geht gleich weiter …', 'No connection, back in a moment …')}{:else}{message ??
					tr(`${path.length} von ${puzzle.size * puzzle.size} Feldern`, `${path.length} of ${puzzle.size * puzzle.size} cells`)}{/if}
			</p>
		{/if}
	</div>
</GameShell>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">{tr('Bestenlisten', 'Leaderboards')}</h2>
				<p class="soft">{tr('Nur vom Server geprüfte Lösungen. Gleichstand: weniger Hinweise, dann wer zuerst fertig war.', 'Only solutions checked by the server. Tie: fewer hints, then whoever finished first.')}</p>
			</div>
			<a class="btn small" href="/bestenliste/#puzzles">{tr('Alle Rekorde →', 'All records →')}</a>
		</div>
		<Leaderboard game="puzzles" tone={game.tone} {refresh} run={view?.run.guest ? view.run.id : null} />
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={73} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">{tr('Deine Statistik', 'Your statistics')}</h2>
				<p class="soft">{tr('Serie, Bestzeit und deine letzten Rätsel', 'Streak, best time and your last puzzles')}</p>
			</div>
		</div>
		<PlayerStats game="puzzles" tone="pink" {refresh} />
	</div>
</section>

<style>
	.play {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 10px;
	}

	.message {
		min-height: 24px;
		margin: 0;
		font-weight: 700;
		text-align: center;
	}

	.loading .skeleton {
		width: min(480px, 88vw);
		aspect-ratio: 1;
	}

	.problem p {
		margin: 0 0 8px;
		font-weight: 600;
	}

	.rules ol {
		display: grid;
		gap: 8px;
		margin: 0 0 12px;
		padding-left: 1.2em;
		font-weight: 600;
	}

	.rules p,
	.small:not(.btn) {
		margin: 0 0 10px;
		font-size: 0.86rem;
		font-weight: 600;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0 2px;
	}

	.note {
		margin: 0 0 10px;
		font-weight: 600;
	}
</style>
