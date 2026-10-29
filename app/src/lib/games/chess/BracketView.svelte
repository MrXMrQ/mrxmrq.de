<script lang="ts">
	import { tr } from '$lib/i18n';
	import Bracket from '../Bracket.svelte';
	import { playHref } from './connection.svelte';
	import type { Bracket as ChessBracket, BracketMatch, Entrant } from './types';

	/**
	 * The chess bracket (on the shared Bracket): match points per player and each match's games
	 * with colours and Armageddon; a running one links to the board.
	 */
	let { bracket, entrants, me = null }: { bracket: ChessBracket; entrants: Entrant[]; me?: number | null } = $props();

	const byId = $derived(new Map(entrants.map((e) => [e.id, e])));

	function score(m: BracketMatch, entrant: number | null) {
		// points of one player over the match's games (½ for a draw); Armageddon draws count for Black
		let points = 0;
		for (const g of m.games) {
			if (g.result === '1/2-1/2' && !g.armageddon) points += 0.5;
			else if ((g.result === '1-0' && g.white === entrant) || (g.result === '0-1' && g.black === entrant)) points += 1;
			else if (g.result === '1/2-1/2' && g.armageddon && g.black === entrant) points += 1;
		}
		const whole = Math.floor(points);
		return points === whole ? String(whole) : `${whole || ''}½`;
	}

	const RESULT: Record<string, string> = { '1-0': '1–0', '0-1': '0–1', '1/2-1/2': '½–½' };
</script>

<Bracket {bracket} {entrants} {me} {score}>
	{#snippet details(m: BracketMatch)}
		{#if m.games.length || m.playing}
			<ol class="games">
				{#each m.games as g, i (g.id)}
					<li>
						<span
							>{g.armageddon ? 'Armageddon' : tr(`Partie ${i + 1}`, `Game ${i + 1}`)}: {byId.get(g.white)?.name} ({tr('W', 'W')}) {RESULT[g.result ?? ''] ?? ''}
							{byId.get(g.black)?.name} ({tr('S', 'B')})</span
						>
					</li>
				{/each}
				{#if m.playing}
					<li class="now">
						<span
							>{m.playing.armageddon ? 'Armageddon' : tr(`Partie ${m.games.length + 1}`, `Game ${m.games.length + 1}`)}: {byId.get(m.playing.white)?.name} ({tr('W', 'W')})
							{tr('gegen', 'against')}
							{byId.get(m.playing.black)?.name} ({tr('S', 'B')})</span
						>
						{#if me !== null}
							<a href={playHref(m.playing.id)}>{me === m.playing.white || me === m.playing.black ? tr('Zu deiner Partie', 'To your game') : tr('Zuschauen', 'Watch')}</a>
						{/if}
					</li>
				{/if}
			</ol>
		{/if}
	{/snippet}
</Bracket>

<style>
	.games {
		display: grid;
		gap: 4px;
		margin: 4px 0 0;
		padding: 0;
		list-style: none;
		font-size: 0.85rem;
		font-weight: 600;
	}

	.games li {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 4px 10px;
	}

	.games .now {
		font-weight: 800;
	}

	.games a {
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}
</style>
