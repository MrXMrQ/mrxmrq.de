<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { Snippet } from 'svelte';
	import { account, api, ApiError, errorText } from '$lib/account.svelte';
	import StatTile from '$lib/minecraft/StatTile.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { fmtDay, fmtTime } from './format';
	import type { GameStats, HistoryEntry } from './types';

	/**
	 * The player's own numbers for one game: streak, results and personal bests from the
	 * server. Guests see what an account would add. `extra` renders game-specific parts.
	 */
	let {
		game,
		tone,
		refresh = 0,
		guestNote,
		extra
	}: {
		game: string;
		tone: string;
		refresh?: number;
		/** what guests can do without an account */
		guestNote?: string;
		extra?: Snippet<[GameStats]>;
	} = $props();

	let stats = $state<GameStats | null>(null);
	let error = $state<string | null>(null);
	let guest = $state(false);

	$effect(() => {
		void refresh;
		if (!account.ready) return;
		if (!account.user) {
			guest = true;
			return;
		}
		guest = false;
		api<GameStats>(`games/${game}/stats`)
			.then((res) => ((stats = res), (error = null)))
			.catch((err) => {
				if (err instanceof ApiError && err.status === 401) guest = true;
				else error = errorText(err);
			});
	});

	const STATUS = <Record<string, string>>({
		won: tr('gelöst', 'solved'),
		lost: tr('nicht gelöst', 'not solved'),
		abandoned: tr('abgebrochen', 'abandoned')
	});

	function describe(entry: HistoryEntry): string {
		const parts = [fmtDay(entry.day), STATUS[entry.status] ?? entry.status];
		if (entry.status === 'won') parts.push(fmtTime(entry.durationMs));
		return parts.join(', ');
	}
</script>

{#if guest}
	<div class="box flat guest" use:reveal>
		<p>
			<strong>{tr('Mit einem Konto zählen deine Ergebnisse.', 'With an account your results count.')}</strong>
			{tr(
				'Dann siehst du hier deine Serien, Bestzeiten und Bestwerte, auf jedem Gerät.',
				'Then you see your streaks, best times and records here, on every device.'
			)}
			{guestNote ?? tr('Als Gast kannst du trotzdem spielen und auf die Gäste-Bestenliste kommen.', 'As a guest you can still play and get on the guest leaderboard.')}
		</p>
		<a class="btn small" data-tone="sky" href="/account/">{tr('Zum Konto →', 'To your account →')}</a>
	</div>
{:else if error}
	<p class="box flat guest" use:reveal>{error}</p>
{:else if !stats}
	<div class="loading" aria-busy="true"><span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span></div>
{:else}
	{#if stats.streak && stats.daily}
		<div class="grid tiles">
			<StatTile
				label={tr('Serie', 'Streak')}
				value={stats.streak.current}
				hint={stats.streak.today ? tr('heute gelöst', 'solved today') : tr('heute noch offen', 'still open today')} icon="star" {tone} i={0} />
			<StatTile label={tr('Beste Serie', 'Best streak')} value={stats.streak.best} hint={tr('Tage am Stück', 'days in a row')} icon="totem" tone="gold" i={1} />
			<StatTile
				label={tr('Gelöst', 'Solved')}
				value={stats.daily.won}
				hint={stats.daily.winRate == null
					? tr('noch nicht gespielt', 'not played yet')
					: tr(`von ${stats.daily.played}, ${stats.daily.winRate} %`, `of ${stats.daily.played}, ${stats.daily.winRate}%`)}
				icon="heart"
				tone="pink"
				i={2}
			/>
			<StatTile
				label={tr('Bestzeit', 'Best time')}
				text={fmtTime(stats.daily.bestMs)}
				hint={tr(`Schnitt ${fmtTime(stats.daily.averageMs)}`, `average ${fmtTime(stats.daily.averageMs)}`)} icon="clock" tone="sky" size="medium" i={3} />
		</div>

		{#if stats.daily.history.length}
			<div class="history" use:reveal>
				<h3 class="eyebrow">{tr('Die letzten Tage', 'The last days')}</h3>
				<ol aria-label={tr('Ergebnisse der letzten Tage, neueste zuerst', 'Results of the last days, newest first')}>
					{#each stats.daily.history as entry (entry.day)}
						<li class="day {entry.status}" title={describe(entry)}>
							<span class="visually-hidden">{describe(entry)}</span>
							<span aria-hidden="true">{entry.status === 'won' ? '✓' : entry.status === 'lost' ? '✗' : '·'}</span>
						</li>
					{/each}
				</ol>
			</div>
		{/if}
	{/if}
	{@render extra?.(stats)}
{/if}

<style>
	.tiles {
		--min: 200px;
	}

	.guest {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 12px 24px;
		max-width: 760px;
	}

	.guest p {
		flex: 1 1 320px;
		margin: 0;
		font-weight: 600;
	}

	.loading {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(200px, 1fr));
		gap: 16px;
	}

	.loading .skeleton {
		height: 110px;
	}

	.history {
		margin-top: 20px;
	}

	.history ol {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.day {
		display: grid;
		place-items: center;
		width: 28px;
		height: 28px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-weight: 800;
	}

	.day.won {
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.day.lost {
		background: var(--redstone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}
</style>
