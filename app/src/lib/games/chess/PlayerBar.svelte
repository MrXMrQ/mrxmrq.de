<script lang="ts">
	import { texts, tr } from '$lib/i18n';
	import { clockText } from './board';
	import Piece from './Piece.svelte';
	import type { Color, SideView } from './types';

	/** One player beside the board: name, rating, connection, taken pieces and the clock. */
	let {
		side,
		color,
		clock,
		running = false,
		toMove = false,
		you = false,
		taken = [],
		lead = 0,
		outcome = null
	}: {
		side: SideView;
		color: Color;
		/** ms left as shown right now (null: no clock) */
		clock: number | null;
		running?: boolean;
		toMove?: boolean;
		you?: boolean;
		taken?: string[];
		lead?: number;
		outcome?: 'win' | 'loss' | 'draw' | null;
	} = $props();

	const low = $derived(clock !== null && clock < 20_000);
	const OUTCOME = texts({ win: ['Sieg', 'Win'], loss: ['Niederlage', 'Loss'], draw: ['Remis', 'Draw'] });
</script>

<div class="bar" class:to-move={toMove}>
	<span class="swatch-piece" aria-hidden="true"><Piece piece={color === 'white' ? 'K' : 'k'} /></span>
	<div class="who">
		<p class="name">
			<span class="dot" class:on={side.connected} title={side.connected ? tr('Verbunden', 'Connected') : tr('Nicht verbunden', 'Not connected')}></span>
			<span class="text">{side.name}</span>
			{#if you}<span class="chip you">{tr('Du', 'You')}</span>{/if}
			{#if side.guest}<span class="chip">{tr('Gast', 'Guest')}</span>{/if}
			<span class="visually-hidden">{side.connected ? tr('verbunden', 'connected') : tr('nicht verbunden', 'not connected')}</span>
		</p>
		<p class="meta">
			{#if side.rating !== null}
				<span class="num rating">{side.rating}</span>
				{#if side.delta !== null}
					<span class="delta" class:up={side.delta > 0} class:down={side.delta < 0}>{side.delta > 0 ? '+' : side.delta < 0 ? '−' : '±'}{Math.abs(side.delta)}</span>
				{/if}
			{/if}
			{#if taken.length}
				<span class="taken" aria-label={tr(`Geschlagen: ${taken.length} Figuren`, `Captured: ${taken.length} pieces`)}>
					{#each taken as piece, i (i)}<span class="mini"><Piece {piece} /></span>{/each}
				</span>
			{/if}
			{#if lead > 0}<span class="lead">+{lead}</span>{/if}
			{#if outcome}<span class="chip outcome {outcome}">{OUTCOME[outcome]}</span>{/if}
		</p>
	</div>
	{#if clock !== null}
		<span class="clock num" class:running class:low role="timer" aria-label={`${tr('Uhr', 'Clock')} ${side.name}: ${clockText(clock)}`}>{clockText(clock)}</span>
	{/if}
</div>

<style>
	.bar {
		display: flex;
		align-items: center;
		gap: 10px;
		min-height: 52px;
		padding: 6px 8px 6px 6px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.bar.to-move {
		box-shadow:
			var(--outline-thin),
			inset 4px 0 0 var(--grass);
	}

	.swatch-piece {
		flex: none;
		width: 32px;
		height: 32px;
	}

	.who {
		flex: 1;
		min-width: 0;
	}

	.name,
	.meta {
		display: flex;
		align-items: center;
		gap: 6px;
		margin: 0;
	}

	.name {
		font-weight: 800;
	}

	.text {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.meta {
		min-height: 20px;
		font-size: 0.85rem;
		font-weight: 700;
		color: var(--ink-soft);
	}

	.dot {
		flex: none;
		width: 8px;
		height: 8px;
		background: var(--ink-soft);
		opacity: 0.45;
	}

	.dot.on {
		background: var(--grass);
		opacity: 1;
		box-shadow: 0 0 0 2px color-mix(in srgb, var(--grass) 35%, transparent);
	}

	.chip {
		min-height: 0;
		padding: 2px 6px;
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.you {
		background: var(--diamond);
		color: var(--on-tone);
	}

	.outcome.win {
		background: var(--grass);
		color: var(--on-tone);
	}

	.outcome.loss {
		background: var(--redstone);
		color: var(--on-tone);
	}

	.outcome.draw {
		background: var(--gold);
		color: var(--on-tone);
	}

	.delta {
		font-weight: 800;
	}

	.delta.up {
		color: color-mix(in srgb, var(--grass) 55%, var(--ink));
	}

	.delta.down {
		color: var(--redstone);
	}

	.taken {
		display: flex;
		flex-wrap: wrap;
		gap: 0;
	}

	.mini {
		width: 16px;
		height: 16px;
		margin-right: -3px;
	}

	.clock {
		flex: none;
		min-width: 92px;
		padding: 8px 10px;
		background: var(--paper-2);
		color: var(--ink-soft);
		text-align: right;
		line-height: 1;
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.clock.running {
		background: var(--ink);
		color: var(--paper);
	}

	.clock.running.low {
		background: var(--redstone);
		color: var(--on-tone);
	}
</style>
