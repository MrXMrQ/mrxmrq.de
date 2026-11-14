<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { OUT_LABELS } from './rules';
	import type { GameView, PlayerView } from './types';

	/** Everyone at a glance: connected or not, points, and what each one has done in this phase. */
	let { view }: { view: GameView } = $props();

	const mark = (p: PlayerView): { text: string; on: boolean } | null => {
		if (p.out) return { text: OUT_LABELS[p.out], on: false };
		if (view.phase === 'roll') return { text: tr('Macht sich bereit', 'Getting ready'), on: false };
		if (view.phase === 'play' && view.settings.stopRule !== 'timer') return p.submitted ? { text: tr('Abgegeben', 'Handed in'), on: true } : { text: tr('Schreibt', 'Writing'), on: false };
		if (view.phase === 'voting') return p.done ? { text: tr('Fertig', 'Done'), on: true } : { text: tr('Stimmt ab', 'Voting'), on: false };
		if (view.phase === 'results') return p.ready ? { text: tr('Weiter', 'Ready'), on: true } : { text: tr('Liest', 'Reading'), on: false };
		return null;
	};

	const ranked = $derived([...view.players].sort((a, b) => b.score - a.score));
</script>

<ul class="strip" aria-label={tr('Spieler', 'Players')}>
	{#each ranked as p (p.seat)}
		{@const state = mark(p)}
		<li class:me={p.seat === view.you} class:out={p.out}>
			<span class="dot" class:on={p.connected} title={p.connected ? tr('Verbunden', 'Connected') : tr('Nicht verbunden', 'Not connected')}></span>
			<span class="name">{p.name}{p.seat === view.you ? tr(' (du)', ' (you)') : ''}</span>
			<span class="num score">{p.score}</span>
			<!-- always there, even empty: the rows below don't jump between the phases -->
			<span class="state" class:on={state?.on}>{#if state?.on}<PixelIcon name="check" size={16} />{/if}{state?.text ?? ' '}</span>
		</li>
	{/each}
</ul>

<style>
	.strip {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	li {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto;
		align-items: center;
		gap: 2px 8px;
		padding: 6px 10px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-weight: 700;
	}

	li.me {
		box-shadow:
			var(--outline-thin),
			inset 4px 0 0 var(--grass);
	}

	li.out {
		opacity: 0.6;
	}

	.dot {
		width: 10px;
		height: 10px;
		background: var(--ink-soft);
		opacity: 0.4;
	}

	.dot.on {
		background: var(--grass);
		opacity: 1;
	}

	.name {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.state {
		display: flex;
		align-items: center;
		gap: 4px;
		grid-column: 2 / -1;
		color: var(--ink-soft);
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.state.on {
		color: var(--ink);
	}
</style>
