<script lang="ts">
	import { untrack } from 'svelte';

	/** A number that counts up to its value (and on to new values after a refresh). */
	let { value, format }: { value: number; format: (n: number) => string } = $props();

	let shown = $state(0);
	let frame = 0;

	$effect(() => {
		const target = value;
		const from = untrack(() => shown);
		if (from === target) return;
		if (matchMedia('(prefers-reduced-motion: reduce)').matches) {
			shown = target;
			return;
		}
		let start = 0;
		const duration = 900;
		const step = (now: number) => {
			start ||= now;
			const t = Math.min(1, Math.max(0, (now - start) / duration));
			shown = from + (target - from) * (1 - (1 - t) ** 3);
			if (t < 1) frame = requestAnimationFrame(step);
		};
		frame = requestAnimationFrame(step);
		return () => cancelAnimationFrame(frame);
	});
</script>

<!-- the final value for screen readers, the animated one for the eyes -->
<span class="visually-hidden">{format(value)}</span><span aria-hidden="true">{format(shown)}</span>
