<script lang="ts">
	import { account, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { getGame } from '$lib/games';
	import { fmtTime } from '$lib/games/format';
	import GameShell from '$lib/games/GameShell.svelte';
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
			{ href: '#game-title', label: 'Rätsel' },
			{ href: '#bestenlisten', label: 'Bestenlisten' },
			{ href: '#statistik', label: 'Statistik' }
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
			message = 'Der nächste Abschnitt ist eingezeichnet.';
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
	<title>Logikrätsel · Games · mrxmrq</title>
	<meta name="description" content="Zip: jeden Tag ein Pfad-Rätsel für alle. Ein Weg durch jedes Feld, die Zahlen der Reihe nach." />
</svelte:head>

<GameShell {game} eyebrow={puzzle ? `Zip #${puzzle.number}` : 'Zip'}>
	{#snippet status()}
		{#if view && puzzle}
			<Stat label="Raster" value="{puzzle.size}×{puzzle.size}" />
			<Stat label="Zeit" value={fmtTime(run.elapsed(ticker.now), false)} />
			<Stat label="Hinweise" value={view.run.hints} />
			{#if view.streak}<Stat label="Serie" value={view.streak.current} tone="gold" />{/if}
		{/if}
	{/snippet}

	{#snippet aside()}
		{#if view && puzzle && !playing}
			<ResultCard
				solved={view.run.status === 'won'}
				title={view.run.status === 'won' ? 'Pfad gefunden' : 'Aufgegeben'}
				figures={[
					{ label: 'Zeit', value: fmtTime(view.run.durationMs) },
					{ label: 'Hinweise', value: String(view.run.hints) },
					...(view.streak ? [{ label: 'Serie', value: String(view.streak.current) }] : [])
				]}
				share={view.run.status === 'won'
					? `mrxmrq Zip #${puzzle.number} ✓ ${fmtTime(view.run.durationMs, false)}${view.run.hints ? ` · ${view.run.hints} Hinweise` : ''}`
					: undefined}
				untilNext={run.untilNext(ticker.now)}
			>
				{#if view.run.status !== 'won'}<p class="note">Die Lösung ist jetzt eingezeichnet.</p>{/if}
			</ResultCard>
		{:else}
			<section class="rules" aria-labelledby="rules-h">
				<h2 id="rules-h" class="eyebrow">So geht's</h2>
				<ol>
					<li>Zieh einen Pfad, der <strong>jedes Feld genau einmal</strong> besucht.</li>
					<li>Er beginnt bei <strong>1</strong> und läuft die Zahlen <strong>der Reihe nach</strong> ab.</li>
					<li>Er endet auf der höchsten Zahl. <strong>Wände</strong> kann er nicht queren.</li>
				</ol>
				<p class="soft">Zurück über den Pfad zieht ihn zurück. Tastatur: Pfeile und Rücktaste.</p>
			</section>
			{#if puzzle}
				<div class="actions">
					<button class="btn small" disabled={!playing || !path.length} onclick={() => change(path.slice(0, -1))}>Zurück</button>
					<button class="btn small" disabled={!playing || !path.length} onclick={() => change([])}>Neu anfangen</button>
					<button class="btn small" data-tone="pink" disabled={!playing || run.busy} onclick={hint}>Hinweis</button>
					<button class="btn small" disabled={!playing || run.busy} onclick={giveUp}>{confirmGiveUp ? 'Wirklich?' : 'Aufgeben'}</button>
				</div>
				<p class="soft small">Ein Hinweis zeichnet den nächsten Abschnitt ein und wird gezählt.</p>
			{/if}
		{/if}
	{/snippet}

	<div class="play">
		{#if loadError}
			<div class="box flat problem" role="alert">
				<p>{loadError}</p>
				<button class="btn small" onclick={load}>Nochmal</button>
			</div>
		{:else if !puzzle || !rules}
			<div class="loading" aria-busy="true" aria-label="Wird geladen"><span class="skeleton"></span></div>
		{:else}
			<Board {rules} {path} solution={playing ? null : puzzle.solution} disabled={!playing || run.busy} onchange={change} />
			<p class="message" role="status">
				{#if run.offline}Keine Verbindung, es geht gleich weiter …{:else}{message ?? `${path.length} von ${puzzle.size * puzzle.size} Feldern`}{/if}
			</p>
		{/if}
	</div>
</GameShell>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">Bestenlisten</h2>
				<p class="soft">Nur vom Server geprüfte Lösungen. Gleichstand: weniger Hinweise, dann wer zuerst fertig war.</p>
			</div>
		</div>
		<Leaderboard game="puzzles" tone={game.tone} {refresh} run={view?.run.guest ? view.run.id : null} />
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={73} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">Deine Statistik</h2>
				<p class="soft">Serie, Bestzeit und deine letzten Rätsel</p>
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
	.small {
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
