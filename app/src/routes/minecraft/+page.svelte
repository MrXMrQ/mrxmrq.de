<script lang="ts">
	import PageHero from '$lib/components/PageHero.svelte';
	import { loadProjects, projectHref } from '$lib/minecraft/api';
	import { fmtNumber } from '$lib/minecraft/format';
	import { Live } from '$lib/minecraft/live.svelte';
	import { registry } from '$lib/minecraft/registry';
	import StatusChip from '$lib/minecraft/StatusChip.svelte';

	const live = new Live(loadProjects);
	$effect(() => live.start());

	const status = $derived(new Map((live.data ?? []).map((p) => [p.slug, p])));
</script>

<svelte:head>
	<title>Minecraft · mrxmrq</title>
	<meta name="description" content="Minecraft-Projekte mit Bestenlisten und Spieler-Statistiken" />
</svelte:head>

<PageHero
	eyebrow="Minecraft"
	title="Projekte"
	lead="Alle Minecraft-Server, die hier laufen, mit Bestenlisten und Statistiken zu jedem Spieler."
/>

<section class="wrap section">
	<div class="grid" style:--min="320px">
		{#each registry as project (project.slug)}
			{@const s = status.get(project.slug)}
			<a class="card project" data-tone={project.tone} href={projectHref(project.slug)}>
				<span class="short mono">{project.short}</span>
				<h2>{project.name}</h2>
				<p>{project.description}</p>

				<div class="meta">
					{#if s?.ok}
						<StatusChip
							reachable={s.server?.reachable}
							count={s.server?.online}
							max={s.server?.max}
						/>
						<span class="chip" data-tone="white">{fmtNumber(s.players ?? 0)} Spieler</span>
					{:else if live.loading}
						<span class="chip" data-tone="white">Zahlen werden geladen …</span>
					{:else}
						<span class="chip" data-tone="white">Noch keine Daten</span>
					{/if}
				</div>

				<span class="go mono">Stats ansehen →</span>
			</a>
		{/each}
	</div>
</section>

<style>
	.project {
		display: flex;
		flex-direction: column;
		gap: 8px;
		padding: 24px;
		min-height: 260px;
	}

	.short {
		align-self: flex-start;
		padding: 2px 8px;
		background: var(--ink);
		color: var(--paper);
		font-size: 0.8rem;
	}

	h2 {
		margin: 8px 0 0;
	}

	p {
		margin: 0;
	}

	.meta {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 8px;
		margin-top: auto;
		padding-top: 12px;
	}

	.go {
		font-size: 0.85rem;
	}
</style>
