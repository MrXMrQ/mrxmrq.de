<script lang="ts">
	import { untrack } from 'svelte';
	import { playerHref } from './api';
	import { FactDeck, type Fact } from './facts';
	import PlayerHead from './PlayerHead.svelte';
	import type { Summary } from './types';

	let { slug, summary }: { slug: string; summary: Summary } = $props();

	let deck: FactDeck | null = null;
	let fact = $state<Fact | null>(null);
	// increases on every new fact so the box plays its swap animation
	let round = $state(0);
	let spins = $state(0);

	// First fact once data is there; after a refresh, recompute the same fact with new numbers.
	$effect(() => {
		const data = summary;
		untrack(() => {
			if (!deck) {
				deck = new FactDeck(data);
				fact = deck.next();
			} else {
				fact = deck.update(data) ?? fact;
			}
		});
	});

	function another() {
		if (!deck) return;
		fact = deck.next();
		round++;
		spins++;
	}

	const parts = $derived(fact ? fact.text.split('{name}') : []);
</script>

{#if fact}
	<div class="box fact">
		<p class="eyebrow">Wusstest du?</p>
		{#key round}
			<p class="text" aria-live="polite">
				<PlayerHead uuid={fact.player.uuid} name="" size={32} />
				{parts[0]}<a href={playerHref(slug, fact.player.name)}>{fact.player.name}</a>{parts.slice(1).join(fact.player.name)}
			</p>
		{/key}
		<button class="btn" data-tone="gold" onclick={another}>
			<svg viewBox="0 0 8 8" width="18" height="18" shape-rendering="crispEdges" aria-hidden="true" style:--spins={spins}>
				<!-- pixel die -->
				<path fill="currentColor" d="M1 0h6v1h1v6H7v1H1V7H0V1h1zM1 1v6h6V1zM2 2h1v1H2zM5 2h1v1H5zM2 5h1v1H2zM5 5h1v1H5zM3.5 3.5h1v1h-1z" fill-rule="evenodd" />
			</svg>
			Noch einer
		</button>
	</div>
{/if}

<style>
	.fact {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 12px 24px;
	}

	.eyebrow {
		width: 100%;
		margin: 0;
	}

	.text {
		flex: 1 1 320px;
		margin: 0;
		font-size: clamp(1.1rem, 2.4vw, 1.4rem);
		font-weight: 650;
		line-height: 1.4;
		text-wrap: pretty;
		animation: swap 420ms var(--ease) both;
	}

	.text :global(.head) {
		display: inline-block;
		vertical-align: -9px;
		margin-right: 10px;
	}

	.text a {
		font-weight: 800;
		text-decoration-thickness: 2px;
		text-underline-offset: 3px;
	}

	.text a:hover {
		background: var(--gold);
		color: var(--on-tone);
	}

	.btn {
		flex: none;
	}

	svg {
		transform: rotate(calc(var(--spins) * 360deg));
		transition: transform 500ms var(--ease);
	}

	@keyframes swap {
		from {
			opacity: 0;
			transform: translateY(8px) rotateX(35deg);
		}
	}
</style>
