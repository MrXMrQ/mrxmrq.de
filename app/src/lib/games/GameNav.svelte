<script lang="ts">
	import { DAILY_GAMES, gameHref, type Game } from '$lib/games';
	import { tr } from '$lib/i18n';
	import ScrollArrows from '$lib/components/ScrollArrows.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/**
	 * Second navigation row of the game pages, right below the site header: the four games with a
	 * puzzle of the day, then "all games" (the rest is on /games/). It keeps its place while the page changes between games (own
	 * view-transition-name). Not sticky: it never covers the game. Where the games don't fit, the
	 * row scrolls sideways and fades out at the edge that has more.
	 */
	let { game, height }: { game: Pick<Game, 'id'>; height: number } = $props();

	let list = $state<HTMLUListElement>();
	let more = $state({ left: false, right: false });

	function measure() {
		if (!list) return;
		more = { left: list.scrollLeft > 1, right: list.scrollLeft + list.clientWidth < list.scrollWidth - 1 };
	}

	$effect(() => {
		if (!list) return;
		const observer = new ResizeObserver(measure);
		observer.observe(list);
		return () => observer.disconnect();
	});

	// phones: the row scrolls sideways; show the current game without moving the page
	$effect(() => {
		const current = list?.querySelector<HTMLElement>('[aria-current="page"]');
		if (!list || !current) return;
		const chip = current.getBoundingClientRect();
		const row = list.getBoundingClientRect();
		list.scrollLeft += chip.left - row.left - (row.width - chip.width) / 2;
		measure();
	});
</script>

<nav class="game-nav" style:--nav-h="{height}px" aria-label={tr('Spiel wechseln', 'Switch game')}>
	<div class="wrap row">
		<div class="strip">
			<ul class="games" class:more-left={more.left} class:more-right={more.right} bind:this={list} onscroll={measure}>
				{#each DAILY_GAMES as other (other.id)}
					<li>
						<a class="chip" data-tone={other.tone} href={gameHref(other.id)} aria-current={other.id === game.id ? 'page' : undefined}>
							<PixelIcon name={other.icon} size={16} />
							<span>{other.name}</span>
						</a>
					</li>
				{/each}
				<li><a class="chip all" href="/games/">{tr('Alle Spiele →', 'All games →')}</a></li>
			</ul>
			<ScrollArrows row={list} {more} />
		</div>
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
		height: 100%;
	}

	.strip {
		--arrow-inset: 6px;
		position: relative;
		display: flex;
		min-width: 0;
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
		overscroll-behavior-x: contain;
		scrollbar-width: none;
		padding-block: 4px;
	}

	.games::-webkit-scrollbar {
		display: none;
	}

	/* more games beyond the edge: fade it out */
	.games.more-right {
		mask-image: linear-gradient(90deg, #000 calc(100% - 48px), transparent);
	}

	.games.more-left {
		mask-image: linear-gradient(90deg, transparent, #000 48px);
	}

	.games.more-left.more-right {
		mask-image: linear-gradient(90deg, transparent, #000 48px, #000 calc(100% - 48px), transparent);
	}

	.chip {
		min-height: 34px;
		font-weight: 700;
	}

	/* the way to every other game: set apart a little */
	.chip.all {
		margin-left: 8px;
		white-space: nowrap;
	}

	.chip[aria-current='page'] {
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}
</style>
