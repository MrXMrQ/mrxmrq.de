<script lang="ts">
	import { account } from '$lib/account.svelte';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { gc } from './store.svelte';
	import { coins } from './texts';

	/**
	 * The stake of a multiplayer lobby (gamify.STAKES on the server): the host picks it, the others
	 * see it with the pot. Every seat pays it at the start, the winner takes the pot, a draw or an
	 * aborted game gives it back. Only accounts play for coins.
	 */
	let {
		stake,
		stakes,
		seats,
		host,
		hasGuest = false,
		onchange
	}: {
		stake: number;
		stakes: number[];
		/** seats taken now (the pot grows with them) */
		seats: number;
		host: boolean;
		/** a guest sits in the lobby: the host can't pick a stake until they leave */
		hasGuest?: boolean;
		onchange: (stake: number) => void;
	} = $props();

	const pot = $derived(stake * Math.max(2, seats));
	const short = $derived(!!account.user && gc.ready && stake > gc.balance);
</script>

<div class="stake" data-tone="gold">
	<p class="head">
		<span class="coin"><PixelIcon name="coin" size={16} /></span>
		<strong>{tr('Um Coins spielen', 'Play for coins')}</strong>
	</p>
	{#if host}
		<div class="choices" role="radiogroup" aria-label={tr('Einsatz pro Spieler', 'Stake per player')}>
			{#each stakes as s (s)}
				<button
					class="choice"
					role="radio"
					aria-checked={stake === s}
					disabled={s > 0 && hasGuest}
					onclick={() => s !== stake && onchange(s)}
				>
					{s ? coins(s) : tr('Ohne', 'None')}
				</button>
			{/each}
		</div>
	{/if}
	<p class="line">
		{#if stake}
			{tr(
				`Einsatz ${coins(stake)} pro Spieler, Pot ${coins(pot)}. Der Sieger bekommt alles, bei Gleichstand wird geteilt, Remis oder Abbruch: alles zurück. Wer geht, verliert seinen Einsatz.`,
				`Stake ${coins(stake)} per player, pot ${coins(pot)}. The winner takes it all, a shared first place shares it, a draw or abort gives it back. Leaving loses your stake.`
			)}
		{:else if host && hasGuest}
			{tr('Mit einem Gast in der Lobby geht es ohne Einsatz.', 'With a guest in the lobby there is no stake.')}
		{:else if host}
			{tr('Ohne Einsatz: nur die üblichen Coins fürs Spielen.', 'No stake: just the usual coins for playing.')}
		{:else}
			{tr('Ohne Einsatz.', 'No stake.')}
		{/if}
	</p>
	{#if short}
		<p class="warn" role="status">
			{tr(`Dein Guthaben (${coins(gc.balance)}) reicht dafür nicht: so startet das Spiel nicht.`, `Your balance (${coins(gc.balance)}) isn’t enough: the game won’t start like this.`)}
		</p>
	{/if}
</div>

<style>
	.stake {
		display: grid;
		gap: 8px;
		margin: 12px 0;
		padding: 12px 14px;
		background: color-mix(in srgb, var(--gold) 18%, var(--white));
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.head {
		display: flex;
		align-items: center;
		gap: 8px;
		margin: 0;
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

	.choices {
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
		padding: 4px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		justify-self: start;
	}

	.choice {
		min-width: 44px;
		min-height: 36px;
		padding: 4px 8px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.choice[aria-checked='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.choice:disabled {
		opacity: 0.45;
		cursor: default;
	}

	.line,
	.warn {
		margin: 0;
		font-size: 0.88rem;
		font-weight: 650;
	}

	.warn {
		color: color-mix(in srgb, var(--redstone) 75%, var(--ink));
		font-weight: 800;
	}
</style>
