<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { Snippet } from 'svelte';

	/**
	 * The final places: second, first and third on their steps, the fourth below. Entrants with the
	 * same place stand together on one step (a tie leaves the next place out, as in 1, 1, 3).
	 * `reveal` lets the steps rise one after the other, third place first.
	 */
	let {
		entrants,
		trophy,
		reveal = false
	}: {
		entrants: { name: string; place: number | null; detail?: string }[];
		trophy?: Snippet<[number]>;
		reveal?: boolean;
	} = $props();

	const at = (place: number) => entrants.filter((e) => e.place === place);
	const steps = $derived([
		{ place: 2, entrants: at(2), tone: 'silver' },
		{ place: 1, entrants: at(1), tone: 'gold' },
		{ place: 3, entrants: at(3), tone: 'lava' }
	]);
	const fourth = $derived(at(4));
</script>

<div class="podium" class:reveal role="list" aria-label={tr('Siegertreppchen', 'Podium')}>
	{#each steps as step (step.place)}
		{#if step.entrants.length}
			<div class="step p{step.place}" role="listitem">
				{#if trophy}<span class="trophy" aria-hidden="true">{@render trophy(step.place)}</span>{/if}
				{#each step.entrants as entrant (entrant.name)}
					<p class="name">{entrant.name}</p>
					{#if entrant.detail}<p class="detail">{entrant.detail}</p>{/if}
				{/each}
				<div class="block" data-tone={step.tone === 'silver' ? undefined : step.tone} class:silver={step.tone === 'silver'}>
					<span class="place">{step.place}</span>
					<span class="visually-hidden">. Platz{step.entrants.length > 1 ? ', geteilt' : ''}</span>
				</div>
			</div>
		{/if}
	{/each}
</div>
{#if fourth.length}<p class="fourth soft">{tr('4. Platz:', '4th place:')} <strong>{fourth.map((e) => e.name).join(', ')}</strong></p>{/if}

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

	.detail {
		margin: -6px 0 0;
		font-size: 0.8rem;
		font-weight: 700;
		color: var(--ink-soft);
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

	/* the reveal: third, then second, then first; the names land after their step */
	.reveal .step {
		--delay: 0ms;
	}

	.reveal .p2 {
		--delay: 450ms;
	}

	.reveal .p1 {
		--delay: 900ms;
	}

	.reveal .block {
		animation: step-up 600ms var(--ease) var(--delay) both;
	}

	.reveal .name,
	.reveal .detail,
	.reveal .trophy {
		animation: pop var(--slow) var(--ease) calc(var(--delay) + 450ms) both;
	}

	.reveal .p1 .block {
		animation:
			step-up 600ms var(--ease) var(--delay) both,
			shine 1.6s var(--ease) calc(var(--delay) + 700ms) 3;
	}

	@keyframes step-up {
		from {
			opacity: 0;
			transform: translateY(40px);
		}
	}

	@keyframes shine {
		50% {
			box-shadow: var(--bevel), var(--outline), var(--drop), 0 0 0 8px color-mix(in srgb, var(--gold) 45%, transparent);
		}
	}

	.fourth {
		margin: 16px 0 0;
		font-weight: 600;
		text-align: center;
	}
</style>
