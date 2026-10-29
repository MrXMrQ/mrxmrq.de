<script lang="ts" generics="M extends KnockoutMatch">
	import { tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import type { Snippet } from 'svelte';
	import type { KnockoutMatch } from './types';

	/**
	 * A knockout bracket of 2 to 4 entrants (knockout.py): semifinals (or the one semifinal and the
	 * bye), final and the match for third place. Each game shows its own match score (`score`) and
	 * the games of a match (`details`).
	 */
	let {
		bracket,
		entrants,
		me = null,
		score,
		details
	}: {
		bracket: { bye: number | null; matches: M[] };
		entrants: { id: number; name: string; seed: number | null }[];
		me?: number | null;
		/** what a player has in a match so far (shown once a game was played), null for nothing */
		score?: (m: M, entrant: number | null) => string | null;
		details?: Snippet<[M]>;
	} = $props();

	const byId = $derived(new Map(entrants.map((e) => [e.id, e])));
	const rounds = $derived.by(() => {
		const ids = new Set(bracket.matches.map((m) => m.id));
		const get = (id: string) => bracket.matches.find((m) => m.id === id)!;
		if (ids.has('sf1')) return [{ title: 'Halbfinale', matches: [get('sf1'), get('sf2')] }, { title: 'Finale', matches: [get('final'), get('third')] }];
		if (ids.has('sf')) return [{ title: 'Halbfinale', matches: [get('sf')] }, { title: 'Finale', matches: [get('final')] }];
		return [{ title: 'Finale', matches: [get('final')] }];
	});
</script>

<div class="bracket" class:single={rounds.length === 1}>
	{#each rounds as round, r (round.title)}
		<div class="round">
			<h3 class="eyebrow">{round.title}</h3>
			{#if r === 0 && bracket.bye !== null}
				<div class="box flat bye">
					<p class="label">{tr('Freilos', 'Bye')}</p>
					<p>
			<strong>{byId.get(bracket.bye)?.name}</strong>
			{tr('(Setzplatz 1) steht direkt im Finale. Kein Spiel, kein Ergebnis.', '(seed 1) goes straight to the final. No game, no result.')}
		</p>
				</div>
			{/if}
			{#each round.matches as m (m.id)}
				<article class="box match" class:done={m.winner !== null} class:live={m.playing !== null} aria-label={st(m.label)}>
					<p class="label">{st(m.label)}{m.playing ? tr(' · läuft', ' · playing') : ''}</p>
					{#each [m.a, m.b] as entrant, k (k)}
						{@const e = entrant === null ? null : byId.get(entrant)}
						{@const points = e && m.games.length && score ? score(m, entrant) : null}
						<div class="slot" class:winner={entrant !== null && m.winner === entrant} class:loser={entrant !== null && m.loser === entrant} class:me={entrant !== null && entrant === me}>
							<span class="seed num">{e?.seed ?? '·'}</span>
							<span class="name">{e?.name ?? (m.id === 'third' ? tr('Verlierer Halbfinale', 'Semi-final loser') : tr('Sieger Halbfinale', 'Semi-final winner'))}</span>
							{#if points !== null}<span class="pts num">{points}</span>{/if}
							{#if entrant !== null && m.winner === entrant}<span class="check" aria-label={tr('weiter', 'through')}>✓</span>{/if}
						</div>
					{/each}
					{#if details}{@render details(m)}{/if}
				</article>
			{/each}
		</div>
	{/each}
</div>

<style>
	.bracket {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 20px 28px;
		align-items: start;
	}

	.bracket.single {
		grid-template-columns: minmax(0, 480px);
		justify-content: center;
	}

	@media (max-width: 760px) {
		.bracket {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.round {
		display: grid;
		gap: 14px;
	}

	h3 {
		margin: 0;
	}

	.match,
	.bye {
		display: grid;
		gap: 6px;
		margin: 2px;
	}

	.match.live {
		box-shadow:
			var(--outline),
			var(--drop),
			inset 4px 0 0 var(--gold);
	}

	.label {
		margin: 0;
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.75;
	}

	.bye p {
		margin: 0;
	}

	.slot {
		display: grid;
		grid-template-columns: 26px minmax(0, 1fr) auto auto;
		align-items: center;
		gap: 8px;
		padding: 6px 8px;
		background: var(--paper-2);
		font-weight: 700;
	}

	.slot.winner {
		background: var(--grass);
		color: var(--on-tone);
	}

	.slot.loser {
		opacity: 0.6;
	}

	.slot.me .name {
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	.seed {
		text-align: center;
		opacity: 0.7;
	}

	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}
</style>
