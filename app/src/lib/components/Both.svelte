<script lang="ts">
	import type { Snippet } from 'svelte';
	import { i18n } from '$lib/i18n';

	/**
	 * Both languages of a text in the same place, the other one invisible: the box always has the
	 * size of the longer one, so switching the language moves nothing around it (the footer).
	 */
	let { de, en }: { de: Snippet; en: Snippet } = $props();

	const english = $derived(i18n.lang === 'en');
</script>

<span class="both">
	<span class="v" class:off={english} lang="de" aria-hidden={english}>{@render de()}</span>
	<span class="v" class:off={!english} lang="en" aria-hidden={!english}>{@render en()}</span>
</span>

<style>
	.both {
		display: grid;
	}

	.v {
		grid-area: 1 / 1;
	}

	/* keeps its room, but is neither seen nor clicked */
	.off {
		visibility: hidden;
	}
</style>
