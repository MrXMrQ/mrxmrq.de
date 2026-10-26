<script lang="ts">
	import type { Snippet } from 'svelte';

	/** The final places of a tournament: second, first and third on their steps, the fourth below. */
	let { entrants, trophy }: { entrants: { name: string; place: number | null }[]; trophy?: Snippet<[number]> } = $props();

	const at = (place: number) => entrants.find((e) => e.place === place) ?? null;
	const steps = $derived([
		{ place: 2, entrant: at(2), tone: 'silver' },
		{ place: 1, entrant: at(1), tone: 'gold' },
		{ place: 3, entrant: at(3), tone: 'lava' }
	]);
	const fourth = $derived(at(4));
</script>

<div class="podium" role="list" aria-label="Siegertreppchen">
	{#each steps as step (step.place)}
		{#if step.entrant}
			<div class="step p{step.place}" role="listitem">
				{#if trophy}<span class="trophy" aria-hidden="true">{@render trophy(step.place)}</span>{/if}
				<p class="name">{step.entrant.name}</p>
				<div class="block" data-tone={step.tone === 'silver' ? undefined : step.tone} class:silver={step.tone === 'silver'}>
					<span class="place">{step.place}</span>
					<span class="visually-hidden">. Platz</span>
				</div>
			</div>
		{/if}
	{/each}
</div>
{#if fourth}<p class="fourth soft">4. Platz: <strong>{fourth.name}</strong></p>{/if}

<style>
	.podium {
		display: flex;
		align-items: flex-end;
		justify-content: center;
		gap: 10px;
		min-height: 260px;
	}

	.step {
		display: grid;
		justify-items: center;
		gap: 6px;
		width: min(30%, 170px);
	}

	.trophy {
		width: 48px;
		height: 48px;
	}

	.p1 .trophy {
		width: 64px;
		height: 64px;
	}

	.name {
		max-width: 100%;
		margin: 0;
		overflow: hidden;
		font-weight: 800;
		text-align: center;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.block {
		display: grid;
		place-items: start center;
		width: 100%;
		padding-top: 12px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline), var(--drop);
	}

	.block.silver {
		background: #c9ced6;
		color: var(--on-tone);
	}

	.p1 .block {
		height: 140px;
	}

	.p2 .block {
		height: 100px;
	}

	.p3 .block {
		height: 72px;
	}

	.place {
		font-family: var(--font-display);
		font-size: var(--pix-5);
		line-height: 1;
	}

	.fourth {
		margin: 16px 0 0;
		font-weight: 600;
		text-align: center;
	}
</style>
