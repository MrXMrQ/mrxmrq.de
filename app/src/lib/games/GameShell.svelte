<script lang="ts">
	import type { Snippet } from 'svelte';
	import { GAMES, gameHref, type Game } from '$lib/games';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/**
	 * The playing screen of a game: a compact header (title, figures, the other games) and the game
	 * itself, one screen high on desktop. `side` sits left of the game, `aside` right of it; below
	 * 1100px both move under the game. Leaderboards and statistics follow as bands below.
	 */
	let {
		game,
		eyebrow,
		status,
		side,
		aside,
		children
	}: {
		game: Game;
		eyebrow: string;
		status?: Snippet;
		side?: Snippet;
		aside?: Snippet;
		children: Snippet;
	} = $props();
</script>

<section class="band stage" data-band="night" aria-labelledby="game-title">
	<BandDeco stars seed={60 + game.id.length} count={4} />
	<div class="wrap frame">
		<header class="head">
			<div class="title">
				<span class="ico" data-tone={game.tone}><PixelIcon name={game.icon} size={24} /></span>
				<div>
					<p class="eyebrow">{eyebrow}</p>
					<h1 id="game-title" class="name">{game.name}</h1>
				</div>
			</div>
			{#if status}
				<div class="status">{@render status()}</div>
			{/if}
			<nav class="switch" aria-label="Games und Bestenlisten">
				<ul>
					{#each GAMES as other (other.id)}
						<li>
							<a
								class="chip"
								data-tone={other.tone}
								href={gameHref(other.id)}
								aria-current={other.id === game.id ? 'page' : undefined}
							>
								<PixelIcon name={other.icon} size={16} />
								<span>{other.name}</span>
							</a>
						</li>
					{/each}
					<li><a class="chip jump" href="#bestenlisten">Bestenlisten ↓</a></li>
					<li><a class="chip jump" href="#statistik">Statistik ↓</a></li>
				</ul>
			</nav>
		</header>

		<div class="layout" class:with-side={!!side} class:with-aside={!!aside}>
			{#if side}<aside class="side" aria-label="Neben dem Spiel">{@render side()}</aside>{/if}
			<div class="main">{@render children()}</div>
			{#if aside}<aside class="aside" aria-label="Spielhilfe">{@render aside()}</aside>{/if}
		</div>
	</div>
</section>

<style>
	/* one screen: the header of the site above, the game fills the rest */
	.stage {
		/* height left for the game itself below this header (boards size themselves to it) */
		--room: calc(100svh - var(--header-h) - 236px);
		display: flex;
		min-height: calc(100svh - var(--header-h));
		padding-block: 16px 28px;
	}

	.frame {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 12px 20px;
	}

	.title {
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.ico {
		display: grid;
		place-items: center;
		width: 48px;
		height: 48px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.eyebrow {
		margin: 0 0 6px;
		opacity: 0.75;
	}

	.name {
		margin: 0;
		font-size: var(--pix-4);
		line-height: 1;
		text-transform: uppercase;
		text-shadow: 3px 3px 0 color-mix(in oklab, var(--band-bg) 70%, #000);
	}

	.status {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}

	.switch {
		flex-basis: 100%;
	}

	.switch ul {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.switch .chip {
		min-height: 34px;
		font-weight: 700;
	}

	.switch .chip[aria-current='page'] {
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.switch .jump {
		background: transparent;
		color: inherit;
		box-shadow: none;
		text-decoration: underline 2px;
		text-underline-offset: 4px;
	}

	@media (min-width: 1100px) {
		.switch {
			flex-basis: auto;
			margin-left: auto;
		}
	}

	.layout {
		display: grid;
		flex: 1;
		grid-template-columns: minmax(0, 1fr);
		align-items: start;
		gap: 20px 28px;
	}

	/* below the game on smaller screens */
	.side {
		order: 2;
	}

	.aside {
		order: 3;
	}

	@media (min-width: 1100px) {
		.layout.with-side {
			grid-template-columns: minmax(0, 250px) minmax(0, 1fr);
		}

		.layout.with-aside {
			grid-template-columns: minmax(0, 1fr) minmax(0, 270px);
		}

		.layout.with-side.with-aside {
			grid-template-columns: minmax(0, 250px) minmax(0, 1fr) minmax(0, 270px);
		}

		.side,
		.aside {
			order: 0;
		}
	}

	.main {
		display: flex;
		justify-content: center;
		min-width: 0;
	}
</style>
