<script lang="ts">
	import Piece from '$lib/games/chess/Piece.svelte';
	import Die from '$lib/games/pasch/Die.svelte';

	/** Static pixel picture of a game for its card and its page (decoration, no game logic). */
	let { id, large = false }: { id: string; large?: boolean } = $props();

	// Snake: body cells from tail to head on a 12 × 7 board, and the apple
	const SNAKE = [[1, 5], [2, 5], [3, 5], [4, 5], [4, 4], [4, 3], [5, 3], [6, 3], [7, 3], [7, 2]];
	const APPLE = [9, 2];

	// Wordle: one guess with its colours, then the solution
	const GUESSES = [
		{ word: 'BLOCK', marks: ['absent', 'present', 'absent', 'absent', 'present'] },
		{ word: 'PIXEL', marks: ['correct', 'correct', 'correct', 'correct', 'correct'] }
	];

	// Sudoku: a 4 × 4 mini board as its four 2 × 2 boxes, 0 = empty; one empty cell is selected
	const BOXES = [[1, 0, 0, 4], [0, 4, 1, 0], [0, 1, 4, 0], [4, 0, 0, 1]];
	const SELECTED = [1, 3];

	// Quiz: a board of values, two fields played, one open
	const QUIZ = [100, 200, 300];
	const PLAYED = [1, 6];
	const OPEN = 8;

	// Chess: the corner of a board after 1. e4 e5 2. Sf3 — a 4 × 4 cut, the last move marked
	const CHESS = ['', 'p', '', 'k', 'p', '', 'p', '', '', 'P', '', '', 'N', '', 'P', 'K'];
	const CHESS_LAST = [12];

	// Pixel-Pasch: four fives held, the last die still rolling for the Fünferpasch
	const DICE = [5, 5, 2, 5, 5];
	const DICE_HELD = [true, true, false, true, true];

	// Puzzle: coloured regions on a 5 × 5 board, a few cells solved
	const REGIONS = 'aabbbaacbbdcccbddceedddee';
	const TONES: Record<string, string> = { a: 'pink', b: 'sky', c: 'gold', d: 'grass', e: 'amethyst' };
	const SOLVED = [1, 8, 15, 22];
</script>

<div class="preview" class:large aria-hidden="true">
	{#if id === 'snake'}
		<div class="board snake-board">
			{#each SNAKE as [x, y], i (i)}
				<span class="cell body" class:head={i === SNAKE.length - 1} style:--x={x} style:--y={y}></span>
			{/each}
			<span class="cell apple" style:--x={APPLE[0]} style:--y={APPLE[1]}></span>
		</div>
	{:else if id === 'wordle'}
		<div class="words">
			{#each GUESSES as guess, r (r)}
				<div class="word">
					{#each guess.word as letter, i (i)}
						<span class="tile {guess.marks[i]}" style:--i={r * 5 + i}>{letter}</span>
					{/each}
				</div>
			{/each}
		</div>
	{:else if id === 'sudoku'}
		<div class="sudoku">
			{#each BOXES as box, b (b)}
				<div class="block">
					{#each box as n, i (i)}
						<span class="sq" class:selected={b === SELECTED[0] && i === SELECTED[1]}>{n || ''}</span>
					{/each}
				</div>
			{/each}
		</div>
	{:else if id === 'pixel-quiz'}
		<div class="quiz">
			{#each { length: 12 }, i (i)}
				<span class="field" class:played={PLAYED.includes(i)} class:open={i === OPEN}>{PLAYED.includes(i) ? '' : QUIZ[Math.floor(i / 4)]}</span>
			{/each}
		</div>
	{:else if id === 'chess'}
		<div class="chess">
			{#each CHESS as piece, i (i)}
				<span class="csq" class:light={(i + Math.floor(i / 4)) % 2 === 0} class:last={CHESS_LAST.includes(i)}>
					{#if piece}<span class="cp"><Piece {piece} /></span>{/if}
				</span>
			{/each}
		</div>
	{:else if id === 'pixel-pasch'}
		<div class="dice">
			{#each DICE as value, i (i)}<Die {value} held={DICE_HELD[i]} index={i} small={!large} />{/each}
		</div>
	{:else if id === 'pixel-kino'}
		<div class="kino">
			<div class="kscreen"><span class="kplay"></span><span class="kbar"><span></span></span></div>
			<div class="kseats">
				{#each { length: 5 }, i (i)}<span class="kseat" class:lit={i === 2}></span>{/each}
			</div>
		</div>
	{:else}
		<div class="regions">
			{#each REGIONS as region, i (i)}
				<span class="field" data-tone={TONES[region]} class:solved={SOLVED.includes(i)}></span>
			{/each}
		</div>
	{/if}
</div>

<style>
	/* a little game screen: dark, with a faint pixel grid */
	.preview {
		--cell: 12px;
		display: grid;
		place-items: center;
		height: 160px;
		background:
			linear-gradient(90deg, rgb(255 255 255 / 0.04) 2px, transparent 0) 0 0 / 12px 12px,
			linear-gradient(rgb(255 255 255 / 0.04) 2px, transparent 0) 0 0 / 12px 12px,
			var(--night);
		color: var(--night-fg);
		box-shadow: inset 0 0 0 var(--px) var(--line);
	}

	.preview.large {
		--cell: 24px;
		height: clamp(240px, 40vw, 320px);
	}

	/* ----- snake ----- */
	.snake-board {
		position: relative;
		width: calc(var(--cell) * 12);
		height: calc(var(--cell) * 7);
	}

	.cell {
		position: absolute;
		left: calc(var(--x) * var(--cell));
		top: calc(var(--y) * var(--cell));
		width: var(--cell);
		height: var(--cell);
	}

	.body {
		background: var(--grass);
		box-shadow: inset 0 -3px 0 rgb(0 0 0 / 0.2);
	}

	.head {
		background: var(--emerald);
	}

	.apple {
		background: var(--redstone);
		animation: blink 1.4s steps(2, jump-none) infinite;
	}

	/* ----- wordle ----- */
	.words {
		display: grid;
		gap: 6px;
	}

	.word {
		display: flex;
		gap: 6px;
	}

	.tile {
		display: grid;
		place-items: center;
		width: 36px;
		height: 36px;
		background: #3b3a48;
		color: #fff6e0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		box-shadow: var(--bevel);
	}

	.large .tile {
		width: 54px;
		height: 54px;
		font-size: var(--pix-4);
	}

	.tile.present {
		background: var(--gold);
		color: var(--on-tone);
	}

	.tile.correct {
		background: var(--grass);
		color: var(--on-tone);
	}

	/* ----- sudoku ----- */
	.sudoku,
	.block {
		display: grid;
		grid-template-columns: repeat(2, auto);
		gap: 2px;
	}

	.sudoku {
		gap: 4px;
		padding: 4px;
		background: var(--night-fg);
	}

	.block {
		background: color-mix(in srgb, var(--night-fg) 40%, var(--night));
	}

	.sq {
		width: calc(var(--cell) * 2.5);
		display: grid;
		place-items: center;
		aspect-ratio: 1;
		background: var(--night);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
	}

	.large .sq {
		font-size: var(--pix-4);
	}

	.sq.selected {
		background: var(--sky);
		color: var(--on-tone);
	}

	/* ----- quiz ----- */
	.quiz {
		display: grid;
		grid-template-columns: repeat(4, calc(var(--cell) * 3.4));
		gap: 4px;
	}

	.quiz .field {
		display: grid;
		place-items: center;
		height: calc(var(--cell) * 2);
		background: var(--lapis);
		color: var(--gold);
		box-shadow: var(--bevel);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
	}

	.quiz .field.played {
		background: color-mix(in srgb, var(--lapis) 35%, var(--night));
		box-shadow: none;
	}

	.quiz .field.open {
		background: var(--gold);
		color: var(--on-tone);
	}

	/* ----- chess ----- */
	.chess {
		display: grid;
		grid-template-columns: repeat(4, calc(var(--cell) * 2.6));
		box-shadow: 0 0 0 var(--px) var(--night-fg);
	}

	.csq {
		display: grid;
		place-items: center;
		aspect-ratio: 1;
		background: #4c7639;
	}

	.csq.light {
		background: #c9b991;
	}

	.csq.last {
		box-shadow: inset 0 0 0 999px color-mix(in srgb, var(--gold) 50%, transparent);
	}

	.cp {
		width: 100%;
		height: 100%;
	}

	/* ----- pixel-pasch ----- */
	.dice {
		display: flex;
		align-items: flex-end;
		gap: calc(var(--cell) / 2);
		padding-top: var(--cell);
	}

	/* ----- pixel-kino: a screen with a play sign, a row of seats in front ----- */
	.kino {
		display: grid;
		justify-items: center;
		gap: var(--cell);
	}

	.kscreen {
		position: relative;
		display: grid;
		place-items: center;
		width: calc(var(--cell) * 10);
		aspect-ratio: 16 / 9;
		background: color-mix(in srgb, var(--lava) 35%, var(--night));
		box-shadow: inset 0 0 0 3px var(--lava);
	}

	.kplay {
		width: calc(var(--cell) * 1.5);
		height: calc(var(--cell) * 2);
		background: var(--white);
		clip-path: polygon(0 0, 33% 0, 33% 17%, 67% 17%, 67% 33%, 100% 33%, 100% 67%, 67% 67%, 67% 83%, 33% 83%, 33% 100%, 0 100%);
	}

	.kbar {
		position: absolute;
		inset: auto 8% 10% 8%;
		height: 3px;
		background: color-mix(in srgb, var(--white) 30%, transparent);
	}

	.kbar span {
		display: block;
		width: 40%;
		height: 100%;
		background: var(--lava);
	}

	.kseats {
		display: flex;
		gap: calc(var(--cell) / 2);
	}

	.kseat {
		width: var(--cell);
		height: var(--cell);
		background: color-mix(in srgb, var(--white) 25%, var(--night));
	}

	.kseat.lit {
		background: var(--gold);
	}

	/* ----- puzzle ----- */
	.regions {
		display: grid;
		grid-template-columns: repeat(5, calc(var(--cell) * 2));
		gap: 2px;
	}

	.field {
		aspect-ratio: 1;
		background: color-mix(in srgb, var(--tone) 70%, var(--night));
	}

	.field.solved {
		background: var(--tone);
		box-shadow: var(--bevel), inset 0 0 0 calc(var(--cell) * 0.6) color-mix(in srgb, var(--tone) 60%, #fff);
	}
</style>
