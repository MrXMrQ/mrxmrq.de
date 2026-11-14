<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/**
	 * A playing card for Blackjack: rank and suit in the corners, the suit big in the middle; null
	 * is the back (the dealer's hidden card). `motion` picks how it arrives: dealt from the shoe,
	 * turned over (a squeeze, nothing rotates) or not at all; `delay` waits for the cards before it.
	 */
	let {
		card,
		motion = 'none',
		delay = 0
	}: { card: string | null; motion?: 'deal' | 'reveal' | 'none'; delay?: number } = $props();

	const SUITS: Record<string, { icon: string; red: boolean; name: () => string }> = {
		S: { icon: 'spade', red: false, name: () => tr('Pik', 'spades') },
		H: { icon: 'heart', red: true, name: () => tr('Herz', 'hearts') },
		D: { icon: 'diamond', red: true, name: () => tr('Karo', 'diamonds') },
		C: { icon: 'club', red: false, name: () => tr('Kreuz', 'clubs') }
	};

	const rank = $derived(card ? (card[0] === 'T' ? '10' : card[0]) : '');
	const suit = $derived(card ? SUITS[card[1]] : null);
	const label = $derived.by(() => {
		if (!card || !suit) return tr('verdeckte Karte', 'face-down card');
		const names: Record<string, [string, string]> = { A: ['Ass', 'Ace'], K: ['König', 'King'], Q: ['Dame', 'Queen'], J: ['Bube', 'Jack'] };
		const r = names[card[0]] ? tr(names[card[0]][0], names[card[0]][1]) : rank;
		return tr(`${suit.name()} ${r}`, `${r} of ${suit.name()}`);
	});
</script>

<span
	class="card"
	class:back={!card}
	class:red={suit?.red}
	data-motion={motion}
	style:--delay="{delay}ms"
	role="img"
	aria-label={label}
>
	{#if card && suit}
		<span class="corner top"><span class="rank">{rank}</span><PixelIcon name={suit.icon} size={16} /></span>
		<span class="pip"><PixelIcon name={suit.icon} size={32} /></span>
		<span class="corner bottom"><span class="rank">{rank}</span><PixelIcon name={suit.icon} size={16} /></span>
	{:else}
		<span class="pattern"><PixelIcon name="diamond" size={24} /></span>
	{/if}
</span>

<style>
	.card {
		position: relative;
		display: grid;
		place-items: center;
		flex: none;
		width: var(--card-w, 72px);
		height: var(--card-h, 104px);
		background: #fffaf0;
		color: #16120f;
		box-shadow:
			0 0 0 2px #16120f,
			3px 3px 0 2px rgb(0 0 0 / 0.35);
	}

	.card.red {
		color: #d8322a;
	}

	.corner {
		position: absolute;
		display: grid;
		justify-items: center;
		gap: 2px;
	}

	.top {
		top: 6px;
		left: 6px;
	}

	/* not upside down: a pixel 6 on its head reads as a 9 */
	.bottom {
		right: 6px;
		bottom: 6px;
	}

	.rank {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	.back {
		background:
			linear-gradient(45deg, rgb(255 255 255 / 0.14) 25%, transparent 25% 75%, rgb(255 255 255 / 0.14) 75%) 0 0 / 12px 12px,
			#2e62c9;
		color: #ffd83f;
		box-shadow:
			0 0 0 2px #16120f,
			inset 0 0 0 4px #fffaf0,
			3px 3px 0 2px rgb(0 0 0 / 0.35);
	}

	.pattern {
		display: grid;
		place-items: center;
		padding: 6px;
		background: #2e62c9;
		box-shadow: 0 0 0 2px #ffd83f;
	}

	/* dealt from the shoe: --from-x/--from-y are the shoe's place relative to the card (set by the table) */
	[data-motion='deal'] {
		animation: deal 340ms var(--ease) var(--delay) both;
	}

	@keyframes deal {
		from {
			opacity: 0;
			transform: translate(var(--from-x, 140px), var(--from-y, -90px));
		}
		12% {
			opacity: 1;
		}
	}

	/* turned over: squeezed to a line and opened again */
	[data-motion='reveal'] {
		animation: reveal 260ms steps(4) var(--delay) both;
	}

	@keyframes reveal {
		from {
			transform: scaleX(0.05);
		}
	}

	@media (max-width: 600px) {
		.pip :global(svg) {
			width: 24px;
			height: 24px;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		[data-motion='deal'],
		[data-motion='reveal'] {
			animation: none;
		}
	}
</style>
