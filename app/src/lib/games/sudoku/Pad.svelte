<script lang="ts">
	/** Number pad and tools: digits with how many are left, notes, erase, undo, redo. */
	let {
		counts,
		notesMode,
		canUndo,
		canRedo,
		disabled = false,
		ondigit,
		onerase,
		onnotes,
		onundo,
		onredo
	}: {
		/** how often each digit 1–9 is on the board */
		counts: number[];
		notesMode: boolean;
		canUndo: boolean;
		canRedo: boolean;
		disabled?: boolean;
		ondigit: (digit: number) => void;
		onerase: () => void;
		onnotes: () => void;
		onundo: () => void;
		onredo: () => void;
	} = $props();
</script>

<div class="pad">
	<div class="digits" role="group" aria-label="Ziffern">
		{#each [1, 2, 3, 4, 5, 6, 7, 8, 9] as d (d)}
			<button
				class="digit"
				class:done={counts[d - 1] >= 9}
				{disabled}
				aria-label="{d}{notesMode ? ' als Notiz' : ''}, noch {Math.max(0, 9 - counts[d - 1])}"
				onclick={() => ondigit(d)}
			>
				<span class="num">{d}</span>
				<small>{Math.max(0, 9 - counts[d - 1])}</small>
			</button>
		{/each}
	</div>
	<div class="tools" role="group" aria-label="Werkzeuge">
		<button class="tool" class:on={notesMode} aria-pressed={notesMode} {disabled} onclick={onnotes}>
			Notizen <span class="state">{notesMode ? 'an' : 'aus'}</span>
		</button>
		<button class="tool" {disabled} onclick={onerase}>Löschen</button>
		<button class="tool" disabled={disabled || !canUndo} onclick={onundo}>Zurück</button>
		<button class="tool" disabled={disabled || !canRedo} onclick={onredo}>Vor</button>
	</div>
</div>

<style>
	.pad {
		display: grid;
		gap: 10px;
	}

	.digits {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 6px;
	}

	/* phones: one row of nine under the board */
	@media (max-width: 1099px) {
		.digits {
			grid-template-columns: repeat(9, 1fr);
		}
	}

	.digit {
		display: grid;
		place-items: center;
		gap: 2px;
		min-height: 52px;
		padding: 4px 0;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
		cursor: pointer;
		transition: transform var(--fast) var(--ease);
	}

	.digit .num {
		line-height: 1;
	}

	@media (min-width: 1100px) {
		.digit {
			min-height: clamp(46px, calc(var(--room, 600px) / 8.5), 64px);
		}

		.digit .num {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	.digit small {
		font-size: 0.7rem;
		font-weight: 800;
		opacity: 0.6;
	}

	.digit.done {
		opacity: 0.45;
	}

	.digit:active,
	.tool:active {
		transform: translateY(2px);
	}

	.tools {
		display: grid;
		grid-template-columns: repeat(2, 1fr);
		gap: 6px;
	}

	@media (max-width: 1099px) {
		.tools {
			grid-template-columns: repeat(4, 1fr);
		}
	}

	.tool {
		min-height: 38px;
		padding: 6px 8px;
		border: 0;
		background: color-mix(in srgb, var(--night-fg) 10%, transparent);
		color: inherit;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--night-fg) 30%, transparent);
		font-weight: 800;
		cursor: pointer;
	}

	.tool.on {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.state {
		font-size: 0.75rem;
		text-transform: uppercase;
		opacity: 0.8;
	}

	button:disabled {
		cursor: default;
		opacity: 0.45;
	}
</style>
