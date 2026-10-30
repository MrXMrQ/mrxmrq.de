<script lang="ts">
	import { tr } from '$lib/i18n';
	import { account, api } from '$lib/account.svelte';
	import GamePreview from '$lib/components/GamePreview.svelte';
	import { GAMES, gameHref } from '$lib/games';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	interface Today {
		today: string;
		games: Record<string, { status?: string | null; streak?: number }>;
	}

	// logged in: what is solved today and the streaks (only known in the browser)
	let today = $state<Today | null>(null);
	$effect(() => {
		if (!account.user) {
			today = null;
			return;
		}
		api<Today>('games/today')
			.then((res) => (today = res))
			.catch(() => (today = null));
	});

	const STATUS = $derived<Record<string, string>>({
		won: tr('Heute gelöst', 'Solved today'),
		lost: tr('Heute nicht gelöst', 'Not solved today'),
		playing: tr('Angefangen', 'Started')
	});
</script>

<svelte:head>
	<title>Games · mrxmrq</title>
	<meta name="description" content={tr('Wordle, Sudoku, Logikrätsel und Snake im Browser, dazu meine Spiele zum Download', 'Wordle, Sudoku, logic puzzles and Snake in the browser, plus my own games to download')} />
</svelte:head>

<McHero
	tone="amethyst"
	eyebrow="Games"
	title="Games"
	lead={tr(
		'Spiele für zwischendurch und für die Runde mit Freunden, direkt im Browser: jeden Tag Wordle, Sudoku und ein Logikrätsel, dazu Snake, Schach, Pixel-Quiz, Pixel-Pasch und Pixel-Ships.',
		'Games for in between and for a round with friends, right in the browser: Wordle, Sudoku and a logic puzzle every day, plus Snake, chess, Pixel-Quiz, Pixel-Pasch and Pixel-Ships.'
	)}
/>

<section class="band teeth" data-band="night" aria-labelledby="browser-h">
	<BandDeco stars seed={21} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="browser-h" class="h-band">{tr('Im Browser', 'In the browser')}</h2>
				<p class="soft">{tr('Ohne Download und ohne Anmeldung. Mit Konto zählen deine Serien.', 'No download, no sign-up. With an account your streaks count.')}</p>
			</div>
		</div>
		<div class="grid games">
			{#each GAMES as game, i (game.id)}
				<a class="box game" data-tone={game.tone} href={gameHref(game.id)} style:--i={i % 4} use:reveal>
					<GamePreview id={game.id} />
					<span class="body">
						<span class="h3">{game.name}</span>
						<span class="tagline">{game.tagline}</span>
						{#if today?.games[game.id]}
							{@const mine = today.games[game.id]}
							<span class="today">
								<span class="mark" class:done={mine.status === 'won'}>{mine.status ? (STATUS[mine.status] ?? tr('Heute offen', 'Open today')) : tr('Heute offen', 'Open today')}</span>
								{#if mine.streak}<span class="streak">{tr('Serie', 'Streak')} {mine.streak}</span>{/if}
							</span>
						{/if}
						<span class="foot">
							<span class="go mono">{game.planned ? tr('Vorschau', 'Preview') : tr('Spielen', 'Play')} <span class="arrow">→</span></span>
							{#if game.planned}<span class="sticker soon">{tr('Bald', 'Soon')}</span>{/if}
						</span>
					</span>
				</a>
			{/each}
		</div>
	</div>
</section>

<section class="band teeth" data-tone="lava" aria-labelledby="download-h">
	<BandDeco seed={22} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="download-h" class="h-band">{tr('Zum Download', 'To download')}</h2>
				<p class="soft">{tr('Meine eigenen Spiele für den Rechner', 'My own games for your computer')}</p>
			</div>
		</div>
		<div class="box flat empty" use:reveal>
			<span class="sticker" data-tone="gold">{tr('Kommt bald', 'Coming soon')}</span>
			<p>{tr('Hier gibt es meine Spiele zum Herunterladen, sobald das erste fertig ist.', 'My games will be here to download as soon as the first one is finished.')}</p>
			<a class="btn small" href="/games/downloads/">{tr('Zu den Downloads →', 'To the downloads →')}</a>
		</div>
	</div>
</section>

<style>
	.games {
		--min: 250px;
		gap: 24px 20px;
	}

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

	.empty {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 12px 20px;
		max-width: 720px;
	}

	.empty p {
		flex: 1 1 260px;
		margin: 0;
		font-weight: 600;
	}

	.empty .btn {
		margin-block: 0;
	}
</style>
