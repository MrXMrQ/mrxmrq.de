<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { Snippet } from 'svelte';
	import Podium from '../Podium.svelte';
	import { podiumEntrants, winnerLine } from './flow';
	import type { QuizResult } from './types';

	/**
	 * The end of a game: the podium (rising one step after the other) and every place with its
	 * points per round. The places come from the server, fixed when the game ended. Stadt, Land,
	 * Fluss shows the same end, with its letters as the heads of the rounds (`labels`).
	 */
	let { results, you, actions, labels }: { results: QuizResult[]; you: string; actions?: Snippet; labels?: string[] } = $props();

	const rounds = $derived(Math.max(1, ...results.map((r) => r.rounds.length)));
	const tied = $derived(results.some((r) => r.tied));

	// a pixel cup, 16 × 16: # body, + shine
	const CUP = [
		'..############..',
		'####+#######.###',
		'##.#+#######.#.#',
		'##.#+#######.#.#',
		'.#.#+#######.#..',
		'..##+#######.#..',
		'...##########...',
		'....########....',
		'......####......',
		'.......##.......',
		'.......##.......',
		'......####......',
		'....########....',
		'....########....'
	];
	const cells = (mark: string) =>
		CUP.flatMap((row, y) => [...row].map((c, x) => (c === mark ? { x, y } : null)).filter((c) => c !== null));
	const body = [...cells('#'), ...cells('+')];
	const shine = cells('+');
	const tones: Record<number, string> = { 1: 'var(--gold)', 2: '#c9ced6', 3: 'var(--lava)' };
</script>

<section class="box results" aria-labelledby="results-h">
	<p class="eyebrow">{tr('Endstand', 'Final score')}</p>
	<h2 id="results-h" class="title">{winnerLine(results)}</h2>

	{#if results.length}
		<Podium entrants={podiumEntrants(results)} reveal>
			{#snippet trophy(place)}
				<svg viewBox="0 0 16 16" shape-rendering="crispEdges" aria-hidden="true">
					{#each body as c (`s${c.x}-${c.y}`)}<rect x={c.x + 1} y={c.y + 1} width="1" height="1" fill="var(--ink)" />{/each}
					{#each body as c (`b${c.x}-${c.y}`)}<rect x={c.x} y={c.y} width="1" height="1" fill={tones[place]} />{/each}
					{#each shine as c (`h${c.x}-${c.y}`)}<rect x={c.x} y={c.y} width="1" height="1" fill="#fff" opacity="0.7" />{/each}
				</svg>
			{/snippet}
		</Podium>

		<div class="scroll">
		<table class="table">
			<caption class="visually-hidden">{tr('Alle Plätze mit Punkten pro Runde', 'All places with points per round')}</caption>
			<thead>
				<tr>
					<th scope="col">{tr('Platz', 'Place')}</th>
					<th scope="col">{tr('Name', 'Name')}</th>
					{#if rounds > 1}
						{#each { length: rounds } as _, r (r)}<th scope="col" class="n">{labels?.[r] ?? `${tr('Runde', 'Round')} ${r + 1}`}</th>{/each}
					{/if}
					<th scope="col" class="n">{tr('Punkte', 'Points')}</th>
				</tr>
			</thead>
			<tbody>
				{#each results as r (r.id)}
					<tr class:me={r.id === you} class:first={r.place === 1}>
						<td><span class="rank num">{r.place}</span></td>
						<td class="who">{r.name}{r.id === you ? tr(' (du)', ' (you)') : ''}{#if r.tied}<span class="tie">{tr('geteilt', 'shared')}</span>{/if}</td>
						{#if rounds > 1}
							{#each { length: rounds } as _, i (i)}<td class="n num soft">{r.rounds[i] ?? 0}</td>{/each}
						{/if}
						<td class="n num">{r.score}</td>
					</tr>
				{/each}
			</tbody>
		</table>
		</div>
		{#if tied}<p class="soft small">{tr('Gleiche Punkte, gleicher Platz: der nächste Platz fällt dann weg.', 'Equal points, equal place: the next place is skipped then.')}</p>{/if}
	{:else}
		<p class="soft">{tr('Niemand ist bis zum Ende geblieben.', 'Nobody stayed until the end.')}</p>
	{/if}

	{#if actions}<div class="actions">{@render actions()}</div>{/if}
</section>

<style>
	.results {
		display: grid;
		gap: 14px;
		width: min(100%, 720px);
		animation: rise var(--slow) var(--ease) both;
	}

	.eyebrow {
		margin: 0;
	}

	.title {
		margin: -8px 0 4px;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	/* many rounds on a small screen: the table moves, the page stays */
	.scroll {
		max-width: 100%;
		overflow-x: auto;
	}

	.table {
		width: 100%;
		border-collapse: collapse;
		font-weight: 700;
	}

	th {
		padding: 4px 6px;
		font-size: 0.75rem;
		font-weight: 800;
		text-align: left;
		text-transform: uppercase;
		letter-spacing: 0.04em;
		color: var(--ink-soft);
	}

	td {
		padding: 6px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.n {
		text-align: right;
	}

	.who {
		overflow-wrap: anywhere;
	}

	.rank {
		display: inline-block;
		min-width: 2rem;
		text-align: center;
	}

	.first .rank {
		background: var(--gold);
		color: var(--on-tone);
	}

	.me {
		background: color-mix(in srgb, var(--diamond) 18%, transparent);
	}

	.tie {
		margin-left: 8px;
		padding: 1px 6px;
		background: color-mix(in srgb, var(--ink) 10%, transparent);
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.small:not(.btn) {
		margin: 0;
		font-size: 0.85rem;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 6px;
	}

	svg {
		display: block;
		width: 100%;
		height: 100%;
	}
</style>
