<script lang="ts">
	import type { StandingRow } from './types';

	/**
	 * The tournament table. Tournament points (one per match won) decide nothing on their own: the
	 * places come from the bracket. Kniffel points are the sum of the games, shown apart.
	 */
	let { rows, me = null, finished = false }: { rows: StandingRow[]; me?: number | null; finished?: boolean } = $props();
</script>

<div class="table-wrap">
	<table>
		<thead>
			<tr>
				<th scope="col">Platz</th>
				<th scope="col">Name</th>
				<th scope="col" title="gespielte Matches">Sp.</th>
				<th scope="col" title="Siege und Niederlagen">S / N</th>
				<th scope="col" title="ein Punkt pro gewonnenem Match">Turnier&shy;punkte</th>
				<th scope="col" class="wide-only" title="Summe der Punkte auf den Spielzetteln">Kniffel&shy;punkte</th>
				<th scope="col" class="wide-only">Bestes Spiel</th>
			</tr>
		</thead>
		<tbody>
			{#each rows as r (r.entrant)}
				<tr class:me={r.entrant === me} class:gone={!r.alive && r.place === null && !finished}>
					<td class="num place" class:top={r.place === 1}>{r.place ?? '–'}</td>
					<td>
						<span class="name">
							<strong>{r.name}</strong>
							{#if r.alive && !finished}<span class="chip small-chip">im Rennen</span>{/if}
						</span>
					</td>
					<td class="num">{r.played}</td>
					<td class="num">{r.wins} / {r.losses}</td>
					<td class="num strong">{r.points}</td>
					<td class="num wide-only">{r.kniffelPoints}</td>
					<td class="num wide-only">{r.best ?? '–'}</td>
				</tr>
			{/each}
		</tbody>
	</table>
</div>
<p class="soft legend">
	Die Plätze ergibt der Turnierbaum. Turnierpunkte: 1 pro gewonnenem Match, ein Freilos zählt nicht. Kniffelpunkte sind die
	Summe der Spielzettel und zählen getrennt. Reihenfolge der Tabelle: Platz (sonst der beste noch mögliche), dann Turnierpunkte,
	dann Kniffelpunkte, dann Setzplatz.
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
