<script lang="ts">
	import PageHero from '$lib/components/PageHero.svelte';
	import { loadProjects, projectHref } from '$lib/minecraft/api';
	import DownloadButton from '$lib/minecraft/DownloadButton.svelte';
	import { fmtDate, fmtNumber, timeAgo } from '$lib/minecraft/format';
	import { Live } from '$lib/minecraft/live.svelte';
	import { groupedProjects } from '$lib/minecraft/registry';
	import type { ProjectConfig } from '$lib/minecraft/types';

	const live = new Live(loadProjects);
	$effect(() => live.start());

	const status = $derived(new Map((live.data ?? []).map((p) => [p.slug, p])));
	// Grouped by category; running projects first, archived ones after (with a badge)
	const sections = groupedProjects();
</script>

<svelte:head>
	<title>Minecraft · mrxmrq</title>
	<meta name="description" content="Minecraft-Projekte mit Bestenlisten und Spieler-Statistiken" />
</svelte:head>

<PageHero
	eyebrow="Minecraft"
	title="Projekte"
	lead="Alle Minecraft-Server, die hier laufen – mit Bestenlisten und Statistiken zu jedem Spieler."
/>

{#snippet card(project: ProjectConfig, i: number)}
	{@const s = status.get(project.slug)}
	<article
		class="card project reveal"
		class:archived={project.archived}
		data-tone={project.tone}
		style:--i={i}
	>
		<div class="banner">
			<span class="short mono">{project.short}</span>
			{#if project.archived}
				<span class="chip" style:--dot="var(--ink-soft)"><span class="dot"></span>Archiviert</span>
			{:else if s?.ok}
				<span class="chip" style:--dot={s.server?.reachable ? 'var(--grass)' : 'var(--redstone)'}>
					<span class="dot" class:pulse={s.server?.reachable}></span>
					{s.server?.reachable ? `${s.server.online}/${s.server.max} online` : 'offline'}
				</span>
			{/if}
		</div>

		<div class="body">
			<!-- the link covers the whole card; the download button sits above it -->
			<h2><a class="stretched" href={projectHref(project.slug)}>{project.name}</a></h2>
			<p class="muted">{project.description}</p>

			<dl>
				<div>
					<dt>Spieler</dt>
					<dd class="num">
						{#if s?.ok}{fmtNumber(s.players ?? 0)}{:else if live.loading}<span class="skeleton bar"></span>{:else}–{/if}
					</dd>
				</div>
				<div>
					<dt>{project.archived ? 'Stand' : 'Aktualisiert'}</dt>
					<dd>
						{#if s?.ok && s.updatedAt}
							{project.archived ? fmtDate(s.updatedAt) : timeAgo(s.updatedAt)}
						{:else if live.loading}<span class="skeleton bar"></span>{:else}noch nie{/if}
					</dd>
				</div>
			</dl>

			<div class="actions">
				<span class="go mono" aria-hidden="true">Stats ansehen <span class="arrow">→</span></span>
				{#if s?.download}
					<DownloadButton download={s.download} compact label="{project.name}-Welt herunterladen" />
				{/if}
			</div>
		</div>
	</article>
{/snippet}

{#each sections as { group, projects } (group.id)}
	<section class="wrap section">
		<div class="section-title group-title" data-tone={group.tone ?? 'grass'}>
			<span class="block" aria-hidden="true"></span>
			<h2>{group.name}</h2>
			{#if group.description}<small>{group.description}</small>{/if}
		</div>
		<div class="grid" style:--min="300px">
			{#each projects as project, i (project.slug)}
				{@render card(project, i)}
			{/each}
		</div>
	</section>
{/each}

<style>
	.project {
		display: flex;
		flex-direction: column;
		padding: 0;
		transition:
			transform var(--fast) var(--ease),
			box-shadow var(--fast) var(--ease);
	}

	.project:hover {
		transform: translate(-2px, -3px);
		box-shadow: var(--outline), var(--shadow-lift);
	}

	.project:has(.stretched:focus-visible) {
		outline: 3px solid var(--ink);
		outline-offset: 6px;
	}

	.stretched {
		text-decoration: none;
	}

	.stretched:focus-visible {
		outline: none;
	}

	.stretched::after {
		content: '';
		position: absolute;
		inset: 0;
		z-index: 1;
	}

	.actions {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
		margin-top: auto;
	}

	.actions :global(.dl) {
		position: relative;
		z-index: 2;
		margin-block: 0;
	}

	.banner {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 8px;
		min-height: 96px;
		padding: 14px 16px;
		background-color: var(--tone);
		background-image:
			linear-gradient(45deg, color-mix(in srgb, var(--ink) 9%, transparent) 25%, transparent 25%),
			linear-gradient(-45deg, color-mix(in srgb, var(--ink) 9%, transparent) 25%, transparent 25%),
			linear-gradient(45deg, transparent 75%, color-mix(in srgb, var(--ink) 9%, transparent) 75%),
			linear-gradient(-45deg, transparent 75%, color-mix(in srgb, var(--ink) 9%, transparent) 75%);
		background-size: 16px 16px;
		background-position: 0 0, 0 8px, 8px -8px, -8px 0;
		box-shadow: 0 2px 0 0 var(--line);
		margin-bottom: 2px;
	}

	.short {
		padding: 2px 8px;
		background: var(--ink);
		color: var(--paper);
		font-size: 0.8rem;
	}

	.body {
		display: flex;
		flex-direction: column;
		gap: 4px;
		padding: 18px 20px 20px;
		flex: 1;
	}

	h2 {
		margin: 0;
	}

	p {
		margin: 0 0 8px;
	}

	dl {
		display: flex;
		gap: 28px;
		margin: 8px 0 16px;
	}

	dt {
		font-size: 0.78rem;
		color: var(--ink-soft);
	}

	dd {
		margin: 0;
		font-weight: 600;
	}

	.bar {
		width: 60px;
		height: 1em;
	}

	/* Group header: grass-block icon + grass/dirt strip as separator */
	.group-title {
		align-items: center;
		--grass-top: var(--tone);
		--dirt-1: #8a5a3b;
		--dirt-2: #6b4329;
		--dirt-3: #a3714c;
	}

	.block,
	.group-title::after {
		background:
			linear-gradient(var(--grass-top) 0 0) 0 0 / 100% 5px no-repeat,
			repeating-linear-gradient(90deg, var(--grass-top) 0 4px, transparent 4px 10px, var(--grass-top) 10px 12px, transparent 12px 18px) 0 5px / 100% 3px no-repeat,
			repeating-linear-gradient(90deg, transparent 0 8px, var(--dirt-2) 8px 10px, transparent 10px 19px) 0 17px / 100% 2px no-repeat,
			repeating-linear-gradient(90deg, transparent 0 5px, var(--dirt-2) 5px 7px, transparent 7px 13px, var(--dirt-3) 13px 15px, transparent 15px 22px) 0 9px / 100% 2px no-repeat,
			repeating-linear-gradient(90deg, var(--dirt-3) 0 2px, transparent 2px 9px, var(--dirt-2) 9px 11px, transparent 11px 17px) 0 13px / 100% 2px no-repeat,
			linear-gradient(var(--dirt-1) 0 0) 0 4px / 100% 100% no-repeat;
		box-shadow: 0 0 0 2px var(--line);
	}

	.block {
		width: 22px;
		height: 22px;
		flex: none;
		margin: 2px 2px 2px 2px;
	}

	.group-title::after {
		content: '';
		flex: 1;
		min-width: 40px;
		height: 20px;
		margin: 2px 2px 2px 8px;
	}

	/* Archived: muted banner */
	.archived .banner {
		background-color: color-mix(in srgb, var(--tone) 35%, var(--paper-2));
	}

	.go {
		font-size: 0.82rem;
	}

	.arrow {
		display: inline-block;
		transition: transform var(--fast) var(--ease);
	}

	.project:hover .arrow {
		transform: translateX(5px);
	}
</style>
