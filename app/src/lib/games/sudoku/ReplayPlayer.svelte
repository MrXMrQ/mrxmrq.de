<script lang="ts" module>
	/** One replay as the API sends it (GET /api/games/sudoku/replays/<id>). */
	export interface ReplayData {
		id: string;
		name: string;
		mode: 'daily' | 'free';
		day: string;
		difficulty: string;
		solved: boolean;
		givens: string;
		solution: string;
		moves: string;
		moveCount: number | null;
		durationMs: number | null;
		mistakes: number;
		checks: number;
		/** hearts at the start, if it was played with hearts */
		hearts?: number | null;
	}
</script>

<script lang="ts">
	import { tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import { DIFFICULTY_NAMES, fmtDay, fmtTime } from '../format';
	import Board from './Board.svelte';
	import Hearts from './Hearts.svelte';
	import { conflicts } from './logic';
	import { decode, frames, start } from './replay';

	/**
	 * Plays a finished Sudoku back on the game's own board, like a video: the moves come at the
	 * moments they were made (tenths of a second since the start), faster or slower on demand. Long
	 * pauses can be shortened; the timeline always shows the real time.
	 */
	let { replay, onclose }: { replay: ReplayData; onclose: () => void } = $props();

	const SPEEDS = [0.5, 1, 2, 4];
	// "shorten long pauses": at most this long between two moves (tenths)
	const MAX_GAP = 50;

	const moves = $derived(decode(replay.moves));
	const boards = $derived(frames(replay.givens, moves));
	const total = $derived(Math.max(moves.at(-1)?.t ?? 0, Math.floor((replay.durationMs ?? 0) / 100)));
	// the step buttons go from move to move (a check counts as a stop too: it marks cells)
	const steps = $derived(moves.map((m, i) => i).filter((i) => moves[i].op !== 's'));

	let pos = $state(0);
	let playing = $state(false);
	let speed = $state(1);
	let shorten = $state(true);

	/** moves done at `pos` */
	const done = $derived.by(() => {
		let n = 0;
		while (n < moves.length && moves[n].t <= pos) n++;
		return n;
	});
	const grid = $derived(done ? boards[done - 1] : start(replay.givens));
	const last = $derived(done ? moves[done - 1] : null);
	// moves as the list counts them (app/api/sudoku.py): entries, notes, undo and redo
	const isMove = (m: { op: string }) => m.op !== 'c' && m.op !== 's';
	const counted = $derived(moves.slice(0, done).filter(isMove).length);
	const countedAll = $derived(moves.filter(isMove).length);
	// the cell of the latest entry or note is selected, as when it was played
	const selected = $derived.by(() => {
		for (let i = done - 1; i >= 0; i--) if (moves[i].cell >= 0) return moves[i].cell;
		return null;
	});
	// a check marks the wrong cells until the next entry or note
	const wrong = $derived.by(() => {
		for (let i = done - 1; i >= 0; i--) {
			if (moves[i].op === 'p' || moves[i].op === 'n') break;
			if (moves[i].op === 'c') {
				const g = boards[i];
				return new Set([...g.entries].flatMap((e, c) => (e !== '0' && e !== replay.solution[c] ? [c] : [])));
			}
		}
		return new Set<number>();
	});
	const clashes = $derived(conflicts(grid.entries));

	// hearts left at `pos`, counted like the server (sudoku.charge): every check takes one for each
	// wrong cell that wasn't caught with that digit before
	const hearts = $derived.by(() => {
		if (!replay.hearts) return null;
		let lost = 0;
		const flagged = Array<string>(replay.givens.length).fill('0');
		for (let i = 0; i < done; i++) {
			if (moves[i].op !== 'c') continue;
			const entries = boards[i].entries;
			for (let c = 0; c < entries.length; c++) {
				const e = entries[c];
				if (e === '0' || e === replay.solution[c]) continue;
				if (flagged[c] !== e) lost++;
				flagged[c] = e;
			}
		}
		return Math.max(0, replay.hearts - lost);
	});

	// a new replay starts from the beginning and plays
	$effect(() => {
		void replay.id;
		pos = 0;
		playing = true;
	});

	$effect(() => {
		if (!playing) return;
		let frame = 0;
		let before = performance.now();
		const tick = (now: number) => {
			let next = pos + ((now - before) / 100) * speed;
			before = now;
			const coming = moves.find((m) => m.t > pos);
			if (shorten && coming && coming.t - next > MAX_GAP) next = coming.t - MAX_GAP;
			if (next >= total) {
				pos = total;
				playing = false;
				return;
			}
			pos = next;
			frame = requestAnimationFrame(tick);
		};
		frame = requestAnimationFrame(tick);
		return () => cancelAnimationFrame(frame);
	});

	function toggle() {
		if (pos >= total) pos = 0;
		playing = !playing;
	}

	function restart() {
		pos = 0;
		playing = true;
	}

	/** To the next (or previous) move that changes the board, paused. */
	function step(direction: 1 | -1) {
		playing = false;
		if (direction > 0) {
			const next = steps.find((i) => i >= done);
			pos = next === undefined ? total : moves[next].t;
		} else {
			const before = steps.filter((i) => i < done - 1).at(-1);
			pos = before === undefined ? 0 : moves[before].t;
		}
	}

	function onkeydown(event: KeyboardEvent) {
		const keys: Record<string, () => void> = { ' ': toggle, k: toggle, ArrowRight: () => step(1), ArrowLeft: () => step(-1), Home: restart };
		const action = keys[event.key];
		if (!action || (event.target as HTMLElement).closest('input[type=range]')) return;
		event.preventDefault();
		event.stopPropagation();
		action();
	}
</script>

<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<section class="box player" aria-label={tr(`Replay von ${replay.name}`, `Replay by ${replay.name}`)} {onkeydown}>
	<header>
		<span class="sticker" data-tone="sky">Replay</span>
		<div class="who">
			<h3>{st(replay.name)}</h3>
			<p>
				{replay.mode === 'daily' ? tr('Tages-Sudoku', 'Daily Sudoku') : tr('Freies Sudoku', 'Free Sudoku')}
				· {DIFFICULTY_NAMES[replay.difficulty] ?? replay.difficulty} · {fmtDay(replay.day)}
				· {replay.solved ? `✓ ${tr('gelöst', 'solved')} ${fmtTime(replay.durationMs)}` : `✗ ${tr('aufgegeben', 'given up')}`}
			</p>
		</div>
		<button class="btn small close" onclick={onclose}>{tr('Schließen', 'Close')}</button>
	</header>

	<div class="stage">
		<Board
			givens={replay.givens}
			entries={grid.entries}
			notes={grid.notes}
			{selected}
			conflicts={clashes}
			{wrong}
			disabled
			onselect={() => {}}
		/>
		{#if hearts !== null && replay.hearts}<div class="hearts-row"><Hearts max={replay.hearts} left={hearts} /></div>{/if}
		<p class="event" aria-live="polite">
			{#if last?.op === 'c'}{tr('Prüfen gedrückt', 'Pressed check')}{#if wrong.size} · {tr(`${wrong.size} falsch`, `${wrong.size} wrong`)}{/if}
			{:else if last?.op === 'u'}{tr('Rückgängig', 'Undo')}
			{:else if last?.op === 'r'}{tr('Wiederholt', 'Redo')}
			{:else if done >= moves.length && replay.solved}{tr('Gelöst!', 'Solved!')}
			{:else if done >= moves.length && hearts === 0}{tr('Keine Herzen mehr', 'Out of hearts')}{/if}
		</p>
	</div>

	<div class="timeline">
		<input
			type="range"
			min="0"
			max={total}
			step="1"
			value={Math.round(pos)}
			aria-label={tr('Zeitleiste', 'Timeline')}
			aria-valuetext={`${fmtTime(pos * 100, false)} / ${fmtTime(total * 100, false)}`}
			oninput={(e) => ((pos = Number(e.currentTarget.value)), (playing = false))}
			style:--done="{total ? (pos / total) * 100 : 0}%"
		/>
		<div class="readout num">
			<span>{fmtTime(pos * 100, false)} / {fmtTime(total * 100, false)}</span>
			<span>{tr(`Zug ${counted} / ${countedAll}`, `Move ${counted} / ${countedAll}`)}</span>
		</div>
	</div>

	<div class="controls">
		<div class="transport">
			<button class="btn small" onclick={restart} aria-label={tr('Von vorn', 'Restart')} title={tr('Von vorn', 'Restart')}>⏮</button>
			<button class="btn small" onclick={() => step(-1)} aria-label={tr('Ein Zug zurück', 'One move back')} title={tr('Ein Zug zurück', 'One move back')}>◀</button>
			<button class="btn small play" data-tone="sky" onclick={toggle} aria-label={playing ? 'Pause' : 'Play'}>{playing ? '❚❚' : '▶'}</button>
			<button class="btn small" onclick={() => step(1)} aria-label={tr('Ein Zug vor', 'One move ahead')} title={tr('Ein Zug vor', 'One move ahead')}>▶|</button>
		</div>
		<div class="speeds" role="group" aria-label={tr('Tempo', 'Speed')}>
			{#each SPEEDS as s (s)}
				<button class="speed" aria-pressed={speed === s} onclick={() => (speed = s)}>{String(s).replace('.', tr(',', '.'))}×</button>
			{/each}
		</div>
		<label class="check">
			<input type="checkbox" bind:checked={shorten} />
			<span>{tr('Lange Pausen kürzen', 'Shorten long pauses')}</span>
		</label>
	</div>
</section>

<style>
	.player {
		/* the board sizes itself from --room (Board.svelte); on phones it has to fit the box */
		--room: min(470px, calc((100vw - 2 * var(--gutter) - 72px) * 9.6 / 9));
		display: grid;
		gap: 14px;
		justify-items: center;
	}

	header {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 14px;
		width: 100%;
	}

	.who {
		flex: 1 1 220px;
		min-width: 0;
	}

	h3 {
		margin: 0;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
		overflow-wrap: anywhere;
	}

	.who p {
		margin: 2px 0 0;
		font-size: 0.92rem;
		font-weight: 650;
		opacity: 0.85;
	}

	.close {
		margin-block: 0;
	}

	.stage {
		display: grid;
		justify-items: center;
		gap: 8px;
	}

	.event {
		min-height: 24px;
		margin: 0;
		font-weight: 800;
	}

	.timeline {
		display: grid;
		gap: 6px;
		width: min(100%, 560px);
	}

	/* pixel track: filled up to the position */
	input[type='range'] {
		width: 100%;
		height: 18px;
		margin: 0;
		appearance: none;
		background: linear-gradient(90deg, var(--sky) var(--done), var(--paper-2) var(--done));
		box-shadow: var(--outline-thin);
		cursor: pointer;
	}

	input[type='range']::-webkit-slider-thumb {
		width: 14px;
		height: 26px;
		appearance: none;
		background: var(--white);
		box-shadow:
			0 0 0 3px var(--ink),
			inset 0 -3px 0 rgb(0 0 0 / 0.15);
	}

	input[type='range']::-moz-range-thumb {
		width: 14px;
		height: 26px;
		border: 0;
		border-radius: 0;
		background: var(--white);
		box-shadow:
			0 0 0 3px var(--ink),
			inset 0 -3px 0 rgb(0 0 0 / 0.15);
	}

	.readout {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		font-size: 0.95rem;
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 10px 18px;
	}

	.transport {
		display: flex;
		gap: 6px;
	}

	.transport .btn {
		min-width: 46px;
		margin-block: 0 6px;
		justify-content: center;
	}

	.speeds {
		display: flex;
		gap: 2px;
		padding: 4px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.speed {
		min-width: 46px;
		min-height: 36px;
		padding: 4px 8px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.speed[aria-pressed='true'] {
		background: var(--sky);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	@media (max-width: 480px) {
		.player {
			padding: 14px 10px;
		}
	}

	@media (hover: hover) {
		.speed:hover:not([aria-pressed='true']) {
			background: var(--white);
		}
	}

	.hearts-row {
		display: flex;
		justify-content: center;
		margin-top: 8px;
	}
</style>
