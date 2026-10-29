<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
	import Sea from './Sea.svelte';
	import {
		FLEET, fits, heldCells, heldPlaced, holdAt, label, occupied, randomLayout, shipCells, type Heading, type Layout, type Placed
	} from './rules';
	import { sounds } from './sounds';

	/**
	 * Placing the fleet before a game: pick a ship from the dock (held by its bow) or a placed one on
	 * the sea (held where it was tapped), turn it with "Drehen", R (Shift+R back) or a right click,
	 * and put it down. It turns in all four directions around the part it is held by (marked on the
	 * sea); the sea shows in green where it fits and in red where not. Ships may touch, never overlap or stick out. "Zufällig" places all five, "Letzte"
	 * brings back the fleet of the last game. Works with a mouse, by touch (tap the cell) and with
	 * the keyboard (arrow keys on the sea, Enter puts the ship down).
	 */
	let {
		layout = $bindable(),
		locked = false,
		last = null
	}: {
		layout: Layout;
		/** ready: the fleet can't change until "Doch nicht bereit" */
		locked?: boolean;
		/** the fleet of the last game, if there is one */
		last?: Placed[] | null;
	} = $props();

	let selected = $state<number | null>(layout.findIndex((p) => p === null) >= 0 ? layout.findIndex((p) => p === null) : null);
	/** where the ship in hand points from the part it is held by, and that part */
	let heading = $state<Heading>(0);
	let grab = $state(0);
	let hover = $state<number | null>(null);
	let cursor = $state<number | null>(null);
	let note = $state<string | null>(null);

	const ARROWS = ['→', '↓', '←', '↑'];
	const HEADINGS = $derived([tr('nach rechts', 'to the right'), tr('nach unten', 'down'), tr('nach links', 'to the left'), tr('nach oben', 'up')]);

	const placedShips = $derived(
		layout.flatMap((p, i) => (p ? [{ cells: shipCells(p.cell, p.dir, FLEET[i].size) ?? [] }] : []))
	);

	/** the ship in hand at the cell under the pointer (or the cursor), green if it fits */
	const ghost = $derived.by(() => {
		const at = hover ?? cursor;
		if (selected === null || at === null || locked) return null;
		// the part that lies on the sea (red if the rest sticks out)
		const size = FLEET[selected].size;
		const cells = heldCells(at, heading, size, grab).filter((c): c is number => c !== null);
		const placed = heldPlaced(at, heading, size, grab);
		return { cells, pivot: at, ok: !!placed && fits(layout, selected, placed.cell, placed.dir) };
	});

	const placedCount = $derived(layout.filter(Boolean).length);

	function nextFree(after: number): number | null {
		for (let step = 1; step <= FLEET.length; step++) {
			const i = (after + step) % FLEET.length;
			if (!layout[i]) return i;
		}
		return null;
	}

	function pick(cell: number) {
		if (locked) return;
		const owner = occupied(layout).get(cell);
		const placed = selected === null ? null : heldPlaced(cell, heading, FLEET[selected].size, grab);
		if (selected !== null && placed && fits(layout, selected, placed.cell, placed.dir)) {
			layout[selected] = placed;
			sounds.place();
			note = null;
			selected = nextFree(selected);
			grab = 0;
			return;
		}
		if (owner !== undefined) {
			// a placed ship: take it back into the hand where it was tapped, so it turns around that part
			// (a ship in hand that wasn't put down yet goes back to the dock)
			({ heading, grab } = holdAt(layout[owner]!, FLEET[owner].size, cell));
			selected = owner;
			layout[owner] = null;
			note = tr(`${FLEET[owner].name} in der Hand: neu ablegen.`, `${FLEET[owner].name} in hand: put it down again.`);
			return;
		}
		if (selected !== null) note = tr(
				`${FLEET[selected].name} passt hier nicht hin: über den Rand oder auf ein anderes Schiff.`,
				`${FLEET[selected].name} doesn’t fit here: over the edge or onto another ship.`
			);
	}

	/** a quarter turn around the held part, clockwise (or back) */
	function rotate(back = false) {
		if (locked || selected === null) return;
		heading = ((heading + (back ? 3 : 1)) % 4) as Heading;
	}

	function shuffle() {
		if (locked) return;
		layout = randomLayout();
		selected = null;
		note = null;
		sounds.place();
	}

	function clear() {
		if (locked) return;
		layout = FLEET.map(() => null);
		selected = 0;
		note = null;
	}

	function restore() {
		if (locked || !last) return;
		layout = last.map((p) => ({ ...p }));
		selected = null;
		note = null;
	}

	/** keys work on the whole page while a ship is in hand (not while typing, e.g. the chat) */
	function onkeydown(event: KeyboardEvent) {
		if (locked || selected === null || event.ctrlKey || event.metaKey || event.altKey) return;
		if ((event.target as HTMLElement).closest('input, select, textarea')) return;
		if (event.key === 'r' || event.key === 'R') {
			event.preventDefault();
			rotate(event.shiftKey);
		} else if (event.key === 'Escape' && selected !== null && !layout[selected]) {
			selected = null;
		}
	}
</script>

<svelte:window {onkeydown} />

<div class="placement" class:locked>
	<div class="dock" role="radiogroup" aria-label={tr('Schiffe', 'Ships')}>
		{#each FLEET as ship, i (ship.id)}
			{@const placed = layout[i]}
			<button
				type="button"
				class="pick"
				class:on={selected === i}
				class:placed={!!placed}
				role="radio"
				aria-checked={selected === i}
				disabled={locked}
				onclick={() => {
					if (placed) {
						heading = placed.dir === 'h' ? 0 : 1;
						layout[i] = null;
					}
					selected = i;
					grab = 0;
					note = null;
				}}
			>
				<span class="hull" style:--n={ship.size} aria-hidden="true">
					{#each { length: ship.size }, k (k)}<span></span>{/each}
				</span>
				<span class="pname">{ship.name}</span>
				<span class="where">{placed ? label(placed.cell) : selected === i ? tr('in der Hand', 'in hand') : tr('im Hafen', 'in port')}</span>
			</button>
		{/each}
	</div>

	<!-- svelte-ignore a11y_no_static_element_interactions -->
	<div
		class="board"
		oncontextmenu={(event) => {
			if (locked || selected === null) return;
			event.preventDefault();
			rotate();
		}}
	>
		<Sea
			name={tr('Deine Aufstellung', 'Your fleet')}
			ships={placedShips}
			{ghost}
			interactive={!locked}
			bind:cursor
			onpick={pick}
			onhover={(c) => (hover = c)}
		/>
	</div>

	<div class="tools">
		<button type="button" class="btn small" onclick={() => rotate()} disabled={locked || selected === null}>
			{tr('Drehen', 'Turn')} ↻ <span class="arrow" aria-label={HEADINGS[heading]}>{ARROWS[heading]}</span>
		</button>
		<button type="button" class="btn small" onclick={shuffle} disabled={locked}>{tr('Zufällig', 'Random')}</button>
		{#if last}<button type="button" class="btn small" onclick={restore} disabled={locked}>{tr('Letzte Aufstellung', 'Last fleet')}</button>{/if}
		<button type="button" class="btn small" onclick={clear} disabled={locked || placedCount === 0}>{tr('Leeren', 'Clear')}</button>
	</div>
	<p class="hint" role="status">
		{#if locked}
			{tr('Deine Flotte steht. Zum Ändern erst „Doch nicht bereit“.', 'Your fleet is set. To change it, first “Not ready after all”.')}
		{:else if note}
			{note}
		{:else if placedCount === FLEET.length}
			{tr('Alle fünf Schiffe stehen. Antippen nimmt eines wieder auf.', 'All five ships are placed. Tap one to pick it up again.')}
		{:else if selected !== null}
			{tr(`${FLEET[selected].name} (${FLEET[selected].size} Felder): ein Feld wählen.`, `${FLEET[selected].name} (${FLEET[selected].size} cells): pick a cell.`)}
			<span class="keys">
				{#if i18n.lang === 'en'}
					Turn with <kbd>R</kbd> (back <kbd>Shift</kbd>+<kbd>R</kbd>) or a right click, around the marked part.
				{:else}
					Drehen mit <kbd>R</kbd> (zurück <kbd>Shift</kbd>+<kbd>R</kbd>) oder Rechtsklick, um den markierten Teil.
				{/if}
			</span>
		{:else}
			{tr('Wähle ein Schiff aus dem Hafen.', 'Pick a ship from the port.')}
		{/if}
	</p>
</div>

<style>
	.placement {
		display: grid;
		grid-template-columns: minmax(150px, 190px) minmax(0, 1fr);
		grid-template-areas:
			'dock board'
			'tools tools'
			'hint hint';
		gap: 10px 18px;
		align-items: start;
	}

	.dock {
		grid-area: dock;
		display: grid;
		gap: 6px;
	}

	.board {
		grid-area: board;
		--sea-max: 420px;
	}

	.tools {
		grid-area: tools;
		display: flex;
		flex-wrap: wrap;
		gap: 0 8px;
	}

	.tools .btn {
		margin-block: 0 8px;
	}

	.hint {
		grid-area: hint;
		min-height: 24px;
		margin: 0;
		font-weight: 700;
	}

	@media (max-width: 640px) {
		.placement {
			grid-template-columns: minmax(0, 1fr);
			grid-template-areas: 'board' 'dock' 'tools' 'hint';
		}

		.dock {
			grid-template-columns: repeat(auto-fill, minmax(140px, 1fr));
		}
	}

	.pick {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr);
		grid-template-areas: 'hull hull' 'name where';
		gap: 4px 8px;
		padding: 8px 10px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		font: inherit;
		text-align: left;
		cursor: pointer;
		margin: 2px;
		transition: transform var(--fast) var(--ease);
	}

	.pick:hover:not(:disabled) {
		transform: translateY(-2px);
	}

	.pick.on {
		background: color-mix(in srgb, var(--grass) 30%, var(--white));
		box-shadow: var(--outline-thin), inset 4px 0 0 var(--grass);
	}

	.pick.placed:not(.on) {
		opacity: 0.7;
	}

	.pick:disabled {
		cursor: default;
	}

	.hull {
		grid-area: hull;
		display: flex;
		gap: 2px;
	}

	.hull span {
		width: 14px;
		height: 10px;
		background: #9aa6b2;
		box-shadow: inset 0 2px 0 #c9d2db, inset 0 -2px 0 #5f6b77;
	}

	.pname {
		grid-area: name;
		font-weight: 800;
	}

	.where {
		grid-area: where;
		justify-self: end;
		font-size: 0.75rem;
		font-weight: 700;
		color: var(--ink-soft);
	}

	.arrow {
		display: inline-block;
		width: 1.2em;
		text-align: center;
	}

	.keys kbd {
		padding: 1px 5px;
		background: color-mix(in srgb, var(--ink) 10%, transparent);
		font-family: var(--font-body);
		font-weight: 800;
	}

	@media (hover: none) {
		.keys {
			display: none;
		}
	}

	.locked .board {
		opacity: 0.85;
	}

	.btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}
</style>
