<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import Flag from './Flag.svelte';
	import { intent, layout, PRESSED, shouldTurn, type Move } from './logic';

	/**
	 * The minefield. Click or tap opens, right click or a long press flags (in flag mode the other
	 * way round), a click on a number whose flags are complete opens the rest around it. Keyboard:
	 * arrows, Enter or Space, F for a flag. Cells snap to whole pixels; a board wider than the screen
	 * allows is turned on its side (logic.ts `layout`), so cells stay big enough for a finger.
	 */
	let {
		width,
		height,
		cells,
		flagging = false,
		disabled = false,
		start = null,
		onmove
	}: {
		width: number;
		height: number;
		/** the board with the moves on their way (logic.ts `overlay`) */
		cells: string;
		flagging?: boolean;
		disabled?: boolean;
		/** the daily's opening, marked until the game is over */
		start?: number | null;
		onmove: (move: Move) => void;
	} = $props();

	const LONG_PRESS = 350;
	const SMALLEST = 22;
	const BIGGEST = 44;

	// what the screen leaves: the column's width, and the height of the game's room (GameShell)
	let room = $state(0);
	let tall = $state(0);
	const turned = $derived(room > 0 && shouldTurn(width, height, room - 8, SMALLEST));
	const grid = $derived(layout(width, height, turned));
	// whole pixels, so the pixel look stays sharp; a turned board may grow down the page
	const cell = $derived.by(() => {
		if (!room) return 0;
		const across = Math.floor((room - 8) / grid.columns);
		const down = turned || !tall ? across : Math.floor((tall - 8) / grid.rows);
		return Math.max(SMALLEST, Math.min(BIGGEST, across, down));
	});
	const icon = $derived(cell >= 34 ? 24 : 16);
	// the flag is drawn on 12 pixels: whole screen pixels at 12 and 24
	const flag = $derived(cell >= 32 ? 24 : 12);

	let focus = $state(0);
	let timer: ReturnType<typeof setTimeout> | undefined;
	let held = false;

	function act(i: number, other: boolean) {
		if (disabled) return;
		const move = intent(cells, width, height, i, flagging !== other);
		if (move) onmove(move);
	}

	function cellOf(event: Event): number {
		const el = (event.target as HTMLElement).closest<HTMLElement>('[data-cell]');
		return el ? Number(el.dataset.cell) : -1;
	}

	function down(event: PointerEvent) {
		const i = cellOf(event);
		if (i < 0 || disabled) return;
		focus = i;
		if (event.pointerType === 'mouse') {
			if (event.button === 2) act(i, true);
			return;
		}
		held = false;
		clearTimeout(timer);
		timer = setTimeout(() => {
			held = true;
			navigator.vibrate?.(15);
			act(i, true);
		}, LONG_PRESS);
	}

	function release() {
		clearTimeout(timer);
	}

	function click(event: MouseEvent) {
		const i = cellOf(event);
		if (i < 0) return;
		// the long press already did its part
		if (held) {
			held = false;
			return;
		}
		act(i, false);
	}

	function onkeydown(event: KeyboardEvent) {
		const at = place(focus);
		let row = at.row;
		let column = at.column;
		if (event.key === 'ArrowUp') row--;
		else if (event.key === 'ArrowDown') row++;
		else if (event.key === 'ArrowLeft') column--;
		else if (event.key === 'ArrowRight') column++;
		else if (event.key === 'Enter' || event.key === ' ') {
			event.preventDefault();
			act(focus, false);
			return;
		} else if (event.key.toLowerCase() === 'f' && !event.ctrlKey && !event.metaKey && !event.altKey) {
			event.preventDefault();
			act(focus, !flagging);
			return;
		} else return;
		event.preventDefault();
		row = Math.max(0, Math.min(grid.rows - 1, row));
		column = Math.max(0, Math.min(grid.columns - 1, column));
		focus = grid.cellAt(row, column);
		(document.querySelector(`[data-cell="${focus}"]`) as HTMLElement | null)?.focus();
	}

	/** where a cell sits on screen */
	function place(i: number) {
		const r = Math.floor(i / width);
		const c = i % width;
		return turned ? { row: c, column: r } : { row: r, column: c };
	}

	function label(i: number): string {
		const value = cells[i];
		const r = Math.floor(i / width) + 1;
		const c = (i % width) + 1;
		const where = tr(`Zeile ${r}, Spalte ${c}`, `Row ${r}, column ${c}`);
		const what =
			value === '.' || value === PRESSED
				? tr('verdeckt', 'covered')
				: value === 'F'
					? tr('Flagge', 'flag')
					: value === 'W'
						? tr('Flagge ohne Mine', 'flag without a mine')
						: value === '*'
							? tr('Mine', 'mine')
							: value === 'X'
								? tr('Mine, explodiert', 'mine, went off')
								: value === '0'
									? tr('leer', 'empty')
									: value;
		return `${where}: ${what}`;
	}
</script>

<div class="fit" bind:clientWidth={room}>
	<span class="probe" bind:clientHeight={tall} aria-hidden="true"></span>
	{#if cell}
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<div
			class="board"
			class:disabled
			class:big={cell >= 34}
			style:--cell="{cell}px"
			role="grid"
			tabindex="-1"
			aria-label={tr(
				`Minenfeld, ${width} mal ${height}. Enter öffnet, F setzt eine Flagge.`,
				`Minefield, ${width} by ${height}. Enter opens, F places a flag.`
			)}
			onpointerdown={down}
			onpointerup={release}
			onpointercancel={release}
			onpointerleave={release}
			onclick={click}
			oncontextmenu={(event) => event.preventDefault()}
			{onkeydown}
		>
			{#each { length: grid.rows }, r (r)}
				<div class="line" role="row">
					{#each { length: grid.columns }, c (c)}
						{@const i = grid.cellAt(r, c)}
						{@const value = cells[i]}
						{@const covered = value === '.' || value === 'F' || value === 'W' || value === PRESSED}
						<button
							type="button"
							role="gridcell"
							class="cell n{value}"
							class:covered
							class:pressed={value === PRESSED}
							class:alt={(r + c) % 2 === 1}
							class:boom={value === 'X'}
							class:start={i === start && !disabled}
							data-cell={i}
							tabindex={i === focus ? 0 : -1}
							aria-label={label(i)}
						>
							{#if value === 'F' || value === 'W'}
								<span class="flag"><Flag size={flag} /></span>
								{#if value === 'W'}<span class="wrong" aria-hidden="true"><PixelIcon name="cross" size={icon} /></span>{/if}
							{:else if value === '*' || value === 'X'}
								<span class="mine"><PixelIcon name="mine" size={icon} /></span>
							{:else if value >= '1' && value <= '8'}
								<span class="digit">{value}</span>
							{/if}
						</button>
					{/each}
				</div>
			{/each}
		</div>
	{/if}
</div>

<style>
	/* a board that can't shrink further (hard on phones) scrolls sideways inside, never the page */
	.fit {
		position: relative;
		display: flex;
		width: 100%;
		overflow-x: auto;
	}

	/* measures the height GameShell leaves for the game */
	.probe {
		position: absolute;
		top: 0;
		left: 0;
		width: 0;
		height: var(--room, 0px);
		visibility: hidden;
	}

	/* numbers in the classic colours, lighter on the dark theme's dark cells */
	.board {
		--n1: var(--lapis);
		--n2: color-mix(in oklab, var(--grass) 45%, var(--ink));
		--n3: color-mix(in oklab, var(--redstone) 75%, var(--ink));
		--n4: var(--ender);
		--n5: var(--dirt);
		--n6: color-mix(in oklab, var(--diamond) 45%, var(--ink));
		--n7: var(--ink);
		--n8: var(--ink-soft);
		--covered: color-mix(in srgb, var(--lava) 72%, var(--white));
		--covered-alt: color-mix(in srgb, var(--lava) 86%, var(--white));
		--open: var(--white);
		--open-alt: color-mix(in srgb, var(--ink) 5%, var(--white));
		--line: color-mix(in srgb, var(--ink) 16%, var(--white));
	}

	@media (prefers-color-scheme: dark) {
		:global(:root:not([data-theme='light'])) .board {
			--n1: var(--sky);
			--n4: var(--amethyst);
			--n5: var(--lava);
			--covered: color-mix(in srgb, var(--lava) 62%, var(--white));
			--covered-alt: color-mix(in srgb, var(--lava) 74%, var(--white));
		}
	}

	:global(:root[data-theme='dark']) .board {
		--n1: var(--sky);
		--n4: var(--amethyst);
		--n5: var(--lava);
		--covered: color-mix(in srgb, var(--lava) 62%, var(--white));
		--covered-alt: color-mix(in srgb, var(--lava) 74%, var(--white));
	}

	.board {
		display: grid;
		flex: none;
		width: fit-content;
		/* centred while it fits; when it scrolls it starts at its left edge (centring would cut it off) */
		margin-inline: auto;
		padding: 4px;
		background: var(--ink);
		box-shadow: var(--drop);
		/* taps open at once, no double-tap zoom, no menu or selection on a long press */
		touch-action: manipulation;
		user-select: none;
		-webkit-user-select: none;
		-webkit-touch-callout: none;
	}

	.line {
		display: flex;
	}

	.cell {
		position: relative;
		display: grid;
		place-items: center;
		width: var(--cell);
		height: var(--cell);
		padding: 0;
		border: 0;
		box-shadow: inset -1px -1px 0 var(--line);
		background: var(--open);
		color: var(--ink);
		cursor: default;
		-webkit-tap-highlight-color: transparent;
	}

	.cell.alt {
		background: var(--open-alt);
	}

	/* covered cells are raised blocks: light top left, dark bottom right */
	.cell.covered {
		background: var(--covered);
		box-shadow:
			inset 3px 3px 0 color-mix(in srgb, #fff 40%, transparent),
			inset -3px -3px 0 color-mix(in srgb, #000 24%, transparent);
		cursor: pointer;
	}

	.cell.covered.alt {
		background: var(--covered-alt);
	}

	.cell.covered:hover {
		filter: brightness(1.06);
	}

	/* on its way to the server: pushed in */
	.cell.pressed {
		box-shadow: inset 2px 2px 0 color-mix(in srgb, #000 18%, transparent);
	}

	.cell:focus-visible {
		outline: 3px solid var(--lapis);
		outline-offset: -3px;
		z-index: 1;
	}

	.cell.boom {
		background: var(--redstone);
		color: var(--on-tone);
		animation: boom 0.5s steps(4) both;
	}

	@keyframes boom {
		from {
			background: var(--gold);
		}
	}

	/* the daily's opening: where everyone starts */
	.cell.start::after {
		content: '';
		position: absolute;
		inset: 30%;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--lava) 70%, transparent);
		pointer-events: none;
	}

	.digit {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
	}

	.big .digit {
		font-size: var(--pix-3);
		line-height: 28px;
	}

	.n1 .digit { color: var(--n1); }
	.n2 .digit { color: var(--n2); }
	.n3 .digit { color: var(--n3); }
	.n4 .digit { color: var(--n4); }
	.n5 .digit { color: var(--n5); }
	.n6 .digit { color: var(--n6); }
	.n7 .digit { color: var(--n7); }
	.n8 .digit { color: var(--n8); }

	.flag {
		display: grid;
	}

	.wrong {
		position: absolute;
		display: grid;
		color: var(--ink);
	}

	.mine {
		display: grid;
		color: var(--ink);
	}

	.boom .mine {
		color: #16120f;
	}

	.disabled .cell {
		cursor: default;
	}

	.disabled .cell.covered:hover {
		filter: none;
	}
</style>
