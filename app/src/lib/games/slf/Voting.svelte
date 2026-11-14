<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { thresholdLine, thresholdNote } from './rules';
	import { sounds } from './sounds';
	import type { BallotRow, GameView } from './types';

	/**
	 * The vote on one round's answers, grouped by category. Own answers are shown, but the others
	 * decide on them. Each voter sees only their own votes; how the others voted stays on the
	 * server until the voting ends.
	 */
	let { view, send }: { view: GameView; send: (type: string, extra: Record<string, unknown>) => void } = $props();

	const ballot = $derived(view.ballot!);
	const nameOf = (seat: number) => view.players[seat]?.name ?? '?';
	const groups = $derived(view.categories.map((name, cat) => ({ name, cat, rows: ballot.answers.filter((a) => a.cat === cat) })));
	const can = $derived(ballot.voter && !ballot.done);
	const open = $derived(ballot.total - ballot.cast);
	const note = $derived(thresholdNote(view.voters, view.settings.approval));

	function vote(row: BallotRow, valid: boolean) {
		if (!can) return;
		sounds.vote();
		send('vote', { round: view.round, seat: row.seat, cat: row.cat, valid });
	}
</script>

<div class="voting">
	<div class="explain box flat">
		<p class="strong">{tr('Passt das zur Kategorie?', 'Does it fit the category?')} {thresholdLine(view.voters, view.settings.approval)}</p>
		<p class="soft small">
			{tr(
				`Der Buchstabe war ${view.letter}. Über deine eigenen Antworten stimmen die anderen ab. Keine Stimme heißt: keine Zustimmung.`,
				`The letter was ${view.letter}. The others vote on your own answers. No vote means no approval.`
			)}
			{#if note}{note}{/if}
		</p>
	</div>

	{#each groups as group (group.cat)}
		<section class="group" aria-label={group.name}>
			<h3 class="category">{group.name}</h3>
			<ul class="cards">
				{#each group.rows as row (row.seat)}
					<li class="card-row" class:mine={row.seat === view.you} class:off={row.rule !== 'ok'} class:yes={row.vote === true} class:no={row.vote === false}>
						<span class="who">{nameOf(row.seat)}{row.seat === view.you ? tr(' (du)', ' (you)') : ''}</span>
						<span class="text">{row.text || '–'}</span>
						{#if row.rule === 'ok' && row.seat === view.you}
							<span class="auto">{tr('Darüber stimmen die anderen ab', 'The others vote on this')}</span>
						{:else if row.rule === 'ok'}
							<span class="buttons" role="group" aria-label={tr(`Stimme für ${row.text}`, `Vote for ${row.text}`)}>
								<button type="button" class="vote valid" aria-pressed={row.vote === true} disabled={!can} onclick={() => vote(row, true)}><PixelIcon name="check" size={16} /> {tr('Gültig', 'Valid')}</button>
								<button type="button" class="vote invalid" aria-pressed={row.vote === false} disabled={!can} onclick={() => vote(row, false)}><PixelIcon name="cross" size={16} /> {tr('Ungültig', 'Invalid')}</button>
							</span>
						{:else}
							<span class="auto">{row.rule === 'letter' ? tr('Falscher Anfangsbuchstabe: 0 Punkte', 'Wrong first letter: 0 points') : tr('Keine Antwort: 0 Punkte', 'No answer: 0 points')}</span>
						{/if}
					</li>
				{/each}
			</ul>
		</section>
	{/each}

	<div class="foot box flat">
		{#if ballot.voter}
			<p class="strong" role="status">
				{ballot.done
					? ballot.total
						? tr('Deine Stimmen sind drin. Warte auf die anderen …', 'Your votes are in. Waiting for the others …')
						: tr('Für dich gibt es hier nichts abzustimmen. Warte auf die anderen …', 'There’s nothing for you to vote on here. Waiting for the others …')
					: tr(`${ballot.cast} von ${ballot.total} abgestimmt`, `${ballot.cast} of ${ballot.total} voted`)}
			</p>
			{#if !ballot.done}
				<div class="actions">
					<button class="btn small" disabled={!open} onclick={() => send('vote-rest', { round: view.round })}>{tr('Rest gültig', 'Rest valid')}</button>
					<button class="btn small" data-tone="grass" disabled={!!open} onclick={() => send('vote-done', { round: view.round })}>{tr('Fertig', 'Done')}</button>
				</div>
			{/if}
		{:else}
			<p class="strong">{tr('In dieser Runde stimmst du nicht ab.', 'You don’t vote in this round.')}</p>
		{/if}
	</div>
</div>

<style>
	.voting {
		display: grid;
		gap: 14px;
	}

	.explain {
		display: grid;
		gap: 4px;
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

	/* one answer per row: who, what, the vote; stacked on phones */
	.cards {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.card-row {
		display: grid;
		grid-template-columns: 150px minmax(0, 1fr) 250px;
		align-items: center;
		gap: 4px 14px;
		padding: 6px 10px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		min-width: 0;
	}

	@media (max-width: 759px) {
		.card-row {
			grid-template-columns: minmax(0, 1fr);
			padding-block: 8px;
		}
	}

	.card-row.mine {
		box-shadow:
			var(--outline-thin),
			inset 4px 0 0 var(--diamond);
	}

	.card-row.off {
		background: var(--paper-2);
		color: var(--ink-soft);
	}

	.who {
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--ink-soft);
		overflow-wrap: anywhere;
	}

	.text {
		font-size: 1.1rem;
		font-weight: 800;
		overflow-wrap: anywhere;
	}

	.auto {
		font-size: 0.8rem;
		font-weight: 700;
	}

	.buttons {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 6px;
	}

	.vote {
		display: inline-flex;
		align-items: center;
		justify-content: center;
		gap: 6px;
		min-height: 38px;
		padding: 4px 6px;
		border: 0;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font: inherit;
		font-size: 0.85rem;
		font-weight: 800;
		cursor: pointer;
		transition: translate var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.vote:not(:disabled):hover {
			translate: 0 -2px;
		}
	}

	.vote:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.vote:disabled {
		cursor: default;
		opacity: 0.65;
	}

	.valid[aria-pressed='true'] {
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.invalid[aria-pressed='true'] {
		background: var(--redstone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	/* the buttons stay in reach while the list scrolls */
	.foot {
		position: sticky;
		bottom: 8px;
		z-index: 5;
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 6px 16px;
		padding: 8px 12px;
		background: var(--white);
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0 6px;
	}

	.actions .btn {
		margin-block: 0 8px;
	}

	.actions .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}
</style>
