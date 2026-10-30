<script lang="ts">
	import { page } from '$app/state';
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';

	/** 404: a wrong address. Anything else is on our side, e.g. a page that couldn't load after a deployment. */
	const missing = $derived(page.status === 404);
	const title = $derived(missing ? tr('Hier ist nichts', 'Nothing here') : tr('Das hat nicht geklappt', 'That didn’t work'));
</script>

<svelte:head>
	<title>{title} · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<McHero
	tone={missing ? 'diamond' : 'redstone'}
	eyebrow={`${tr('Fehler', 'Error')} ${page.status}`}
	{title}
	lead={missing
		? tr('Diese Seite gibt es nicht (mehr). Vielleicht hat sich ein Tippfehler eingeschlichen.', 'This page doesn’t exist (any more). Maybe there’s a typo in the address.')
		: tr('Beim Laden ist etwas schiefgelaufen. Lade die Seite neu, meist reicht das schon.', 'Something went wrong while loading. Reload the page, that’s usually enough.')}
/>

<section class="band teeth" data-band="night" aria-label={tr('Wie weiter', 'What next')}>
	<BandDeco stars seed={53} count={5} />
	<div class="wrap">
		<div class="next">
			{#if !missing}
				<button class="btn" data-tone="gold" onclick={() => location.reload()}>{tr('Neu laden', 'Reload')}</button>
			{/if}
			<a class="btn" data-tone="grass" href="/">{tr('Zur Startseite', 'To the home page')}</a>
			<a class="btn" data-tone="amethyst" href="/games/">Games</a>
			<a class="btn" href="/minecraft/">Minecraft</a>
		</div>
	</div>
</section>

<style>
	.next {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 10px;
	}
</style>
