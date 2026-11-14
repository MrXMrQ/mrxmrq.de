<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { points as pointsText } from '../quiz/flow';
	import { clock, STATUS_LABELS } from './rules';
	import type { GameView, ResultRow, RoundSummary } from './types';

	/**
	 * A round after the votes: every answer with why it did or didn't score, the votes it got and
	 * how many it needed, then the points of the round and the sum so far.
	 */
	let { view, last, left, onnext }: { view: GameView; last: RoundSummary; left: number; onnext?: () => void } = $props();

	const nameOf = (seat: number) => view.players[seat]?.name ?? '?';
	const groups = $derived(view.categories.map((name, cat) => ({ name, cat, rows: last.answers.filter((a) => a.cat === cat) })));
	const earned = (seat: number) => last.points.find((p) => p.seat === seat)?.points ?? 0;
	const table = $derived([...view.players].filter((p) => last.points.some((x) => x.seat === p.seat)).sort((a, b) => b.score - a.score));
	const voted = (row: ResultRow) => row.status === 'unique' || row.status === 'duplicate' || row.status === 'rejected';
	const ready = $derived(view.players[view.you]?.ready ?? false);
	const final = $derived(view.round >= view.rounds);
</script>

<div class="summary">
	<div class="head box flat">
		<p class="strong">
			{tr(
				`Runde ${last.round} mit ${last.letter}: ${last.required} von ${last.voters} Stimmen waren nötig.`,
				`Round ${last.round} with ${last.letter}: ${last.required} of ${last.voters} votes were needed.`
			)}
		</p>
	</div>

	<section class="standings box flat" aria-label={tr('Punkte', 'Points')}>
		<table>
			<thead>
				<tr><th scope="col">{tr('Spieler', 'Player')}</th><th scope="col" class="n">{tr('Runde', 'Round')}</th><th scope="col" class="n">{tr('Gesamt', 'Total')}</th></tr>
			</thead>
			<tbody>
				{#each table as p (p.seat)}
					<tr class:me={p.seat === view.you}>
						<td class="who-cell">{p.name}{p.seat === view.you ? tr(' (du)', ' (you)') : ''}</td>
						<td class="n num">+{earned(p.seat)}</td>
						<td class="n num">{p.score}</td>
					</tr>
				{/each}
			</tbody>
		</table>
	</section>

	{#each groups as group (group.cat)}
		<section class="group" aria-label={group.name}>
			<h3 class="category">{group.name}</h3>
			<ul class="cards">
				{#each group.rows as row (row.seat)}
					<li class="row" class:win={row.points > 0} class:mine={row.seat === view.you}>
						<span class="who">{nameOf(row.seat)}{row.seat === view.you ? tr(' (du)', ' (you)') : ''}</span>
						<span class="text">{row.text || '–'}</span>
						<span class="why">
							{STATUS_LABELS[row.status]}
							{#if voted(row)}
								<span class="votes">
									<span title={tr('Dafür', 'For')}><PixelIcon name="check" size={16} /> {row.yes}</span>
									<span title={tr('Dagegen', 'Against')}><PixelIcon name="cross" size={16} /> {row.no}</span>
									{#if row.missing}<span title={tr('Nicht abgestimmt', 'Didn’t vote')}>– {row.missing}</span>{/if}
								</span>
							{/if}
						</span>
						<span class="points num" aria-label={pointsText(row.points)}>{row.points}</span>
					</li>
				{/each}
			</ul>
		</section>
	{/each}

	<div class="foot box flat">
		{#if onnext}
			<button class="btn" data-tone="grass" disabled={ready} onclick={onnext}>
				{ready ? tr('Warte auf die anderen …', 'Waiting for the others …') : final ? tr('Zum Endstand', 'To the final score') : tr('Nächste Runde', 'Next round')}
			</button>
		{/if}
		<p class="soft small">{tr(`Geht in ${clock(left)} von selbst weiter.`, `Moves on by itself in ${clock(left)}.`)}</p>
	</div>
</div>

<style>
	.summary {
		display: grid;
		gap: 14px;
	}

	p {
		margin: 0;
	}

	.strong {
		font-weight: 800;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
		font-weight: 600;
	}

	table {
		width: 100%;
		border-collapse: collapse;
		font-weight: 700;
	}

	th {
		padding: 2px 6px;
		font-size: 0.75rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-align: left;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	td {
		padding: 6px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.n {
		text-align: right;
	}

	.who-cell {
		overflow-wrap: anywhere;
	}

	tr.me {
		background: color-mix(in srgb, var(--diamond) 18%, transparent);
	}

	.group {
		display: grid;
		gap: 6px;
	}

	.category {
		margin: 0;
		font-size: var(--pix-2);
		line-height: 1.2;
		text-transform: uppercase;
	}

	/* one answer per row: who, what, why, points; stacked beside the points on phones */
	.cards {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.row {
		display: grid;
		grid-template-columns: 150px minmax(0, 1fr) auto 44px;
		align-items: center;
		gap: 2px 14px;
		padding: 6px 10px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		min-width: 0;
	}

	.row.mine {
		box-shadow:
			var(--outline-thin),
			inset 4px 0 0 var(--diamond);
	}

	.who {
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--ink-soft);
		overflow-wrap: anywhere;
	}

	.text {
		font-size: 1.05rem;
		font-weight: 800;
		overflow-wrap: anywhere;
	}

	.why {
		display: inline-flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: flex-end;
		color: var(--ink-soft);
		font-size: 0.8rem;
		font-weight: 700;
	}

	.votes {
		display: inline-flex;
		gap: 8px;
		margin-left: 6px;
	}

	.votes span {
		display: inline-flex;
		align-items: center;
		gap: 3px;
	}

	.points {
		display: grid;
		place-items: center;
		min-width: 44px;
		height: 44px;
		background: var(--paper-2);
		color: var(--ink-soft);
		animation: pop var(--slow) var(--ease) both;
	}

	@media (max-width: 759px) {
		.row {
			grid-template-columns: minmax(0, 1fr) 44px;
			padding-block: 8px;
		}

		.who,
		.text,
		.why {
			grid-column: 1;
			justify-content: flex-start;
		}

		.points {
			grid-column: 2;
			grid-row: 1 / span 3;
		}
	}

	.win .points {
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.foot {
		position: sticky;
		bottom: 8px;
		z-index: 5;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 16px;
		padding: 8px 12px;
		background: var(--white);
	}

	.foot .btn {
		margin-block: 0 8px;
	}

	.foot .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}
</style>
