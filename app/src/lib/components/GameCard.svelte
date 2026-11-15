<script module lang="ts">
	/** what the API knows about today's run of this game (accounts only) */
	export interface TodayGame {
		status?: string | null;
		streak?: number;
	}
</script>

<script lang="ts">
	import { tr } from '$lib/i18n';
	import GamePreview from '$lib/components/GamePreview.svelte';
	import { gameHref, type Game } from '$lib/games';
	import { reveal } from '$lib/minecraft/reveal';

	/** A game as a card with its picture: on /games/ and for today's puzzles on the home page. */
	let { game, day = undefined, index = 0 }: { game: Game; day?: TodayGame; index?: number } = $props();

	const STATUS = $derived<Record<string, string>>({
		won: tr('Heute gelöst', 'Solved today'),
		lost: tr('Heute nicht gelöst', 'Not solved today'),
		playing: tr('Angefangen', 'Started')
	});

	/** A name of one long word ("Pixelsweeper") can't wrap: when it is wider than the card (narrow
	 * cards, the larger pixel font of a scaled screen) it takes the next smaller sharp size. */
	function fitName(node: HTMLElement) {
		const check = () => {
			node.classList.remove('tight');
			if (node.scrollWidth > node.clientWidth + 1) node.classList.add('tight');
		};
		const observer = new ResizeObserver(check);
		observer.observe(node);
		document.fonts?.ready.then(check);
		return { destroy: () => observer.disconnect() };
	}
</script>

<a class="box game" data-tone={game.tone} href={gameHref(game.id)} style:--i={index % 4} use:reveal>
	<GamePreview id={game.id} />
	<span class="body">
		<span class="h3" use:fitName>{game.name}</span>
		<span class="tagline">{game.tagline}</span>
		{#if day}
			<span class="today">
				<span class="mark" class:done={day.status === 'won'}>{(day.status && STATUS[day.status]) || tr('Heute offen', 'Open today')}</span>
				{#if day.streak}<span class="streak">{tr('Serie', 'Streak')} {day.streak}</span>{/if}
			</span>
		{/if}
		<span class="foot">
			<span class="go mono">{game.planned ? tr('Vorschau', 'Preview') : tr('Spielen', 'Play')} <span class="arrow">→</span></span>
			{#if game.planned}<span class="sticker soon">{tr('Bald', 'Soon')}</span>{/if}
		</span>
	</span>
</a>

<style>
	.game {
		display: flex;
		flex-direction: column;
		padding: 0;
	}

	/* the screen sits in a frame of the game's tone */
	.game :global(.preview) {
		border: var(--px) solid var(--tone);
		border-bottom-width: calc(var(--px) * 2);
	}

	.body {
		display: flex;
		flex: 1;
		flex-direction: column;
		gap: 6px;
		padding: 16px 18px 18px;
	}

	.h3 {
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.h3:global(.tight) {
		font-size: var(--pix-2);
	}

	/* white, so it stands out on every tone */
	.soon {
		--tone: var(--white);
		--tone-fg: var(--ink);
		padding: 4px 8px;
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.tagline {
		font-weight: 600;
		opacity: 0.92;
	}

	.today {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		font-size: 0.8rem;
		font-weight: 800;
	}

	.mark,
	.streak {
		padding: 1px 6px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.mark.done::before {
		content: '✓ ';
	}

	.foot {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
		margin-top: auto;
		padding-top: 10px;
	}

	.go {
		text-transform: uppercase;
	}

	.arrow {
		display: inline-block;
		transition: transform var(--fast) var(--ease);
	}

	.game:hover .arrow {
		transform: translateX(5px);
	}
</style>
