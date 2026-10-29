<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { StandingRow } from './types';

	/**
	 * The tournament table. Tournament points (one per match won) decide nothing on their own: the
	 * places come from the bracket. Game points are the sum of the sheets, shown apart.
	 */
	let { rows, me = null, finished = false }: { rows: StandingRow[]; me?: number | null; finished?: boolean } = $props();
</script>

<div class="table-wrap">
	<table>
		<thead>
			<tr>
				<th scope="col">{tr('Platz', 'Place')}</th>
				<th scope="col">{tr('Name', 'Name')}</th>
				<th scope="col" title={tr('gespielte Matches', 'matches played')}>{tr('Sp.', 'P')}</th>
				<th scope="col" title={tr('Siege und Niederlagen', 'wins and losses')}>{tr('S / N', 'W / L')}</th>
				<th scope="col" title={tr('ein Punkt pro gewonnenem Match', 'one point per match won')}>{tr('Turnier­punkte', 'Tournament points')}</th>
				<th scope="col" class="wide-only" title={tr('Summe der Punkte auf den Spielzetteln', 'sum of the points on the score sheets')}>
					{tr('Spiel­punkte', 'Game points')}
				</th>
				<th scope="col" class="wide-only">{tr('Bestes Spiel', 'Best game')}</th>
			</tr>
		</thead>
		<tbody>
			{#each rows as r (r.entrant)}
				<tr class:me={r.entrant === me} class:gone={!r.alive && r.place === null && !finished}>
					<td class="num place" class:top={r.place === 1}>{r.place ?? '–'}</td>
					<td>
						<span class="name">
							<strong>{r.name}</strong>
							{#if r.alive && !finished}<span class="chip small-chip">{tr('im Rennen', 'still in')}</span>{/if}
						</span>
					</td>
					<td class="num">{r.played}</td>
					<td class="num">{r.wins} / {r.losses}</td>
					<td class="num strong">{r.points}</td>
					<td class="num wide-only">{r.gamePoints}</td>
					<td class="num wide-only">{r.best ?? '–'}</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
<p class="soft legend">
	{tr(
		'Die Plätze ergibt der Turnierbaum. Turnierpunkte: 1 pro gewonnenem Match, ein Freilos zählt nicht. Spielpunkte sind die Summe der Spielzettel und zählen getrennt. Reihenfolge der Tabelle: Platz (sonst der beste noch mögliche), dann Turnierpunkte, dann Spielpunkte, dann Setzplatz.',
		'The places come from the bracket. Tournament points: 1 per match won, a bye doesn’t count. Game points are the sum of the score sheets and count separately. Order of the table: place (else the best still possible), then tournament points, then game points, then seed.'
	)}
</p>

<style>
	.table-wrap {
		overflow-x: auto;
	}

	table {
		width: 100%;
		border-collapse: collapse;
	}

	th {
		padding: 6px 8px;
		font-size: 0.74rem;
		font-weight: 800;
		text-align: left;
		text-transform: uppercase;
		opacity: 0.75;
	}

	td {
		padding: 8px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		font-weight: 700;
	}

	td.num {
		white-space: nowrap;
	}

	.place {
		width: 3ch;
		text-align: center;
	}

	.place.top {
		background: var(--gold);
		color: var(--on-tone);
	}

	.name {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 8px;
	}

	.small-chip {
		font-size: 0.68rem;
	}

	.strong {
		font-weight: 800;
	}

	tr.me td {
		background: color-mix(in srgb, var(--redstone) 16%, transparent);
	}

	tr.me td.place.top {
		background: var(--gold);
	}

	tr.gone {
		opacity: 0.6;
	}

	.legend {
		margin: 10px 0 0;
		font-size: 0.85rem;
		font-weight: 600;
	}

	@media (max-width: 560px) {
		.wide-only {
			display: none;
		}

		th,
		td {
			padding-inline: 5px;
		}
	}
</style>
