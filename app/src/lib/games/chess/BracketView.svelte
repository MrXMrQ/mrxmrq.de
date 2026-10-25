<script lang="ts">
	import { playHref } from './connection.svelte';
	import type { Bracket, BracketMatch, Entrant } from './types';

	/**
	 * The knockout bracket: semifinals (or the one semifinal and the bye), final and the match for
	 * third place. Each match lists its games; a running one links to the board.
	 */
	let { bracket, entrants, me = null }: { bracket: Bracket; entrants: Entrant[]; me?: number | null } = $props();

	const byId = $derived(new Map(entrants.map((e) => [e.id, e])));
	const rounds = $derived.by(() => {
		const ids = new Set(bracket.matches.map((m) => m.id));
		const get = (id: string) => bracket.matches.find((m) => m.id === id)!;
		if (ids.has('sf1')) return [{ title: 'Halbfinale', matches: [get('sf1'), get('sf2')] }, { title: 'Finale', matches: [get('final'), get('third')] }];
		if (ids.has('sf')) return [{ title: 'Halbfinale', matches: [get('sf')] }, { title: 'Finale', matches: [get('final')] }];
		return [{ title: 'Finale', matches: [get('final')] }];
	});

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

<div class="bracket" class:single={rounds.length === 1}>
	{#each rounds as round, r (round.title)}
		<div class="round">
			<h3 class="eyebrow">{round.title}</h3>
			{#if r === 0 && bracket.bye !== null}
				<div class="box flat bye">
					<p class="label">Freilos</p>
					<p><strong>{byId.get(bracket.bye)?.name}</strong> (Setzplatz 1) steht direkt im Finale. Kein Spiel, kein Ergebnis.</p>
				</div>
			{/if}
			{#each round.matches as m (m.id)}
				<article class="box match" class:done={m.winner !== null} class:live={m.playing !== null} aria-label={m.label}>
					<p class="label">{m.label}{m.playing ? ' · läuft' : ''}</p>
					{#each [m.a, m.b] as entrant, k (k)}
						{@const e = entrant === null ? null : byId.get(entrant)}
						<div class="slot" class:winner={entrant !== null && m.winner === entrant} class:loser={entrant !== null && m.loser === entrant} class:me={entrant !== null && entrant === me}>
							<span class="seed num">{e?.seed ?? '·'}</span>
							<span class="name">{e?.name ?? (m.id === 'third' ? 'Verlierer Halbfinale' : 'Sieger Halbfinale')}</span>
							{#if e && m.games.length}<span class="pts num">{score(m, entrant)}</span>{/if}
							{#if entrant !== null && m.winner === entrant}<span class="check" aria-label="weiter">✓</span>{/if}
						</div>
					{/each}
					{#if m.games.length || m.playing}
						<ol class="games">
							{#each m.games as g, i (g.id)}
								<li>
									<span>{g.armageddon ? 'Armageddon' : `Partie ${i + 1}`}: {byId.get(g.white)?.name} (W) {RESULT[g.result ?? ''] ?? ''} {byId.get(g.black)?.name} (S)</span>
								</li>
							{/each}
							{#if m.playing}
								<li class="now">
									<span>{m.playing.armageddon ? 'Armageddon' : `Partie ${m.games.length + 1}`}: {byId.get(m.playing.white)?.name} (W) gegen {byId.get(m.playing.black)?.name} (S)</span>
									{#if me !== null}
										<a href={playHref(m.playing.id)}>{me === m.playing.white || me === m.playing.black ? 'Zu deiner Partie' : 'Zuschauen'}</a>
									{/if}
								</li>
							{/if}
						</ol>
					{/if}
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
