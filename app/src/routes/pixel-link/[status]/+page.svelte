<script lang="ts">
	import { onMount } from 'svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';

	let { data } = $props();
	const dead = $derived(data.dead);

	// Prerendered at /pixel-link/<id>/ but shown under the short link's own address (/s/<code>):
	// the code is only known in the browser.
	let code = $state('');
	onMount(() => {
		code = location.pathname.match(/^\/s\/([A-Za-z0-9_-]{1,32})\/?$/)?.[1] ?? '';
	});
</script>

<svelte:head>
	<title>{dead.title} · Pixel-Link · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<McHero tone={dead.tone} eyebrow={dead.eyebrow} title={dead.title} lead={dead.lead}>
	{#if code}<p class="code mono">mrxmrq.de/s/{code}</p>{/if}
</McHero>

<section class="band teeth" data-band="night" aria-label="Wie weiter">
	<BandDeco stars seed={53} count={5} />
	<div class="wrap">
		<div class="next">
			{#if dead.check && code}
				<a class="btn" data-tone="gold" href="/pixel-link/?code={encodeURIComponent(code)}#pruefen">Link prüfen</a>
			{/if}
			<a class="btn" data-tone="diamond" href="/pixel-link/">Zu Pixel-Link</a>
			<a class="btn" href="/">Zur Startseite</a>
		</div>
	</div>
</section>

<style>
	.code {
		display: inline-block;
		margin: 18px 0 0;
		padding: 6px 12px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		overflow-wrap: anywhere;
	}

	.next {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 10px;
	}
</style>
