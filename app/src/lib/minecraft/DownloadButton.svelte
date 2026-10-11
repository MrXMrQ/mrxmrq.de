<script lang="ts">
	import { downloadUrl } from './api';
	import { fmtBytes } from './format';
	import type { WorldDownload } from './types';

	let {
		download,
		compact = false,
		label = 'Welt herunterladen'
	}: { download: WorldDownload; compact?: boolean; label?: string } = $props();
</script>

{#snippet icon()}
	<svg viewBox="0 0 8 8" width="12" height="12" shape-rendering="crispEdges" aria-hidden="true">
		<path fill="currentColor" d="M3 0h2v4h2v1H6v1H5v1H3V6H2V5H1V4h2zM0 7h8v1H0z" />
	</svg>
{/snippet}

{#if download.pending}
	<span
		class="btn dl pending"
		class:compact
		aria-disabled="true"
		title="Die Welt wird gerade gepackt und ist gleich verfügbar"
	>
		{@render icon()}
		<span>{compact ? '…' : 'Welt wird vorbereitet …'}</span>
	</span>
{:else}
	<a
		class="btn dl"
		class:compact
		data-tone="gold"
		href={downloadUrl(download.file)}
		download
		title="{label} ({fmtBytes(download.size)})"
	>
		{@render icon()}
		{#if compact}
			<span class="visually-hidden">{label}</span>
			<span>{fmtBytes(download.size)}</span>
		{:else}
			<span>{label}</span>
			<span class="size">{fmtBytes(download.size)}</span>
		{/if}
	</a>
{/if}

<style>
	.dl svg {
		flex: none;
	}

	.size {
		padding-left: 8px;
		box-shadow: inset 2px 0 0 0 color-mix(in srgb, var(--on-tone) 35%, transparent);
		font-size: 0.75rem;
	}

	.compact {
		padding: 6px 10px;
		font-size: 0.72rem;
	}

	.pending {
		--btn-bg: var(--paper-2);
		color: var(--ink-soft);
		cursor: progress;
		box-shadow: var(--outline);
	}

	.pending:hover {
		transform: none;
		box-shadow: var(--outline);
	}
</style>
