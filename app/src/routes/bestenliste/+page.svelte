<script lang="ts">
	import { tr } from '$lib/i18n';
	import { account, api } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { GAMES, gameHref, type Game } from '$lib/games';
	import Leaderboard from '$lib/games/Leaderboard.svelte';
	import { DIFFICULTY_NAMES, fmtShortDay, fmtTime } from '$lib/games/format';
	import type { BoardData, BoardRow } from '$lib/games/types';
	import { st } from '$lib/server-text';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/**
	 * The records of all days: one tile per game with its record holder and the two runners-up,
	 * then a band per game with its "Allzeit" boards (from boards.py, like on the game pages).
	 */
	interface GameRecord {
		game: Game;
		/** the board whose first row is the record */
		board: string;
		/** the figure of a row that makes the record (time or points) */
		value: (row: BoardRow) => string;
		/** what the figure counts, when it is not a time */
		unit?: () => string;
		/** what else a row says: tries, level, hints, length of the round */
		detail: (row: BoardRow) => string;
	}

	const game = (id: string) => GAMES.find((g) => g.id === id)!;
	const count = (n: unknown, one: [string, string], many: [string, string]) =>
		n === 1 ? tr(...one) : tr(`${n ?? 0} ${many[0]}`, `${n ?? 0} ${many[1]}`);

	const RECORDS: GameRecord[] = [
		{
			game: game('wordle'),
			board: 'wordle-alltime',
			value: (r) => fmtTime(r.time as number),
			detail: (r) => count(r.attempts, ['1 Versuch', '1 guess'], ['Versuche', 'guesses'])
		},
		{
			game: game('sudoku'),
			board: 'sudoku-alltime',
			value: (r) => fmtTime(r.time as number),
			detail: (r) => DIFFICULTY_NAMES[String(r.level)] ?? ''
		},
		{
			game: game('puzzles'),
			board: 'puzzles-alltime',
			value: (r) => fmtTime(r.time as number),
			detail: (r) => (r.hints ? count(r.hints, ['1 Hinweis', '1 hint'], ['Hinweise', 'hints']) : tr('ohne Hinweis', 'no hints'))
		},
		{
			game: game('pixelsweeper'),
			board: 'pixelsweeper-alltime',
			value: (r) => fmtTime(r.time as number),
			detail: (r) => DIFFICULTY_NAMES[String(r.level)] ?? ''
		},
		{
			game: game('snake'),
			board: 'snake-score',
			value: (r) => String(r.score ?? 0),
			unit: () => tr('Punkte', 'points'),
			detail: (r) => tr(`${fmtTime(r.time as number, false)} gespielt`, `${fmtTime(r.time as number, false)} played`)
		}
	];

	let boards = $state<Record<string, BoardData | null | undefined>>({});

	// again after logging in or out: the own place comes with the session
	$effect(() => {
		void account.user;
		for (const record of RECORDS) {
			api<BoardData>(`games/boards/${record.board}`)
				.then((res) => {
					boards[record.board] = res;
				})
				.catch(() => {
					boards[record.board] = null;
				});
		}
	});

	/** the viewer's own row, when it is not one of the three on the tile */
	function mine(data: BoardData): BoardRow | null {
		const row = data.me ?? data.rows.find((r) => r.me) ?? null;
		return row && row.rank > 3 ? row : null;
	}

	useFooter(() => ({
		links: RECORDS.map((r) => ({ href: `#${r.game.id}`, label: r.game.name }))
	}));
</script>

<svelte:head>
	<title>{tr('Bestenliste', 'Leaderboard')} · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Die Allzeit-Rekorde von Wordle, Sudoku, Logikrätsel, Pixelsweeper und Snake: wer am schnellsten gelöst hat und wer am häufigsten.',
			'The all-time records of Wordle, Sudoku, logic puzzles, Pixelsweeper and Snake: who solved fastest and who solved most often.'
		)}
	/>
</svelte:head>

<McHero
	tone="emerald"
	eyebrow={tr('Bestenliste · Allzeit', 'Leaderboard · All time')}
	title={tr('Rekorde', 'Records')}
	lead={tr(
		'Wer war jemals am schnellsten? Die Rekorde der Tagesrätsel über alle Tage, dazu wer am häufigsten gelöst hat und der Highscore von Snake.',
		'Who was ever the fastest? The records of the daily puzzles over all days, plus who solved most often and the Snake high score.'
	)}
>
	{#if !account.user}
		<p class="hero-note">
			{tr('Rekorde zählen mit Konto.', 'Records count with an account.')}
			<a href="/account/">{tr('Anmelden oder registrieren →', 'Sign in or sign up →')}</a>
		</p>
	{/if}
</McHero>

<section class="band teeth" data-band="night" aria-labelledby="records-h">
	<BandDeco stars seed={31} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="records-h" class="h-band">{tr('Rekordhalter', 'Record holders')}</h2>
				<p class="soft">{tr('Die Schnellsten aller Zeiten, je Spiel', 'The fastest of all time, per game')}</p>
			</div>
		</div>
		<div class="grid records">
			{#each RECORDS as record, i (record.board)}
				{@const data = boards[record.board]}
				{@const top = data?.rows.slice(0, 3) ?? []}
				<a class="box record" data-tone={record.game.tone} href="#{record.game.id}" style:--i={i % 4} use:reveal>
					<span class="label">
						<PixelIcon name={record.game.icon} size={16} />
						{record.game.name}
					</span>
					{#if data === undefined}
						<span class="skeleton big"></span>
						<span class="skeleton line"></span>
					{:else if !top.length}
						<span class="top">
							<span class="kicker">{tr('Rekord', 'Record')}</span>
							<strong class="value num">–</strong>
							<span class="holder">{data ? tr('Noch frei. Hol ihn dir!', 'Still open. Go and take it!') : tr('Gerade nicht erreichbar.', 'Not available right now.')}</span>
						</span>
					{:else}
						{@const own = mine(data!)}
						<span class="top">
							<span class="kicker">{tr('Rekord', 'Record')}</span>
							<strong class="value num" class:long={record.value(top[0]).length > 7}>
								<span>{record.value(top[0])}</span>
								{#if record.unit}<small>{record.unit()}</small>{/if}
							</strong>
							<span class="holder">
								<span class="rank num">1</span>
								<span class="name">{st(top[0].name)}</span>
								{#if top[0].me}<span class="tag">{tr('Du', 'You')}</span>{/if}
							</span>
							<span class="detail">
								{[record.detail(top[0]), top[0].day ? fmtShortDay(top[0].day) : ''].filter(Boolean).join(' · ')}
							</span>
						</span>
						{#if top.length > 1 || own}
							<span class="panel">
								{#if top.length > 1}
									<ol class="runners" start="2">
										{#each top.slice(1) as row (row.rank)}
											<li>
												<span class="rank num">{row.rank}</span>
												<span class="who">
													<span class="name">{st(row.name)}</span>
													{#if row.me}<span class="tag">{tr('Du', 'You')}</span>{/if}
												</span>
												<span class="num">{record.value(row)}</span>
											</li>
										{/each}
									</ol>
								{/if}
								{#if own}
									<span class="own">
										<span>{tr(`Dein Platz: ${own.rank}`, `Your place: ${own.rank}`)}</span>
										<span class="num">{record.value(own)}</span>
									</span>
								{/if}
							</span>
						{/if}
					{/if}
				</a>
			{/each}
		</div>
	</div>
</section>

{#each RECORDS as record, i (record.board)}
	<section id={record.game.id} class="band teeth" data-tone={record.game.tone} aria-labelledby="{record.game.id}-h">
		<BandDeco seed={32 + i} count={4} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="{record.game.id}-h" class="h-band">{record.game.name}</h2>
					<p class="soft">
						{record.game.id === 'snake'
							? tr('Bester Wert je Spieler aus allen Runden', 'Best value per player from all rounds')
							: tr('Schnellste Lösung je Spieler und die meisten gelösten Tage', 'Fastest solve per player and the most days solved')}
					</p>
				</div>
				<a class="btn small" href={gameHref(record.game.id)}>{tr('Spielen →', 'Play →')}</a>
			</div>
			<Leaderboard game={record.game.id} tone={record.game.tone} only="Allzeit" />
		</div>
	</section>
{/each}

<style>
	.hero-note {
		margin: 18px 0 0;
		font-weight: 700;
	}

	.hero-note a {
		color: inherit;
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	/* two tiles a row on desktop: the record left, places 2 and 3 and the own place right */
	.records {
		--min: 420px;
		gap: 24px 20px;
	}

	/* an odd one out at the end takes the whole row */
	.record:last-child:nth-child(odd) {
		grid-column: 1 / -1;
	}

	.record {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 12px 24px;
		min-width: 0;
	}

	.record > .label {
		flex-basis: 100%;
	}

	.top {
		display: flex;
		flex: 1 1 200px;
		flex-direction: column;
		gap: 8px;
		min-width: 0;
	}

	.label {
		display: flex;
		align-items: center;
		gap: 8px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
	}

	/* sharp Monocraft steps (see --pix-N in layout.css) */
	.value {
		display: flex;
		align-items: baseline;
		gap: 10px;
		margin-top: 6px;
		font-size: var(--pix-4);
		font-weight: 400;
		line-height: 1;
		white-space: nowrap;
	}

	.value.long {
		font-size: var(--pix-3);
		line-height: 28px;
	}

	.value small {
		font-family: var(--font-body);
		font-size: 0.95rem;
		font-weight: 800;
		line-height: 1;
		text-transform: uppercase;
	}

	@media (min-width: 760px) {
		.value {
			font-size: var(--pix-5);
			line-height: 46px;
		}

		.value.long {
			font-size: var(--pix-4);
			line-height: 1;
		}
	}

	/* small label above the record, so the split "record / runners-up" is clear at once */
	.kicker {
		margin-top: 4px;
		font-size: 0.75rem;
		font-weight: 800;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		opacity: 0.8;
	}

	.holder {
		display: flex;
		align-items: center;
		gap: 8px;
		min-width: 0;
		font-size: 1.05rem;
		font-weight: 800;
	}

	.name {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.detail {
		font-size: 0.9rem;
		font-weight: 650;
		opacity: 0.85;
	}

	/* on the tone, which stays bright in both themes: fixed light colours, not --white */
	.tag {
		flex: none;
		padding: 1px 6px;
		background: var(--night);
		color: #fff6e0;
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	/* the runners-up and the own place on a light panel inside the tile */
	.panel {
		display: flex;
		flex: 1 1 220px;
		flex-direction: column;
		min-width: 0;
		padding: 6px 10px;
		background: rgb(255 255 255 / 0.55);
		box-shadow: 0 0 0 2px rgb(0 0 0 / 0.12);
		margin-inline: 2px;
		margin-bottom: 2px;
	}

	.runners {
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.runners li {
		display: grid;
		grid-template-columns: 1.75rem minmax(0, 1fr) auto;
		align-items: center;
		gap: 8px;
		min-height: 34px;
		font-weight: 700;
	}

	.runners li + li {
		border-top: 2px solid rgb(0 0 0 / 0.1);
	}

	.who {
		display: flex;
		align-items: center;
		gap: 6px;
		min-width: 0;
	}

	.own {
		display: flex;
		justify-content: space-between;
		gap: 8px;
		padding-top: 6px;
		margin-top: 2px;
		border-top: 2px dashed rgb(0 0 0 / 0.25);
		font-size: 0.9rem;
		font-weight: 800;
	}

	.runners:has(+ .own) {
		padding-bottom: 2px;
	}

	.panel > .own:first-child {
		padding-top: 0;
		margin-top: 0;
		border-top: 0;
	}

	/* medals as on the boards: gold, silver, bronze with a Minecraft bevel */
	.rank {
		--medal: #ffd83f;
		flex: none;
		min-width: 1.75rem;
		text-align: center;
		line-height: 24px;
		background: var(--medal);
		color: var(--on-tone);
		box-shadow:
			inset 0 2px 0 rgb(255 255 255 / 0.55),
			inset 0 -2px 0 rgb(0 0 0 / 0.22),
			0 0 0 2px var(--night);
		margin-inline: 2px;
	}

	.runners li:nth-child(1) .rank {
		--medal: #e4e8ef;
	}

	.runners li:nth-child(2) .rank {
		--medal: #e8a064;
	}

	.skeleton.big {
		height: 46px;
		margin-top: 6px;
	}

	.skeleton.line {
		height: 18px;
	}
</style>
