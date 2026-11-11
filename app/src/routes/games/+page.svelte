<script lang="ts">
	import { tr } from '$lib/i18n';
	import { account, api } from '$lib/account.svelte';
	import GameCard, { type TodayGame } from '$lib/components/GameCard.svelte';
	import GamecenterCards from '$lib/gamecenter/GamecenterCards.svelte';
	import { GAMES } from '$lib/games';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	interface Today {
		today: string;
		games: Record<string, TodayGame>;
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

</script>

<svelte:head>
	<title>Games · mrxmrq</title>
	<meta name="description" content={tr('Wordle, Sudoku, Logikrätsel, Pixelsweeper und Snake im Browser, dazu meine Spiele zum Download', 'Wordle, Sudoku, logic puzzles, Pixelsweeper and Snake in the browser, plus my own games to download')} />
</svelte:head>

<McHero
	tone="amethyst"
	eyebrow="Games"
	title="Games"
	lead={tr(
		'Spiele für zwischendurch und für die Runde mit Freunden, direkt im Browser: jeden Tag Wordle, Sudoku und ein Logikrätsel, dazu Snake, Schach, Pixel-Quiz, Pixel-Pasch, Pixel-Ships und Stadt, Land, Fluss.',
		'Games for in between and for a round with friends, right in the browser: Wordle, Sudoku and a logic puzzle every day, plus Snake, chess, Pixel-Quiz, Pixel-Pasch, Pixel-Ships and Stadt, Land, Fluss.'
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
				<GameCard {game} day={today?.games[game.id]} index={i} />
			{/each}
		</div>
	</div>
</section>

<section class="band teeth" data-tone="gold" aria-labelledby="gamecenter-h">
	<BandDeco seed={23} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="gamecenter-h" class="h-band">Gamecenter</h2>
				<p class="soft">
					{tr(
						'Jedes Spiel bringt Coins. Dazu Quests, Abzeichen, Spieler-Profile und ein Spielautomat.',
						'Every game brings coins. Plus quests, badges, player profiles and a slot machine.'
					)}
				</p>
			</div>
			<a class="btn small" href="/gamecenter/">{tr('Zum Gamecenter →', 'To the Gamecenter →')}</a>
		</div>
		<GamecenterCards />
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
