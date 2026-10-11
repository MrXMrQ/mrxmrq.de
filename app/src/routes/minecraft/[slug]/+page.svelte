<script lang="ts">
	import PageHero from '$lib/components/PageHero.svelte';

	let { data } = $props();
	const project = $derived(data.project);
</script>

<svelte:head>
	<title>{project.name} · Minecraft · mrxmrq</title>
</svelte:head>

<PageHero eyebrow="Minecraft · {project.short}" title={project.name} lead={project.description} />
