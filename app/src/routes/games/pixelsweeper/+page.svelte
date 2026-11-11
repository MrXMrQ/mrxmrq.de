<script lang="ts">
	import { browser } from '$app/environment';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { tr } from '$lib/i18n';
	import { account, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { getGame } from '$lib/games';
	import DailyHub from '$lib/games/DailyHub.svelte';
	import { DIFFICULTY_NAMES, fmtTime } from '$lib/games/format';
	import GameShell from '$lib/games/GameShell.svelte';
	import Leaderboard from '$lib/games/Leaderboard.svelte';
	import Board from '$lib/games/minesweeper/Board.svelte';
	import { blank, LEVELS, minesLeft, MoveQueue, overlay, type Move } from '$lib/games/minesweeper/logic';
	import PlayerStats from '$lib/games/PlayerStats.svelte';
	import ResultCard from '$lib/games/ResultCard.svelte';
	import { GameRun, Ticker } from '$lib/games/run.svelte';
	import Stat from '$lib/games/Stat.svelte';
	import type { MinesweeperPuzzle, RunView } from '$lib/games/types';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('pixelsweeper')!;
	const LEVEL_IDS = Object.keys(LEVELS);
	const ticker = new Ticker();

	// as on Sudoku: the address says what is on the board (`?play=daily` or a level), so a reload stays
	// there; without it the choice is shown, unless today's board is going (`?play=choice` shows it then)
	const wanted = $derived(browser ? page.url.searchParams.get('play') : null);
	const choice = $derived(wanted === 'daily' || LEVEL_IDS.includes(wanted ?? '') ? wanted : null);
	const mode = $derived(choice && choice !== 'daily' ? 'free' : 'daily');
	// only a click starts the daily clock; a free game starts with its first click on the board
	let clicked = false;

	const initial = new GameRun<MinesweeperPuzzle>('pixelsweeper', 'daily');
	let run = $state(initial);
	const continuing = $derived(!choice && wanted !== 'choice' && run.view?.run.status === 'playing');

	let pending = $state<Move[]>([]);
	let queue = makeQueue(initial);
	/** the first click of a free game, while it draws the board on the server */
	let first = $state<Move | null>(null);
	let starting: Promise<void> | null = null;
	/** "Neues Spiel": a covered board again, the next click starts a new run */
	let fresh = $state(false);
	let flagging = $state(false);
	let message = $state<string | null>(null);
	let loadError = $state<string | null>(null);
	let confirmGiveUp = $state(false);
	let refresh = $state(0);

	const view = $derived(fresh ? null : run.view);
	const level = $derived(run.difficulty ?? view?.puzzle.difficulty ?? 'easy');
	// a free game shows the covered board of its level before the first click
	const puzzle = $derived(view?.puzzle ?? (mode === 'free' ? (run.blank ?? blank(level)) : null));
	const playing = $derived(view ? view.run.status === 'playing' : mode === 'free');
	const cells = $derived(puzzle ? overlay(puzzle.cells, puzzle.width, puzzle.height, first ? [first, ...pending] : pending) : '');
	const left = $derived(puzzle ? minesLeft(cells, puzzle.mines) : 0);

	useFooter(() => ({
		links: [
			{ href: '#game-title', label: tr('Spiel', 'Game') },
			{ href: '#bestenlisten', label: tr('Bestenlisten', 'Leaderboards') },
			{ href: '#statistik', label: tr('Statistik', 'Statistics') }
		]
	}));

	$effect(() => ticker.start());

	/** Moves go to the run they were made on, also if the page has moved on meanwhile. */
	function makeQueue(target: GameRun<MinesweeperPuzzle>) {
		return new MoveQueue(
			async (moves) => {
				if (starting) await starting;
				if (!target.view || target.view.run.status !== 'playing') return;
				const res = await target.act('sweep', { moves });
				if (res.run.status !== 'playing') refresh++;
			},
			(next) => {
				if (target === run) pending = next;
			},
			(err) => {
				if (target === run) message = errorText(err);
			}
		);
	}

	async function load() {
		const current = run;
		const start = clicked && current.mode === 'daily';
		clicked = false;
		loadError = null;
		try {
			const next: RunView<MinesweeperPuzzle> | null = start ? await current.start() : await current.peek();
			if (current !== run) return;
			// an address alone never starts the daily: without a run it leads to the choice
			if (!next && choice === 'daily') goto('/games/pixelsweeper/', { replaceState: true });
			if (continuing) goto('/games/pixelsweeper/?play=daily', { replaceState: true });
		} catch (err) {
			loadError = errorText(err);
		}
	}

	function open(next: string | null) {
		const free = !!next && next !== 'daily';
		run = new GameRun<MinesweeperPuzzle>('pixelsweeper', free ? 'free' : 'daily', free ? next : null);
		queue = makeQueue(run);
		pending = [];
		first = null;
		fresh = false;
		message = null;
		confirmGiveUp = false;
		load();
	}

	function play(next: string) {
		clicked = true;
		if (next === choice) load();
		else goto(`/games/pixelsweeper/?play=${next}`);
	}

	// once it is known who is playing, and again after logging in or out
	$effect(() => {
		if (!account.ready) return;
		void account.user?.name;
		const next = choice;
		untrack(() => open(next));
	});

	function onmove(move: Move) {
		message = null;
		confirmGiveUp = false;
		if (mode === 'free' && !view) {
			// the first click always opens: the board is drawn around it, nothing to flag yet
			if (!starting) starting = begin(Number(move.slice(1)));
			return;
		}
		queue.push(move);
	}

	async function begin(cell: number) {
		const current = run;
		first = `r${cell}`;
		try {
			const res = await current.start({ reveal: cell, new: true });
			if (current === run) fresh = false;
			if (res.run.status !== 'playing') refresh++;
		} catch (err) {
			message = errorText(err);
		}
		first = null;
		starting = null;
	}

	function again() {
		queue.clear();
		fresh = true;
		message = null;
		confirmGiveUp = false;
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
	<title>Pixelsweeper · Games · mrxmrq</title>
	<meta name="description" content={tr(
			'Jeden Tag ein Minenfeld für alle, lösbar ohne Raten, und freie Spiele von leicht bis schwer. Mit Serien, Bestenlisten und Statistik.',
			'A minefield for everyone every day, solvable without guessing, and free games from easy to hard. With streaks, leaderboards and statistics.'
		)} />
</svelte:head>

{#if !choice}
<GameShell {game} eyebrow={tr('Spiel wählen', 'Choose a game')} start>
	{#if loadError}
		<div class="box flat problem" role="alert">
			<p>{loadError}</p>
			<button class="btn small" onclick={() => load()}>{tr('Nochmal', 'Try again')}</button>
		</div>
	{:else if continuing || (!run.view && !run.waiting)}
		<div class="loading" aria-busy="true" aria-label={tr('Wird geladen', 'Loading')}><span class="skeleton"></span></div>
	{:else}
		{@const daily = LEVELS[run.view?.puzzle.difficulty ?? run.level ?? 'easy']}
		<DailyHub
			{run}
			kind="minesweeper"
			shape={{ columns: daily.width, rows: daily.height }}
			tone={game.tone}
			freeTitle={tr('Freies Spiel', 'Free game')}
			freeText={tr('Jederzeit, so oft du willst. Der erste Klick ist nie eine Mine, und auch hier musst du nie raten.', 'Any time, as often as you like. The first click is never a mine, and here too you never have to guess.')}
			lostText={tr('Mine erwischt. Morgen gibt es ein neues Feld.', 'Hit a mine. There’s a new field tomorrow.')}
			levels={LEVEL_IDS.map((id) => ({ id, detail: `${LEVELS[id].width}×${LEVELS[id].height} · ${LEVELS[id].mines}` }))}
			onplay={play}
		>
			{#snippet board(today)}
				<Board width={today.puzzle.width} height={today.puzzle.height} cells={today.puzzle.cells} disabled onmove={() => {}} />
			{/snippet}
		</DailyHub>
	{/if}
</GameShell>
{:else}
<GameShell
	{game}
	eyebrow={mode === 'daily' ? `${tr('Tagesrätsel', 'Daily puzzle')}${puzzle?.number ? ` #${puzzle.number}` : ''}` : tr('Freies Spiel', 'Free game')}
>
	{#snippet status()}
		{#if puzzle}
			<Stat label={tr('Stufe', 'Level')} value={DIFFICULTY_NAMES[puzzle.difficulty] ?? puzzle.difficulty} />
			<Stat label={tr('Minen', 'Mines')} value={left} tone={left < 0 ? 'redstone' : undefined} />
			<Stat label={tr('Zeit', 'Time')} value={fmtTime(view ? run.elapsed(ticker.now) : 0, false)} />
			{#if view?.streak}
				<Stat label={tr('Serie', 'Streak')} value={view.streak.current} tone={view.streak.current ? 'gold' : undefined} />
			{:else}
				<Stat label={tr('Klicks', 'Clicks')} value={view?.run.attempts ?? 0} />
			{/if}
		{/if}
	{/snippet}

	{#snippet aside()}
		<a class="back" href="/games/pixelsweeper/?play=choice">{tr('← Zur Auswahl', '← Back to the choice')}</a>

		{#if view && puzzle && !playing}
			{@const won = view.run.status === 'won'}
			<ResultCard
				reward={view.reward}
				solved={won}
				title={won
					? tr(`${DIFFICULTY_NAMES[puzzle.difficulty]} geschafft`, `${DIFFICULTY_NAMES[puzzle.difficulty]} cleared`)
					: view.run.mistakes
						? tr('Mine erwischt', 'Hit a mine')
						: tr('Aufgegeben', 'Given up')}
				figures={[
					{ label: tr('Zeit', 'Time'), value: fmtTime(view.run.durationMs) },
					{ label: tr('Klicks', 'Clicks'), value: String(view.run.attempts ?? 0) },
					{ label: tr('Minimum', 'Minimum'), value: String(puzzle.bbbv ?? '–') },
					{ label: tr('Markiert', 'Flagged'), value: `${puzzle.found ?? 0}/${puzzle.mines}` }
				]}
				untilNext={mode === 'daily' ? run.untilNext(ticker.now) : undefined}
			>
				<p class="note">
					{#if won}
						{tr(
							'Minimum: so wenige Klicks braucht dieses Feld ohne Flaggen mindestens.',
							'Minimum: the fewest clicks this field needs without flags.'
						)}
					{:else if view.run.mistakes > 1}
						{tr(`${view.run.mistakes} Minen sind hochgegangen: eine Flagge stand falsch.`, `${view.run.mistakes} mines went off: a flag was wrong.`)}
					{:else}
						{tr('Jetzt siehst du, wo die Minen lagen.', 'Now you can see where the mines were.')}
					{/if}
				</p>
				{#if mode === 'free'}
					<button class="btn small" data-tone={game.tone} onclick={again}>{tr('Neues Spiel', 'New game')}</button>
				{/if}
			</ResultCard>
		{:else if puzzle}
			<div class="actions">
				{#if mode === 'free'}
					<button class="btn small" disabled={!view} onclick={again}>{tr('Neues Spiel', 'New game')}</button>
				{:else}
					<button class="btn small" disabled={run.busy} onclick={giveUp}>{confirmGiveUp ? tr('Wirklich?', 'Really?') : tr('Aufgeben', 'Give up')}</button>
				{/if}
			</div>
			<p class="hint soft">
				{mode === 'free' && !view
					? tr('Der erste Klick ist nie eine Mine. Die Zeit läuft ab dem ersten Klick.', 'The first click is never a mine. The time runs from the first click.')
					: tr('Jede Zahl sagt, wie viele Minen um sie herum liegen. Das Feld ist ohne Raten lösbar.', 'Every number tells how many mines lie around it. The field can be solved without guessing.')}
				{tr(
					'Klick öffnet, Rechtsklick oder langes Drücken setzt eine Flagge, ein Klick auf eine Zahl mit allen Flaggen öffnet den Rest drumherum. Tastatur: Pfeile, Enter, F.',
					'Click opens, right click or a long press places a flag, a click on a number with all its flags opens the rest around it. Keyboard: arrows, Enter, F.'
				)}
			</p>
		{/if}
	{/snippet}

	<div class="play">
		{#if loadError}
			<div class="box flat problem" role="alert">
				<p>{loadError}</p>
				<button class="btn small" onclick={() => load()}>{tr('Nochmal', 'Try again')}</button>
			</div>
		{:else if !puzzle}
			<div class="loading" aria-busy="true" aria-label={tr('Wird geladen', 'Loading')}><span class="skeleton"></span></div>
		{:else}
			{#if playing}
				<div class="tools" role="group" aria-label={tr('Was ein Tippen tut', 'What a tap does')}>
					<button class="btn small" data-tone={flagging ? undefined : game.tone} aria-pressed={!flagging} onclick={() => (flagging = false)}>
						{tr('Aufdecken', 'Open')}
					</button>
					<button class="btn small" data-tone={flagging ? 'redstone' : undefined} aria-pressed={flagging} onclick={() => (flagging = true)}>
						{tr('Flagge', 'Flag')}
					</button>
				</div>
			{/if}
			<Board
				width={puzzle.width}
				height={puzzle.height}
				{cells}
				{flagging}
				disabled={!playing}
				start={mode === 'daily' && view && !view.run.attempts ? puzzle.start : null}
				{onmove}
			/>
			<p class="message" role="status">
				{#if run.offline}{tr('Keine Verbindung, es geht gleich weiter …', 'No connection, back in a moment …')}{:else}{message ?? ''}{/if}
			</p>
		{/if}
	</div>
</GameShell>
{/if}

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">{tr('Bestenlisten', 'Leaderboards')}</h2>
				<p class="soft">{tr('Das Tagesfeld nach Zeit und nach Klicks, freie Spiele je Stufe und wer die meisten Minen markiert hat.', 'The daily field by time and by clicks, free games per level and who has flagged the most mines.')}</p>
			</div>
			<a class="btn small" href="/bestenliste/#pixelsweeper">{tr('Alle Rekorde →', 'All records →')}</a>
		</div>
		<Leaderboard game="pixelsweeper" tone={game.tone} {refresh} run={view?.run.guest ? view.run.id : null} />
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={81} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">{tr('Deine Statistik', 'Your statistics')}</h2>
				<p class="soft">{tr('Tagesfeld-Serie, alle Spiele zusammen und deine Zeiten je Stufe', 'Daily streak, all games together and your times per level')}</p>
			</div>
		</div>
		<PlayerStats game="pixelsweeper" tone={game.tone} {refresh}>
			{#snippet extra(stats)}
				{#if stats.minesweeper}
					{@const all = stats.minesweeper}
					<h3 class="eyebrow all-h" use:reveal>{tr('Alle Spiele', 'All games')}</h3>
					<div class="grid tiles">
						<StatTile
							label={tr('Gewonnen', 'Won')}
							value={all.won}
							hint={all.winRate == null
								? tr('noch nicht gespielt', 'not played yet')
								: tr(`von ${all.played}, ${all.winRate} %`, `of ${all.played}, ${all.winRate}%`)}
							icon="trophy"
							tone="grass"
							i={0}
						/>
						<StatTile
							label={tr('Verloren', 'Lost')}
							value={all.lost}
							hint={all.abandoned ? tr(`dazu ${all.abandoned} abgebrochen`, `plus ${all.abandoned} abandoned`) : tr('auf eine Mine getreten', 'stepped on a mine')}
							icon="skull"
							tone="redstone"
							i={1}
						/>
						<StatTile label={tr('Minen entdeckt', 'Mines found')} value={all.found} hint={tr('richtig markiert', 'flagged right')} icon="flag" tone="gold" i={2} />
						<StatTile label={tr('Explodiert', 'Went off')} value={all.exploded} hint={tr('ausgelöste Minen', 'mines set off')} icon="mine" tone="lava" i={3} />
						<StatTile
							label={tr('Spielzeit', 'Time played')}
							text={fmtTime(all.totalMs, false)}
							hint={tr(`Schnitt je Sieg ${fmtTime(all.averageMs)}`, `average win ${fmtTime(all.averageMs)}`)}
							icon="clock"
							tone="sky"
							size="medium"
							i={4}
						/>
					</div>
					<div class="box flat levels" use:reveal>
						<h3 class="eyebrow">{tr('Je Stufe, Tagesfelder und freie Spiele', 'Per level, daily and free')}</h3>
						<table>
							<thead>
								<tr><th>{tr('Stufe', 'Level')}</th><th>{tr('Gewonnen', 'Won')}</th><th>{tr('Bestzeit', 'Best time')}</th><th>{tr('Schnitt', 'Average')}</th></tr>
							</thead>
							<tbody>
								{#each LEVEL_IDS as l (l)}
									{@const s = all.levels[l]}
									<tr>
										<th scope="row">{DIFFICULTY_NAMES[l]}</th>
										<td class="num">{s.won}/{s.played}</td>
										<td class="num">{fmtTime(s.bestMs)}</td>
										<td class="num">{fmtTime(s.averageMs)}</td>
									</tr>
								{/each}
							</tbody>
						</table>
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

	.tools {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 0 2px;
	}

	.message {
		min-height: 24px;
		margin: 0;
		font-weight: 700;
		text-align: center;
	}

	.loading .skeleton {
		width: min(560px, 88vw);
		aspect-ratio: 1;
	}

	.problem {
		max-width: min(480px, 100%);
	}

	.problem p {
		margin: 0 0 8px;
		font-weight: 600;
	}

	.back {
		display: inline-block;
		margin-bottom: 14px;
		font-weight: 800;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0 2px;
	}

	.hint {
		margin: 8px 0 0;
		font-size: 0.82rem;
		font-weight: 600;
	}

	@media (max-height: 800px) and (min-width: 1100px) {
		.back {
			margin-bottom: 8px;
		}
	}

	.note {
		margin: 0 0 10px;
		font-weight: 600;
	}

	.all-h {
		margin: 28px 0 12px;
	}

	.tiles {
		--min: 200px;
	}

	.levels {
		max-width: 620px;
		margin-top: 20px;
	}

	table {
		width: 100%;
		border-collapse: collapse;
	}

	th,
	td {
		padding: 8px 6px;
		text-align: left;
		border-top: 2px solid color-mix(in srgb, currentColor 14%, transparent);
	}

	thead th {
		border-top: 0;
		font-size: 0.75rem;
		text-transform: uppercase;
		opacity: 0.7;
	}

	td.num {
		text-align: right;
	}
</style>
