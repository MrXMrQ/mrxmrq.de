<script lang="ts">
	import { errorText } from '$lib/account.svelte';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { claimDaily, gc } from './store.svelte';
	import { coins } from './texts';

	/**
	 * Daily Coins: once a day a click claims them. The first day 150, every day in a row 30 more
	 * (at most 20,000); a day without claiming starts again at 150 (gamify.claim_daily). Used in the
	 * coins' panel in the header and on the Gamecenter page.
	 */
	let { compact = false }: { compact?: boolean } = $props();

	let busy = $state(false);
	let got = $state<number | null>(null);
	let problem = $state<string | null>(null);

	async function claim() {
		if (busy) return;
		busy = true;
		problem = null;
		try {
			got = await claimDaily();
		} catch (err) {
			problem = errorText(err);
		}
		busy = false;
	}

	const d = $derived(gc.daily);
</script>

{#if d}
	<div class="daily" class:compact class:open={!d.claimed} data-tone="gold">
		<span class="ico" aria-hidden="true"><PixelIcon name="coin" size={16} /></span>
		<span class="txt">
			<strong>Daily Coins</strong>
			{#if d.claimed}
				<span>
					{got !== null ? tr(`+${coins(got)} abgeholt!`, `+${coins(got)} claimed!`) : tr('Heute abgeholt.', 'Claimed today.')}
					{tr(`Morgen: ${coins(d.next)}`, `Tomorrow: ${coins(d.next)}`)}
				</span>
			{:else}
				<span>
					{d.streak > 1
						? tr(`Tag ${d.streak} in Folge`, `Day ${d.streak} in a row`)
						: tr('Jeden Tag mehr, solange du keinen auslässt', 'More every day, as long as you miss none')}
				</span>
			{/if}
		</span>
		{#if !d.claimed}
			<button class="btn small" data-tone="gold" disabled={busy} onclick={claim}>
				+{coins(d.amount)}
			</button>
		{:else if d.streak > 1}
			<span class="streak" title={tr('Tage in Folge', 'Days in a row')}>{d.streak}×</span>
		{/if}
	</div>
	{#if problem}<p class="problem" role="alert">{problem}</p>{/if}
{/if}

<style>
	.daily {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 8px 10px;
		background: color-mix(in srgb, var(--gold) 16%, var(--white));
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.daily.open {
		background: color-mix(in srgb, var(--gold) 34%, var(--white));
	}

	.ico {
		display: grid;
		place-items: center;
		flex: none;
		width: 28px;
		height: 28px;
		background: var(--gold);
		color: var(--on-tone);
	}

	.txt {
		display: grid;
		flex: 1;
		min-width: 0;
		font-size: 0.85rem;
		font-weight: 600;
		line-height: 1.3;
	}

	.txt strong {
		font-weight: 800;
	}

	.daily .btn {
		flex: none;
		margin: 0;
	}

	.streak {
		flex: none;
		font-weight: 900;
		color: color-mix(in srgb, var(--gold) 45%, var(--ink));
	}

	.problem {
		margin: 6px 0 0;
		font-size: 0.82rem;
		font-weight: 700;
	}
</style>
