<script lang="ts">
	import { resolve } from '$app/paths';
	import PageHero from '$lib/components/PageHero.svelte';
</script>

<svelte:head>
	<title>mrxmrq</title>
	<meta name="description" content="Portfolio von MrXMrQ" />
</svelte:head>

<PageHero eyebrow="Portfolio" title="Hi, ich bin MrXMrQ." lead="Hier entsteht gerade mein Portfolio. Schau solange bei den Minecraft-Projekten vorbei.">
	<a class="btn" data-tone="grass" href={resolve('/minecraft/')}>Zu den Minecraft-Projekten →</a>
</PageHero>
