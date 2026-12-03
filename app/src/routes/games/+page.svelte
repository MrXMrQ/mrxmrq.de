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
	<meta name="description" content={tr('Wordle, Sudoku, Logikrätsel, Pixelsweeper, Snake und Spiele für die Runde mit Freunden, direkt im Browser', 'Wordle, Sudoku, logic puzzles, Pixelsweeper, Snake and games for a round with friends, right in the browser')} />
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
			<!-- coins, quests and the machines: one card among the games -->
			<GamecenterCards cards={['center']} inline start={GAMES.length} />
		</div>
	</div>
</section>

<style>
	.games {
		--min: 250px;
		gap: 24px 20px;
	}
</style>
