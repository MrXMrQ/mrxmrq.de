<script lang="ts">
	import { tr } from '$lib/i18n';
	import Chip from '../Chip.svelte';
	import { coins } from '../texts';
	import { ALL_SPOTS, colorOf, paysOf, placeOf, SPOTS, spotLabel, spotName } from './spots';

	/**
	 * The betting board. A click lays the chosen chip on a spot (`onadd`), a right click takes one
	 * back (`onremove`). Hovering an outside bet lights the numbers it covers. Own chips lie on the
	 * spots as a chip with the amount; the others' chips show as small marks in their colours. After
	 * the ball landed (`result`) the number and every paying spot light up.
	 */
	let {
		bets,
		others = [],
		chips,
		result = null,
		wins = {},
		disabled = false,
		onadd,
		onremove
	}: {
		bets: Record<string, number>;
		others?: { tone: string; name: string; bets: Record<string, number> }[];
		chips: number[];
		result?: number | null;
		wins?: Record<string, number>;
		disabled?: boolean;
		onadd: (spot: string) => void;
		onremove: (spot: string) => void;
	} = $props();

	let hovered = $state<string | null>(null);
	const covered = $derived(new Set(hovered ? SPOTS[hovered] : []));
	const winning = $derived(result === null ? new Set<string>() : new Set(ALL_SPOTS.filter((s) => SPOTS[s].includes(result!))));

	/** the biggest chip that fits in an amount: the one shown on the spot */
	const topChip = (amount: number) => [...chips].sort((a, b) => b - a).find((c) => c <= amount) ?? chips[0];

	const numberOf = (spot: string) => (spot.startsWith('n') ? Number(spot.slice(1)) : null);

	function label(spot: string): string {
		const n = numberOf(spot);
		let text = n === null ? spotLabel(spot) : `${spotLabel(spot)}, ${n === 0 ? tr('grün', 'green') : colorOf(n) === 'red' ? tr('rot', 'red') : tr('schwarz', 'black')}`;
		text += tr(`, zahlt ${paysOf(spot)}:1`, `, pays ${paysOf(spot)}:1`);
		if (bets[spot]) text += tr(`, ${coins(bets[spot])} gesetzt`, `, ${coins(bets[spot])} bet`);
		return text;
	}
</script>

<div class="board" class:locked={disabled} role="group" aria-label={tr('Wettfeld', 'Betting board')}>
	{#each ALL_SPOTS as spot (spot)}
		{@const place = placeOf(spot)}
		{@const n = numberOf(spot)}
		<button
			type="button"
			class="spot"
			class:number={n !== null}
			class:outside={n === null}
			class:covered={n !== null && covered.has(n)}
			class:win={n !== null && n === result}
			class:paid={wins[spot] !== undefined}
			class:lost={result !== null && bets[spot] && !winning.has(spot)}
			data-color={n !== null ? colorOf(n) : spot === 'red' || spot === 'black' ? spot : null}
			style:--wr={place.wide[0]}
			style:--wc={place.wide[1]}
			style:--wrs={place.wide[2]}
			style:--wcs={place.wide[3]}
			style:--tr={place.tall[0]}
			style:--tc={place.tall[1]}
			style:--trs={place.tall[2]}
			style:--tcs={place.tall[3]}
			aria-label={label(spot)}
			aria-disabled={disabled}
			onclick={() => !disabled && onadd(spot)}
			oncontextmenu={(event) => {
				event.preventDefault();
				if (!disabled) onremove(spot);
			}}
			onpointerenter={() => (hovered = spot)}
			onpointerleave={() => hovered === spot && (hovered = null)}
			onfocus={() => (hovered = spot)}
			onblur={() => hovered === spot && (hovered = null)}
		>
			<span class="label" class:pix={n !== null || spot.startsWith('c')}>{spotName(spot)}</span>
			{#if others.some((o) => o.bets[spot])}
				<span class="marks" aria-hidden="true">
					{#each others.filter((o) => o.bets[spot]) as o (o.name)}
						<span class="mark" data-tone={o.tone} title={`${o.name}: ${coins(o.bets[spot])}`}></span>
					{/each}
				</span>
			{/if}
			{#if bets[spot]}
				<span class="stake" aria-hidden="true">
					<Chip value={topChip(bets[spot])} size={32} />
					<span class="amount">{coins(bets[spot])}</span>
				</span>
			{/if}
			{#if wins[spot] !== undefined}
				<span class="won" aria-hidden="true">+{coins(wins[spot])}</span>
			{/if}
		</button>
	{/each}
</div>

<style>
	.board {
		display: grid;
		grid-template-columns: 48px repeat(12, minmax(0, 1fr)) 48px;
		grid-template-rows: repeat(3, 56px) 50px 50px;
		gap: 3px;
		width: 100%;
		padding: 3px;
		background: rgb(255 246 224 / 0.75);
		box-shadow: 0 0 0 3px #16120f;
	}

	.spot {
		position: relative;
		grid-row: var(--wr) / span var(--wrs);
		grid-column: var(--wc) / span var(--wcs);
		display: grid;
		place-items: center;
		min-width: 0;
		padding: 0;
		border: 0;
		background: #17643f;
		color: #fff6e0;
		font: inherit;
		cursor: pointer;
		transition: filter var(--fast) var(--ease);
	}

	.spot[data-color='red'] {
		background: #c92f27;
	}

	.spot[data-color='black'] {
		background: #1d1a17;
	}

	.spot[data-color='green'].number {
		background: #17803d;
	}

	@media (hover: hover) {
		.spot:not([aria-disabled='true']):hover {
			filter: brightness(1.25);
		}
	}

	.spot:focus-visible {
		outline: 3px solid var(--gold);
		outline-offset: -3px;
		z-index: 2;
	}

	.locked .spot {
		cursor: default;
	}

	/* the numbers an outside bet covers, while the pointer rests on it */
	.spot.covered {
		box-shadow: inset 0 0 0 3px var(--gold);
	}

	.label {
		font-size: 0.82rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.03em;
	}

	.label.pix {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		letter-spacing: 0;
		text-transform: none;
	}

	/* an own chip on the spot, with its amount */
	/* the chip at the top of the spot, its amount below it */
	.stake {
		position: absolute;
		inset: 0;
		display: grid;
		justify-items: center;
		align-content: start;
		padding-top: 3px;
		pointer-events: none;
		animation: drop 160ms var(--ease) both;
	}

	.stake :global(.poker-chip) {
		filter: drop-shadow(0 2px 0 rgb(0 0 0 / 0.5));
	}

	.amount {
		position: absolute;
		bottom: 1px;
		padding: 0 3px;
		background: #fffaf0;
		color: #16120f;
		box-shadow: 0 0 0 1px #16120f;
		font-size: 0.66rem;
		font-weight: 800;
		line-height: 1.3;
	}

	@keyframes drop {
		from {
			opacity: 0;
			transform: translateY(-10px);
		}
	}

	/* the others' chips: a mark each, in their colours */
	.marks {
		position: absolute;
		top: 2px;
		left: 2px;
		display: flex;
		gap: 2px;
		pointer-events: none;
	}

	.mark {
		width: 8px;
		height: 8px;
		background: var(--tone);
		box-shadow: 0 0 0 1px #16120f;
	}

	/* the result: the number flashes, paying spots glow, lost chips fade */
	.spot.win {
		z-index: 1;
		box-shadow:
			inset 0 0 0 3px var(--gold),
			0 0 0 3px var(--gold);
		animation: flash 0.5s steps(2) 5;
	}

	@keyframes flash {
		50% {
			filter: brightness(1.6);
		}
	}

	.spot.paid {
		box-shadow: inset 0 0 0 3px var(--gold);
	}

	.spot.lost .stake {
		opacity: 0.35;
	}

	.won {
		position: absolute;
		top: 1px;
		right: 1px;
		z-index: 2;
		padding: 0 3px;
		background: var(--gold);
		color: #16120f;
		box-shadow: 0 0 0 1px #16120f;
		font-size: 0.66rem;
		font-weight: 800;
		pointer-events: none;
	}

	/* phones: the board stands upright, 0 on top, the dozens and even chances on the left */
	@media (max-width: 720px) {
		.board {
			grid-template-columns: minmax(0, 1.2fr) minmax(0, 0.8fr) repeat(3, minmax(0, 1fr));
			grid-template-rows: 44px repeat(12, 40px) 40px;
		}

		.spot {
			grid-row: var(--tr) / span var(--trs);
			grid-column: var(--tc) / span var(--tcs);
		}

		.label {
			font-size: 0.72rem;
		}

		.stake {
			align-content: center;
			padding-top: 0;
		}

		.amount {
			bottom: auto;
			top: 1px;
			right: 1px;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.stake,
		.spot.win {
			animation: none;
		}
	}
</style>
