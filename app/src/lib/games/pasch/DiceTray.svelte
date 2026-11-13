<script lang="ts" module>
	/** One after the other: the thrown dice rattle, then the first stops, then the next … */
	const FIRST_MS = 380;
	const STEP_MS = 260;

	/** How long a roll of `n` dice takes on the table until the last one lies still. */
	export function rollDuration(n: number, oneByOne: boolean): number {
		return oneByOne && n > 1 ? FIRST_MS + (n - 1) * STEP_MS + 60 : 420;
	}
</script>

<script lang="ts">
	import { tr } from '$lib/i18n';
	import { untrack } from 'svelte';
	import Die from './Die.svelte';

	/**
	 * The five dice on the table. While `roll` changes (a new key), the thrown dice flicker through
	 * random faces for a moment before they show what the server rolled: decoration only, the
	 * values are known already. With `oneByOne` they stop one after the other from the left, like
	 * the reels of the slot machine (`onland` for each). `ontoggle` makes the dice holdable. Only keys that change while the
	 * tray is there start something: the ones it is mounted with belong to the past.
	 */
	let {
		dice,
		held,
		roll,
		cheer = 0,
		oneByOne = false,
		onland,
		ontoggle
	}: {
		dice: number[];
		held: boolean[];
		/** the dice thrown just now; a new `key` starts the animation */
		roll: { key: number; dice: number[] };
		/** a new key: the dice jump for a Pixel-Pasch */
		cheer?: number;
		/** the thrown dice stop one after the other (the player's choice) */
		oneByOne?: boolean;
		/** a die has stopped (one by one: its place among the thrown ones, 0 first) */
		onland?: (k: number, last: boolean) => void;
		ontoggle?: (index: number) => void;
	} = $props();

	let flicker = $state<(number | null)[]>([null, null, null, null, null]);
	let rolling = $state<number[]>([]);
	let cheering = $state(false);
	let cheered = untrack(() => cheer);
	let rolled = untrack(() => roll.key);

	$effect(() => {
		if (!cheer || cheer === cheered) return;
		cheered = cheer;
		cheering = true;
		const stop = setTimeout(() => (cheering = false), 1500);
		return () => {
			clearTimeout(stop);
			cheering = false;
		};
	});

	$effect(() => {
		const { key, dice: thrown } = roll;
		if (!key || key === rolled || !thrown.length) return;
		rolled = key;
		if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
		const order = [...thrown].sort((a, b) => a - b);
		const slow = untrack(() => oneByOne) && order.length > 1;
		rolling = order;
		const timer = setInterval(() => {
			flicker = flicker.map((_, i) => (rolling.includes(i) ? 1 + Math.floor(Math.random() * 6) : null));
		}, 70);
		const stops = slow
			? order.map((die, k) =>
					setTimeout(() => {
						rolling = rolling.filter((i) => i !== die);
						flicker = flicker.map((f, i) => (i === die ? null : f));
						onland?.(k, k === order.length - 1);
					}, FIRST_MS + k * STEP_MS)
				)
			: [];
		const end = setTimeout(() => {
			clearInterval(timer);
			flicker = [null, null, null, null, null];
			rolling = [];
		}, rollDuration(order.length, slow) - (slow ? 60 : 0));
		return () => {
			clearInterval(timer);
			stops.forEach(clearTimeout);
			clearTimeout(end);
			flicker = [null, null, null, null, null];
			rolling = [];
		};
	});
</script>

<div class="tray" role="group" aria-label={tr('Würfel', 'Dice')}>
	{#each dice as value, i (i)}
		<Die
			value={flicker[i] ?? value}
			held={held[i]}
			rolling={rolling.includes(i)}
			cheer={cheering}
			index={i}
			onclick={ontoggle && value ? () => ontoggle(i) : undefined}
		/>
	{/each}
</div>

<style>
	.tray {
		display: flex;
		justify-content: center;
		gap: 10px;
		padding: 24px 8px 18px;
	}

	@media (max-width: 480px) {
		.tray {
			gap: 6px;
		}
	}
</style>
