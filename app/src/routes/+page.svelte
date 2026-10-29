<script lang="ts">
	import { tr } from '$lib/i18n';
	import { resolve } from '$app/paths';
	import PageHero from '$lib/components/PageHero.svelte';
</script>

<svelte:head>
	<title>mrxmrq</title>
	<meta name="description" content={tr('Portfolio von MrXMrQ', 'Portfolio of MrXMrQ')} />
</svelte:head>

<PageHero
	eyebrow="Portfolio"
	title={tr('Hi, ich bin MrXMrQ.', 'Hi, I’m MrXMrQ.')}
	lead={tr(
		"Hier entsteht gerade mein Portfolio. Schau solange bei den Minecraft-Projekten vorbei.",
		"My portfolio is being built right now. Until then, have a look at the Minecraft projects."
	)}
>
	<a class="btn" data-tone="grass" href={resolve('/minecraft/')}>{tr('Zu den Minecraft-Projekten →', 'To the Minecraft projects →')}</a>
</PageHero>
