<script lang="ts">
	import GamePreview from '$lib/components/GamePreview.svelte';
	import { getGame } from '$lib/games';

	/**
	 * mrxmrq.de: the site in small, put together from its own game pictures (GamePreview) under a
	 * header bar. Every card flies in on its own (--a from Stage). Phones show the first four.
	 */
	// pictures that scale with --cell (Wordle's tiles and the dice have fixed sizes)
	const IDS = ['sudoku', 'pixelsweeper', 'puzzles', 'chess', 'snake', 'pixel-ships'];
	const cards = IDS.map((id, i) => ({
		id,
		game: getGame(id),
		// from the side the card sits on, a little from below
		dx: [-170, 0, 170, -170, 0, 170][i],
		dy: [-60, -130, -60, 150, 200, 150][i],
		d: (0.12 + i * 0.08).toFixed(2)
	}));
</script>

<div class="scene" aria-hidden="true">
	<div class="head piece" style:--dy="-40px" style:--d="0.08" style:--len="0.3">
		<span class="logo"></span>
		<span class="tab on"></span>
		<span class="tab"></span>
		<span class="tab"></span>
		<span class="tab short"></span>
		<span class="coin"></span>
	</div>
	<div class="cards">
		{#each cards as card (card.id)}
			<div class="mini piece" style:--dx="{card.dx}px" style:--dy="{card.dy}px" style:--d={card.d} data-tone={card.game?.tone}>
				<GamePreview id={card.id} />
				<span class="name">{card.game?.name}</span>
			</div>
		{/each}
	</div>
</div>

<style>
	.scene {
		container-type: inline-size;
		display: grid;
		gap: 14px;
		padding: 14px;
		background: var(--paper);
	}

	/* the site's header in small: logo, tabs (the first one current), coins */
	.head {
		display: flex;
		align-items: center;
		gap: 10px;
		height: 26px;
	}

	.logo {
		width: 18px;
		height: 18px;
		background: var(--grass);
		box-shadow: var(--bevel), var(--outline-thin);
		margin-right: 6px;
	}

	.tab {
		width: 44px;
		height: 8px;
		background: var(--shade);
	}

	.tab.on {
		background: var(--gold);
		box-shadow: 0 6px 0 0 var(--gold);
	}

	.tab.short {
		width: 28px;
	}

	.coin {
		width: 30px;
		height: 12px;
		margin-left: auto;
		background: var(--gold);
		box-shadow: var(--outline-thin);
	}

	.cards {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 12px;
	}

	.mini {
		display: grid;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	/* the game pictures a size smaller, so the widest fits a third of the window */
	.mini :global(.preview) {
		--cell: 10px;
		height: 132px;
		overflow: hidden;
	}

	.name {
		padding: 6px 8px;
		background: var(--tone);
		color: var(--on-tone);
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
		box-shadow: var(--bevel);
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	@container (max-width: 460px) {
		.cards {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}

		.mini :global(.preview) {
			--cell: 8px;
			height: 112px;
		}

		.mini:nth-child(n + 5) {
			display: none;
		}

		.tab:nth-child(n + 4) {
			display: none;
		}
	}
</style>
