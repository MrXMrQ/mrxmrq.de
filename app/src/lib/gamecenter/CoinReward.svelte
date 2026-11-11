<script lang="ts">
	import { account } from '$lib/account.svelte';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { coins, lineName } from './texts';
	import type { RunReward } from './types';

	/** The coins of a finished game on its result card: the sum and where it comes from. */
	let { reward }: { reward: RunReward | null | undefined } = $props();
</script>

{#if reward && reward.coins > 0}
	<div class="reward">
		<p class="sum">
			<span class="coin"><PixelIcon name="coin" size={16} /></span>
			<strong class="num">+{coins(reward.coins)} Coins</strong>
		</p>
		{#if reward.lines.length > 1}
			<ul>
				{#each reward.lines as line (line.id)}
					<li><span>{lineName(line.id)}</span><span class="num">{line.coins > 0 ? '+' : ''}{coins(line.coins)}</span></li>
				{/each}
			</ul>
		{/if}
	</div>
{:else if reward}
	<p class="none">{tr('Diesmal keine Coins.', 'No coins this time.')}</p>
{:else if account.ready && !account.user}
	<p class="none"><a href="/account/">{tr('Mit Konto gäbe es Coins dafür →', 'With an account this would earn coins →')}</a></p>
{/if}

<style>
	.reward {
		margin: 0 0 12px;
		padding: 10px 12px;
		background: color-mix(in srgb, var(--white) 55%, transparent);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		animation: rise var(--slow) var(--ease) 0.2s both;
	}

	.sum {
		display: flex;
		align-items: center;
		gap: 8px;
		margin: 0;
	}

	.sum strong {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 1;
	}

	.coin {
		display: grid;
		place-items: center;
		width: 26px;
		height: 26px;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	ul {
		display: grid;
		gap: 2px;
		margin: 8px 0 0;
		padding: 0;
		list-style: none;
		font-size: 0.85rem;
		font-weight: 700;
	}

	li {
		display: flex;
		justify-content: space-between;
		gap: 12px;
	}

	.none {
		margin: 0 0 12px;
		font-weight: 700;
	}

	.none a {
		color: inherit;
	}
</style>
