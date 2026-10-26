<script lang="ts">
	import { GAMES, gameHref, type Game } from '$lib/games';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/**
	 * Second navigation row of the game pages, right below the site header: every game (in the
	 * order of GAMES) and, where a game has them, jumps to its leaderboards and statistics. It keeps its place while the
	 * page changes between games (own view-transition-name). Not sticky: it never covers the game.
	 */
	let { game, height, jumps = true }: { game: Pick<Game, 'id'>; height: number; jumps?: boolean } = $props();

	let list = $state<HTMLUListElement>();

	// phones: the row scrolls sideways; show the current game without moving the page
	$effect(() => {
		const current = list?.querySelector<HTMLElement>('[aria-current="page"]');
		if (!list || !current) return;
		const chip = current.getBoundingClientRect();
		const row = list.getBoundingClientRect();
		list.scrollLeft += chip.left - row.left - (row.width - chip.width) / 2;
	});
</script>

<nav class="game-nav" style:--nav-h="{height}px" aria-label="Games">
	<div class="wrap row">
		<ul class="games" bind:this={list}>
			{#each GAMES as other (other.id)}
				<li>
					<a class="chip" data-tone={other.tone} href={gameHref(other.id)} aria-current={other.id === game.id ? 'page' : undefined}>
						<PixelIcon name={other.icon} size={16} />
						<span>{other.name}</span>
					</a>
				</li>
			{/each}
		</ul>
		{#if jumps}
			<ul class="jumps">
				<li><a href="#bestenlisten">Bestenlisten ↓</a></li>
				<li><a href="#statistik">Statistik ↓</a></li>
			</ul>
		{/if}
	</div>
</nav>

<style>
	.game-nav {
		height: var(--nav-h);
		background: var(--paper-2);
		box-shadow: inset 0 -2px 0 var(--line);
		view-transition-name: game-nav;
	}

	.row {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		height: 100%;
	}

	ul {
		display: flex;
		align-items: center;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	/* one row that scrolls sideways when it does not fit (phones) */
	.games {
		min-width: 0;
		overflow-x: auto;
		scrollbar-width: none;
		padding-block: 4px;
	}

	.games::-webkit-scrollbar {
		display: none;
	}

	.chip {
		min-height: 34px;
		font-weight: 700;
	}

	.chip[aria-current='page'] {
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.jumps {
		flex: none;
		gap: 16px;
		font-weight: 700;
		white-space: nowrap;
	}

	.jumps a {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	/* phones: the games need the room; the jumps are in the footer strip too */
	@media (max-width: 720px) {
		.jumps {
			display: none;
		}
	}
</style>
