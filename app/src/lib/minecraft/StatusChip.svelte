<script lang="ts">
	import { fmtDate, timeAgo } from './format';

	let {
		reachable,
		count,
		max,
		updatedAt,
		archived = false
	}: {
		reachable?: boolean;
		count?: number;
		max?: number;
		updatedAt?: string;
		archived?: boolean;
	} = $props();
</script>

<span class="status">
	{#if archived}
		<span class="chip" style:--dot="var(--ink-soft)">
			<span class="dot"></span>
			Archiviert
		</span>
	{:else if reachable}
		<span class="chip">
			<span class="dot pulse"></span>
			Live · {count ?? 0}/{max ?? 0} online
		</span>
	{:else}
		<span class="chip" style:--dot="var(--redstone)">
			<span class="dot"></span>
			Server offline
		</span>
	{/if}
	{#if updatedAt}
		<span class="updated muted">
			{archived ? `Stand ${fmtDate(updatedAt)}` : `aktualisiert ${timeAgo(updatedAt)}`}
		</span>
	{/if}
</span>

<style>
	.status {
		display: inline-flex;
		align-items: center;
		flex-wrap: wrap;
		gap: 4px 12px;
	}

	.updated {
		font-size: 0.82rem;
	}
</style>
