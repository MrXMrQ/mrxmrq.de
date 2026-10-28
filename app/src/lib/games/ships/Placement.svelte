<script lang="ts">
	import Sea from './Sea.svelte';
	import { FLEET, fits, label, occupied, randomLayout, SIZE, shipCells, type Dir, type Layout, type Placed } from './rules';
	import { sounds } from './sounds';

	/**
	 * Placing the fleet before a game: pick a ship from the dock (or a placed one on the sea), turn
	 * it with "Drehen" or R, and put it down; the sea shows in green where it fits and in red
	 * where not. Ships may touch, never overlap or stick out. "Zufällig" places all five, "Letzte"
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
	let dir = $state<Dir>('h');
	let hover = $state<number | null>(null);
	let cursor = $state<number | null>(null);
	let note = $state<string | null>(null);

	const placedShips = $derived(
		layout.flatMap((p, i) => (p ? [{ cells: shipCells(p.cell, p.dir, FLEET[i].size) ?? [] }] : []))
	);

	/** the ship in hand at the cell under the pointer (or the cursor), green if it fits */
	const ghost = $derived.by(() => {
		const at = hover ?? cursor;
		if (selected === null || at === null || locked) return null;
		// the part that lies on the sea (red if the rest sticks out)
		const cells: number[] = [];
		for (let i = 0; i < FLEET[selected].size; i++) {
			const x = (at % SIZE) + (dir === 'h' ? i : 0);
			const y = Math.floor(at / SIZE) + (dir === 'v' ? i : 0);
			if (x < SIZE && y < SIZE) cells.push(y * SIZE + x);
		}
		return { cells, ok: fits(layout, selected, at, dir) };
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
		if (selected !== null && fits(layout, selected, cell, dir)) {
			layout[selected] = { cell, dir };
			sounds.place();
			note = null;
			selected = nextFree(selected);
			return;
		}
		if (owner !== undefined) {
			// a placed ship: take it back into the hand
			// (a ship in hand that wasn't put down yet goes back to the dock)
			const placed = layout[owner];
			selected = owner;
			dir = placed?.dir ?? dir;
			layout[owner] = null;
			note = `${FLEET[owner].name} in der Hand: neu ablegen.`;
			return;
		}
		if (selected !== null) note = `${FLEET[selected].name} passt hier nicht hin: über den Rand oder auf ein anderes Schiff.`;
	}

	function rotate() {
		if (locked) return;
		dir = dir === 'h' ? 'v' : 'h';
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

	function onkeydown(event: KeyboardEvent) {
		if (event.ctrlKey || event.metaKey || event.altKey) return;
		if (event.key === 'r' || event.key === 'R') {
			event.preventDefault();
			rotate();
		} else if (event.key === 'Escape' && selected !== null && !layout[selected]) {
			selected = null;
		}
	}
</script>

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="placement" class:locked {onkeydown}>
	<div class="dock" role="radiogroup" aria-label="Schiffe">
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
						dir = placed.dir;
						layout[i] = null;
					}
					selected = i;
					note = null;
				}}
			>
				<span class="hull" style:--n={ship.size} aria-hidden="true">
					{#each { length: ship.size }, k (k)}<span></span>{/each}
				</span>
				<span class="pname">{ship.name}</span>
				<span class="where">{placed ? label(placed.cell) : selected === i ? 'in der Hand' : 'im Hafen'}</span>
			</button>
		{/each}
	</div>

	<div class="board">
		<Sea
			name="Deine Aufstellung"
			ships={placedShips}
			{ghost}
			interactive={!locked}
			bind:cursor
			onpick={pick}
			onhover={(c) => (hover = c)}
		/>
	</div>

	<div class="tools">
		<button type="button" class="btn small" onclick={rotate} disabled={locked || selected === null}>
			Drehen: {dir === 'h' ? 'waagrecht' : 'senkrecht'}
		</button>
		<button type="button" class="btn small" onclick={shuffle} disabled={locked}>Zufällig</button>
		{#if last}<button type="button" class="btn small" onclick={restore} disabled={locked}>Letzte Aufstellung</button>{/if}
		<button type="button" class="btn small" onclick={clear} disabled={locked || placedCount === 0}>Leeren</button>
	</div>
	<p class="hint" role="status">
		{#if locked}
			Deine Flotte steht. Zum Ändern erst „Doch nicht bereit“.
		{:else if note}
			{note}
		{:else if placedCount === FLEET.length}
			Alle fünf Schiffe stehen. Antippen nimmt eines wieder auf.
		{:else if selected !== null}
			{FLEET[selected].name} ({FLEET[selected].size} Felder): ein Feld wählen. <span class="keys">Drehen mit <kbd>R</kbd>.</span>
		{:else}
			Wähle ein Schiff aus dem Hafen.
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
