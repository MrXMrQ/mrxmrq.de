<script lang="ts">
	import { tr } from '$lib/i18n';
	import { account, api, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { getGame } from '$lib/games';
	import { fmtTime } from '$lib/games/format';
	import GameShell from '$lib/games/GameShell.svelte';
	import Leaderboard from '$lib/games/Leaderboard.svelte';
	import PlayerStats from '$lib/games/PlayerStats.svelte';
	import ResultCard from '$lib/games/ResultCard.svelte';
	import { GameRun } from '$lib/games/run.svelte';
	import { draw, fit } from '$lib/games/snake/draw';
	import { COMBO_APPLES, COMBO_TICKS, encode, Game, OPPOSITE, SUPER_POINTS, tickMs, type Dir } from '$lib/games/snake/engine';
	import Stat from '$lib/games/Stat.svelte';
	import type { GameStats, RunView, SnakePuzzle } from '$lib/games/types';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('snake')!;
	const run = new GameRun<SnakePuzzle>('snake', 'endless');
	const LOCAL_BEST = 'snake:best';
	// longest catch-up after a stutter, so a slow frame never fast-forwards the snake
	const MAX_LAG = 250;

	type Phase = 'ready' | 'starting' | 'running' | 'paused' | 'over';
	let phase = $state<Phase>('ready');
	let score = $state(0);
	let apples = $state(0);
	let supers = $state(0);
	/** apples of the running combo (0 once it is too late for the next one), or 'super' */
	let combo = $state<number | 'super'>(0);
	let duration = $state(0);
	let best = $state<number | null>(null);
	let message = $state<string | null>(null);
	let saved = $state<'counted' | 'local' | 'failed' | null>(null);
	let refresh = $state(0);
	let canvas = $state<HTMLCanvasElement>();

	// the round itself is plain JS: it changes every few milliseconds
	let current: Game | null = null;
	let inputs: [number, Dir][] = [];
	let queue: Dir[] = [];
	let lag = 0;
	let last = 0;
	let frame = 0;

	useFooter(() => ({
		links: [
			{ href: '#game-title', label: tr('Spiel', 'Game') },
			{ href: '#bestenlisten', label: tr('Bestenlisten', 'Leaderboards') },
			{ href: '#statistik', label: tr('Statistik', 'Statistics') }
		]
	}));

	function readLocalBest() {
		try {
			return Number(localStorage.getItem(LOCAL_BEST)) || null;
		} catch {
			return null;
		}
	}

	// best score: the account's from the server, a guest's from this browser
	$effect(() => {
		void refresh;
		if (!account.ready) return;
		if (!account.user) {
			best = readLocalBest();
			return;
		}
		api<GameStats>('games/snake/stats')
			.then((s) => (best = s.snake?.bestScore ?? null))
			.catch(() => (best = null));
	});

	// drawn again on resize and when the theme changes (the field has a light and a dark look)
	$effect(() => {
		if (canvas) draw(canvas, current);
		const redraw = () => canvas && draw(canvas, current);
		const resize = () => {
			if (!canvas) return;
			fit(canvas);
			draw(canvas, current);
		};
		addEventListener('resize', resize);
		const scheme = matchMedia('(prefers-color-scheme: dark)');
		scheme.addEventListener('change', redraw);
		const theme = new MutationObserver(() => requestAnimationFrame(redraw));
		theme.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
		return () => {
			removeEventListener('resize', resize);
			scheme.removeEventListener('change', redraw);
			theme.disconnect();
		};
	});

	// a hidden tab pauses the game
	$effect(() => {
		const hide = () => document.visibilityState === 'hidden' && phase === 'running' && (phase = 'paused');
		document.addEventListener('visibilitychange', hide);
		return () => {
			document.removeEventListener('visibilitychange', hide);
			cancelAnimationFrame(frame);
		};
	});

	async function begin() {
		if (phase === 'starting' || phase === 'running') return;
		message = null;
		saved = null;
		let seed: number;
		if (account.user) {
			phase = 'starting';
			try {
				seed = (await run.start()).puzzle.seed;
			} catch (err) {
				message = errorText(err);
				phase = 'ready';
				return;
			}
		} else {
			seed = crypto.getRandomValues(new Uint32Array(1))[0] || 1;
		}
		current = new Game(seed);
		inputs = [];
		queue = [];
		show(current);
		resume();
	}

	function resume() {
		phase = 'running';
		lag = 0;
		last = performance.now();
		cancelAnimationFrame(frame);
		frame = requestAnimationFrame(loop);
	}

	function loop(now: number) {
		const g = current;
		if (!g || phase !== 'running') return;
		lag = Math.min(lag + now - last, MAX_LAG);
		last = now;
		while (lag >= tickMs(g.apples)) {
			lag -= tickMs(g.apples);
			const turn = queue.shift();
			const turns = turn && turn !== g.direction && turn !== OPPOSITE[g.direction];
			if (turns) inputs.push([g.ticks, turn]);
			if (!g.step(turns ? turn : null)) {
				show(g);
				if (canvas) draw(canvas, g);
				finish(g);
				return;
			}
		}
		show(g);
		if (canvas) draw(canvas, g);
		frame = requestAnimationFrame(loop);
	}

	/** the figures of the header and the result */
	function show(g: Game) {
		score = g.score;
		apples = g.apples;
		supers = g.supers;
		duration = g.durationMs;
		combo = g.super ? 'super' : g.ticks - g.appleTick <= COMBO_TICKS ? g.combo : 0;
	}

	async function finish(g: Game) {
		phase = 'over';
		if (!account.user || !run.view) {
			if (!best || g.score > best) {
				best = g.score;
				try {
					localStorage.setItem(LOCAL_BEST, String(g.score));
				} catch {
					// no storage: the best score lasts as long as the page
				}
			}
			saved = 'local';
			return;
		}
		try {
			const res = await run.act<RunView<SnakePuzzle> & { result?: { score: number } }>('end', { inputs: encode(inputs), ticks: g.ticks });
			saved = res.run.score === g.score ? 'counted' : 'failed';
			refresh++;
		} catch (err) {
			saved = 'failed';
			message = errorText(err);
		}
	}

	function turn(dir: Dir) {
		if (phase !== 'running') return;
		const ahead = queue[queue.length - 1] ?? current?.direction;
		if (dir !== ahead && queue.length < 2) queue.push(dir);
	}

	function togglePause() {
		if (phase === 'running') phase = 'paused';
		else if (phase === 'paused') resume();
	}

	const KEYS: Record<string, Dir> = {
		ArrowUp: 'u',
		ArrowDown: 'd',
		ArrowLeft: 'l',
		ArrowRight: 'r',
		w: 'u',
		s: 'd',
		a: 'l',
		d: 'r'
	};

	function onkeydown(event: KeyboardEvent) {
		if (event.ctrlKey || event.metaKey || event.altKey) return;
		const target = event.target as HTMLElement;
		if (target.closest('input, textarea, select, [contenteditable]')) return;
		const key = event.key.length === 1 ? event.key.toLowerCase() : event.key;
		if (key in KEYS) {
			if (phase === 'running' || phase === 'paused') event.preventDefault();
			if (phase === 'paused') resume();
			turn(KEYS[key]);
		} else if (key === ' ' || key === 'p' || key === 'Escape') {
			if (phase === 'running' || phase === 'paused') {
				event.preventDefault();
				togglePause();
			} else if (key === ' ' && !target.closest('button, a')) {
				event.preventDefault();
				begin();
			}
		} else if (key === 'Enter' && (phase === 'ready' || phase === 'over') && !target.closest('button, a')) {
			event.preventDefault();
			begin();
		}
	}

	// swipe on the board
	let swipe: { x: number; y: number } | null = null;
	function onpointerdown(event: PointerEvent) {
		swipe = { x: event.clientX, y: event.clientY };
	}
	function onpointerup(event: PointerEvent) {
		if (!swipe) return;
		const dx = event.clientX - swipe.x;
		const dy = event.clientY - swipe.y;
		swipe = null;
		if (Math.max(Math.abs(dx), Math.abs(dy)) < 24) return;
		turn(Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 'r' : 'l') : dy > 0 ? 'd' : 'u');
	}
</script>

<svelte:window {onkeydown} />

<svelte:head>
	<title>Snake · Games · mrxmrq</title>
	<meta name="description" content={tr(
			'Snake im Browser: Äpfel fressen, schneller werden. Mit Konto auf der Bestenliste, vom Server nachgespielt.',
			'Snake in the browser: eat apples, get faster. With an account on the leaderboard, replayed by the server.'
		)} />
</svelte:head>

<GameShell {game} eyebrow={tr('Endlos', 'Endless')}>
	{#snippet status()}
		<Stat label={tr('Punkte', 'Score')} value={score} />
		<Stat label={tr('Zeit', 'Time')} value={fmtTime(duration, false)} />
		<Stat label={tr('Tempo', 'Speed')} value="{tickMs(apples)} ms" class="speed" />
		<Stat label="Combo" value={combo === 'super' ? 'Super!' : `${combo}/${COMBO_APPLES}`} tone={combo === 'super' ? 'gold' : undefined} />
		<Stat label={tr('Bestwert', 'Best')} value={best ?? '–'} tone="gold" />
	{/snippet}

	{#snippet aside()}
		{#if phase === 'over'}
			<ResultCard
				reward={saved === 'counted' ? run.view?.reward : undefined}
				solved={saved !== 'failed'}
				label="Game over"
				title={`${score} ${score === 1 ? tr('Punkt', 'point') : tr('Punkte', 'points')}`}
				figures={[
					{ label: tr('Äpfel', 'Apples'), value: String(apples) },
					{ label: tr('Superäpfel', 'Super apples'), value: String(supers) },
					{ label: tr('Zeit', 'Time'), value: fmtTime(duration) },
					{ label: tr('Bestwert', 'Best'), value: String(best ?? score) }
				]}
			>
				<p class="note">
					{#if saved === 'counted'}{tr('Vom Server nachgespielt und gezählt.', 'Replayed and counted by the server.')}
					{:else if saved === 'local'}{tr('Ohne Konto zählt die Runde nur in diesem Browser.', 'Without an account the round only counts in this browser.')}
					{:else if saved === 'failed'}{tr('Die Runde konnte nicht gezählt werden.', 'The round couldn’t be counted.')}
					{:else}{tr('Wird gezählt …', 'Counting …')}{/if}
				</p>
				<button class="btn small" data-tone="grass" onclick={begin}>{tr('Nochmal', 'Again')}</button>
			</ResultCard>
		{:else}
			<section class="rules" aria-labelledby="rules-h">
				<h2 id="rules-h" class="eyebrow">{tr('So geht’s', 'How to play')}</h2>
				<p>{tr('Friss die roten Äpfel. Mit jedem wirst du länger und schneller. Wand oder eigener Schwanz: vorbei.', 'Eat the red apples. Each one makes you longer and faster. A wall or your own tail: game over.')}</p>
				<p>
					{tr(
						`${COMBO_APPLES} Äpfel kurz hintereinander bringen einen goldenen Superapfel. Er bleibt nur kurz, blinkt vor dem Verschwinden und zählt ${SUPER_POINTS} Punkte.`,
						`${COMBO_APPLES} apples in quick succession bring a golden super apple. It stays only briefly, blinks before it disappears and counts ${SUPER_POINTS} points.`
					)}
				</p>
				<ul>
					<li><kbd>←↑↓→</kbd> {tr('oder', 'or')} <kbd>WASD</kbd> {tr('lenken, auf dem Handy wischen', 'steer, swipe on a phone')}</li>
					<li><kbd>{tr('Leertaste', 'Space')}</kbd> {tr('oder', 'or')} <kbd>P</kbd> {tr('pausiert', 'pauses')}</li>
				</ul>
				<p class="soft">
					{#if account.user}{tr('Deine Lenkbewegungen gehen am Ende an den Server, der die Runde nachspielt.', 'At the end your moves go to the server, which replays the round.')}
					{:else}{tr('Ohne Konto bleibt dein Bestwert in diesem Browser.', 'Without an account your best stays in this browser.')}{/if}
				</p>
			</section>
		{/if}
	{/snippet}

	<div class="play">
		<div class="field">
			<canvas bind:this={canvas} aria-label={tr(`Spielfeld, ${score} Punkte`, `Board, ${score} points`)} {onpointerdown} {onpointerup}></canvas>
			{#if phase !== 'running'}
				<div class="overlay">
					{#if phase === 'paused'}
						<p class="big">{tr('Pause', 'Paused')}</p>
						<button class="btn" data-tone="grass" onclick={resume}>{tr('Weiter', 'Resume')}</button>
					{:else if phase === 'starting'}
						<p class="big">{tr('Los gleich …', 'Get ready …')}</p>
					{:else if phase === 'ready'}
						<p class="big">{tr('Bereit?', 'Ready?')}</p>
						<button class="btn" data-tone="grass" onclick={begin}>Start</button>
						<p class="small keyboard">{tr('oder Enter', 'or Enter')}</p>
					{:else}
						<p class="big">Game over</p>
						<button class="btn" data-tone="grass" onclick={begin}>{tr('Nochmal', 'Again')}</button>
					{/if}
				</div>
			{/if}
		</div>
		<p class="message" role="status">{message ?? ''}</p>
		<div class="pad" aria-label={tr('Steuerung', 'Controls')}>
			<button aria-label={tr('Hoch', 'Up')} onclick={() => turn('u')}>↑</button>
			<button aria-label={tr('Links', 'Left')} onclick={() => turn('l')}>←</button>
			<button aria-label={phase === 'running' ? tr('Pause', 'Pause') : tr('Weiter', 'Resume')} onclick={togglePause}>❚❚</button>
			<button aria-label={tr('Rechts', 'Right')} onclick={() => turn('r')}>→</button>
			<button aria-label={tr('Runter', 'Down')} onclick={() => turn('d')}>↓</button>
		</div>
	</div>
</GameShell>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">{tr('Bestenlisten', 'Leaderboards')}</h2>
				<p class="soft">{tr('Bestwert je Spieler. Jede Runde spielt der Server aus deinen Eingaben nach.', 'Best score per player. The server replays every round from your inputs.')}</p>
			</div>
			<a class="btn small" href="/bestenliste/#snake">{tr('Alle Rekorde →', 'All records →')}</a>
		</div>
		<Leaderboard game="snake" tone={game.tone} {refresh} />
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={74} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">{tr('Deine Statistik', 'Your statistics')}</h2>
				<p class="soft">{tr('Runden, Bestwert und deine letzten Versuche', 'Rounds, best score and your last tries')}</p>
			</div>
		</div>
		<PlayerStats game="snake" tone="grass" {refresh} guestNote={tr(
				'Ohne Konto bleibt dein Bestwert in diesem Browser und kommt nicht auf die Bestenliste.',
				'Without an account your best stays in this browser and doesn’t get on the leaderboard.'
			)}>
			{#snippet extra(stats)}
				{#if stats.snake}
					<div class="grid tiles" use:reveal>
						<div class="box flat"><p class="eyebrow">{tr('Runden', 'Rounds')}</p><p class="num big">{stats.snake.games}</p></div>
						<div class="box flat"><p class="eyebrow">{tr('Bestwert', 'Best')}</p><p class="num big">{stats.snake.bestScore ?? '–'}</p></div>
						<div class="box flat"><p class="eyebrow">{tr('Längste', 'Longest')}</p><p class="num big">{fmtTime(stats.snake.longestMs, false)}</p></div>
						<div class="box flat"><p class="eyebrow">{tr('Schnitt', 'Average')}</p><p class="num big">{stats.snake.averageScore ?? '–'}</p></div>
					</div>
					{#if stats.snake.recent.length}
						<div class="box flat recent" use:reveal>
							<h3 class="eyebrow">{tr('Letzte Runden', 'Last rounds')}</h3>
							<ol>
								{#each stats.snake.recent as round (round.at)}
									<li><span class="num">{round.score}</span> {tr('Äpfel in', 'apples in')} {fmtTime(round.durationMs, false)}</li>
								{/each}
							</ol>
						</div>
					{/if}
				{/if}
			{/snippet}
		</PlayerStats>
	</div>
</section>

<style>
	/* phones: four figures fit one row, the combo matters more while playing */
	@media (max-width: 480px) {
		:global(.stat.speed) {
			display: none;
		}
	}

	.play {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 10px;
		width: 100%;
	}

	/* the playing field: light paper by day, the night screen in the dark theme */
	.field {
		--snake-field: color-mix(in srgb, var(--paper-2) 75%, var(--white));
		--snake-grid: rgb(0 0 0 / 0.045);
		--snake-overlay: rgb(253 246 230 / 0.8);
		--snake-overlay-fg: var(--ink);
		position: relative;
		width: min(100%, calc(var(--room, 480px) * 4 / 3), 860px);
		/* the pixel outline of the boxes (an inset shadow is not drawn on a canvas) */
		box-shadow: var(--outline), var(--drop);
		margin: var(--px) calc(var(--px) * 3) calc(var(--px) * 3) var(--px);
	}

	@media (prefers-color-scheme: dark) {
		:global(:root:not([data-theme='light'])) .field {
			--snake-field: var(--night);
			--snake-grid: rgb(255 255 255 / 0.04);
			--snake-overlay: rgb(9 10 23 / 0.62);
			--snake-overlay-fg: #fff6e0;
		}
	}

	:global(:root[data-theme='dark']) .field {
		--snake-field: var(--night);
		--snake-grid: rgb(255 255 255 / 0.04);
		--snake-overlay: rgb(9 10 23 / 0.62);
		--snake-overlay-fg: #fff6e0;
	}

	canvas {
		display: block;
		width: 100%;
		aspect-ratio: 4 / 3;
		image-rendering: pixelated;
		touch-action: none;
	}

	/* no keyboard on a phone */
	@media (hover: none) {
		.keyboard {
			display: none;
		}
	}

	.overlay {
		position: absolute;
		inset: 0;
		display: grid;
		place-content: center;
		justify-items: center;
		gap: 8px;
		background: var(--snake-overlay);
		color: var(--snake-overlay-fg);
		text-align: center;
	}

	.big {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
		text-transform: uppercase;
	}

	.small:not(.btn) {
		margin: 0;
		font-size: 0.85rem;
		opacity: 0.8;
	}

	.message {
		min-height: 24px;
		margin: 0;
		font-weight: 700;
	}

	/* the on-screen pad only where there is no keyboard */
	.pad {
		display: none;
		grid-template-areas: '. u .' 'l p r' '. d .';
		grid-template-columns: repeat(3, 56px);
		gap: 6px;
	}

	@media (hover: none) and (pointer: coarse) {
		.pad {
			display: grid;
		}
	}

	.pad button {
		height: 52px;
		border: 0;
		background: color-mix(in srgb, var(--ink) 10%, var(--white));
		color: var(--ink);
		box-shadow: var(--bevel), var(--outline-thin);
		font-size: 1.3rem;
		font-weight: 800;
	}

	.pad button:nth-child(1) {
		grid-area: u;
	}
	.pad button:nth-child(2) {
		grid-area: l;
	}
	.pad button:nth-child(3) {
		grid-area: p;
		font-size: 0.9rem;
	}
	.pad button:nth-child(4) {
		grid-area: r;
	}
	.pad button:nth-child(5) {
		grid-area: d;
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
		font-weight: 600;
	}

	kbd {
		padding: 1px 6px;
		background: color-mix(in srgb, var(--white) 60%, transparent);
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 30%, transparent);
		font-family: var(--font-body);
		font-size: 0.85rem;
		font-weight: 800;
	}

	.note {
		margin: 0 0 10px;
		font-weight: 600;
	}

	.tiles {
		--min: 180px;
		margin-top: 20px;
	}

	.tiles .eyebrow {
		margin-bottom: 8px;
	}

	.num.big {
		margin: 0;
		font-size: var(--pix-4);
		line-height: 1;
	}

	.recent {
		max-width: 520px;
		margin-top: 16px;
	}

	.recent ol {
		display: grid;
		gap: 6px;
		margin: 0;
		padding-left: 1.4em;
		font-weight: 600;
	}
</style>
