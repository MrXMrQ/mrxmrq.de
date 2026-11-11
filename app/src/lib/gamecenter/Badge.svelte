<script lang="ts">
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { rarityName, RARITY_TONE } from './texts';
	import type { Rarity } from './types';

	/**
	 * A badge: the quest's icon in a pixel frame in the colour of its rarity. Not unlocked yet it
	 * is grey; legendary ones shine now and then.
	 */
	let {
		icon,
		rarity = 'common',
		size = 48,
		earned = true,
		label
	}: {
		icon: string;
		rarity?: Rarity;
		/** edge length in px (a multiple of 8 keeps the icon sharp) */
		size?: number;
		earned?: boolean;
		/** for screen readers; leave out where the name is written next to it */
		label?: string;
	} = $props();
</script>

<span
	class="badge {rarity}"
	class:off={!earned}
	data-tone={RARITY_TONE[rarity]}
	style:--size="{size}px"
	role={label ? 'img' : undefined}
	aria-label={label ? `${label} · ${rarityName(rarity)}` : undefined}
	aria-hidden={label ? undefined : 'true'}
	title={label}
>
	<PixelIcon name={icon} size={Math.round(size / 16) * 8} />
</span>

<style>
	.badge {
		position: relative;
		display: inline-grid;
		place-items: center;
		flex: none;
		width: var(--size);
		height: var(--size);
		margin: 3px;
		overflow: hidden;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	/* rarer badges get a second, inner frame */
	.rare,
	.epic,
	.legendary {
		box-shadow:
			var(--bevel),
			inset 0 0 0 calc(var(--size) / 12) color-mix(in srgb, var(--tone) 70%, #fff),
			var(--outline-thin);
	}

	.legendary::after {
		content: '';
		position: absolute;
		inset: -50%;
		background: linear-gradient(115deg, transparent 40%, rgb(255 255 255 / 0.55) 50%, transparent 60%);
		animation: shine 4.5s var(--ease) infinite;
		pointer-events: none;
	}

	@keyframes shine {
		0%,
		60% {
			translate: -60% 0;
		}
		100% {
			translate: 60% 0;
		}
	}

	.off {
		background: var(--paper-2);
		color: var(--ink-soft);
		box-shadow: var(--outline-thin);
		opacity: 0.75;
	}

	.off::after {
		display: none;
	}

	@media (prefers-reduced-motion: reduce) {
		.legendary::after {
			animation: none;
			display: none;
		}
	}
</style>
