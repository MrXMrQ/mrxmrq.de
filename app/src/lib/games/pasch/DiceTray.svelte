<script lang="ts">
	import { tr } from '$lib/i18n';
	import { untrack } from 'svelte';
	import Die from './Die.svelte';

	/**
	 * The five dice on the table. While `roll` changes (a new key), the thrown dice flicker through
	 * random faces for a moment before they show what the server rolled: decoration only, the
	 * values are known already. `ontoggle` makes the dice holdable. Only keys that change while the
	 * tray is there start something: the ones it is mounted with belong to the past.
	 */
	let {
		dice,
		held,
		roll,
		cheer = 0,
		ontoggle
	}: {
		dice: number[];
		held: boolean[];
		/** the dice thrown just now; a new `key` starts the animation */
		roll: { key: number; dice: number[] };
		/** a new key: the dice jump for a Fünferpasch */
		cheer?: number;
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
		rolling = thrown;
		const timer = setInterval(() => {
			flicker = flicker.map((_, i) => (thrown.includes(i) ? 1 + Math.floor(Math.random() * 6) : null));
		}, 70);
		const stop = setTimeout(() => {
			clearInterval(timer);
			flicker = [null, null, null, null, null];
			rolling = [];
		}, 420);
		return () => {
			clearInterval(timer);
			clearTimeout(stop);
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
