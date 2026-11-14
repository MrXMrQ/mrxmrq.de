<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { Snippet } from 'svelte';
	import type { Game } from '$lib/games';
	import Sky from '$lib/components/Sky.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import RewardHint from '$lib/gamecenter/RewardHint.svelte';
	import GameNav from './GameNav.svelte';

	/**
	 * The playing screen of a game: the row of games below the site header, then a compact header
	 * (title, figures) and the game itself, together one screen high on desktop. Behind it the
	 * day/night sky of the page headers, so the game follows the theme (and its sunset). `side` sits left
	 * of the game, `aside` right of it; below 1100px both move under the game. Leaderboards and
	 * statistics follow as bands below. Pages of their own section (Pixel-Kino) leave out the games
	 * row with `nav={false}`.
	 */
	let {
		game,
		nav = true,
		eyebrow,
		jumps = true,
		start = false,
		status,
		side,
		aside,
		children
	}: {
		game: Pick<Game, 'id' | 'name' | 'tone' | 'icon'>;
		/** the row of games above (off outside the games section) */
		nav?: boolean;
		eyebrow: string;
		/** jumps to the leaderboards and statistics bands below, next to the title */
		jumps?: boolean;
		/** pages of lists and text line up with the title; boards stay centred */
		start?: boolean;
		status?: Snippet;
		side?: Snippet;
		aside?: Snippet;
		children: Snippet;
	} = $props();

	/** height of the games row, taken off the screen height of the stage */
	const NAV_H = $derived(nav ? 52 : 0);
	// a name with a long word that can't wrap ("Pixelsweeper") steps down a size on small phones
	const longWord = $derived(Math.max(...game.name.split(/[\s-]+/).map((w) => w.length)) > 10);
</script>

{#if nav}<GameNav {game} height={NAV_H} />{/if}

<section class="band stage" style:--nav-h="{NAV_H}px" style:--jumps-h="{jumps ? 28 : 0}px" aria-labelledby="game-title">
	<Sky />
	<div class="wrap frame">
		<header class="head">
			<div class="title">
				<span class="ico" data-tone={game.tone}><PixelIcon name={game.icon} size={24} /></span>
				<div>
					<p class="eyebrow">{eyebrow}</p>
					<h1 id="game-title" class="name" class:long-word={longWord}>{game.name}</h1>
					{#if jumps}
						<ul class="jumps">
							<li><a href="#bestenlisten">{tr('Bestenlisten ↓', 'Leaderboards ↓')}</a></li>
							<li><a href="#statistik">{tr('Statistik ↓', 'Statistics ↓')}</a></li>
							<li><RewardHint game={game.id} /></li>
						</ul>
					{:else if start}
						<p class="jumps"><RewardHint game={game.id} /></p>
					{/if}
				</div>
			</div>
			{#if status}
				<div class="status">{@render status()}</div>
			{/if}
		</header>

		<div class="layout" class:with-side={!!side} class:with-aside={!!aside}>
			{#if side}<div class="side" role="group" aria-label={tr('Neben dem Spiel', 'Beside the game')}>{@render side()}</div>{/if}
			<div class="main" class:start>{@render children()}</div>
			{#if aside}<div class="aside" role="group" aria-label={tr('Spielhilfe', 'Game help')}>{@render aside()}</div>{/if}
		</div>
	</div>
</section>

<style>
	/* one screen: the site header and the games row above, the game fills the rest */
	.stage {
		/* height left for the game itself below this header (boards size themselves to it) */
		--room: calc(100svh - var(--header-h) - var(--nav-h) - var(--jumps-h) - 190px);
		display: flex;
		min-height: calc(100svh - var(--header-h) - var(--nav-h));
		padding-block: 16px 28px;
		/* the sky of the page headers, melting into the page below */
		background: linear-gradient(180deg, var(--sky-wash), var(--paper) 92%);
	}

	/* sun and moon centred above the game, in the free space between title and figures */
	.stage :global(.orbit) {
		top: 18px;
		right: calc(50% - 28px);
	}

	/* they set within the head: the boards are translucent, on the full arc of the page headers the
	   sun would shine through the game. 18px is the room left below it on the tightest pages */
	.stage :global(.sky) {
		--arc-y: 18px;
	}

	@media (max-width: 760px) {
		.stage :global(.orbit) {
			top: 14px;
			right: 16px;
		}
	}

	.frame {
		display: flex;
		flex-direction: column;
		gap: 16px;
	}

	/* the sky is lifted out of the page while the theme changes: the game gets a layer above it,
	   or clouds and stars would pass in front of it (layout.css) */
	:global(.theme-switch) .frame {
		view-transition-name: game-frame;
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

	/* under the title, clear of the sun in the middle */
	.jumps {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 16px;
		margin: 10px 0 0;
		padding: 0;
		font-size: 0.85rem;
		list-style: none;
		font-weight: 700;
		white-space: nowrap;
	}

	/* games without coins leave the line out */
	.jumps:empty {
		display: none;
	}

	.jumps a {
		text-decoration: underline 2px;
		text-underline-offset: 4px;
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

	@media (max-width: 400px) {
		.name.long-word {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	.status {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}

	/* the sky stays behind the head of the page: clouds would sit behind the game's texts */
	.stage :global(.cloud.one) {
		display: none;
	}

	@media (max-width: 1100px) {
		.stage :global(.cloud) {
			display: none;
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

	.main.start {
		justify-content: flex-start;
	}
</style>
