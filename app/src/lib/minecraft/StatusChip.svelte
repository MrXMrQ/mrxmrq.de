<script lang="ts">
	import { timeAgo } from './format';

	let {
		reachable,
		count,
		max,
		updatedAt
	}: { reachable?: boolean; count?: number; max?: number; updatedAt?: string } = $props();
</script>

<span class="status">
	{#if reachable}
		<span class="chip" data-tone="white">
			<span class="dot"></span>
			Live · {count ?? 0}/{max ?? 0} online
		</span>
	{:else}
		<span class="chip" data-tone="white" style:--dot="var(--redstone)">
			<span class="dot"></span>
			Server offline
		</span>
	{/if}
	{#if updatedAt}
		<span class="updated muted">aktualisiert {timeAgo(updatedAt)}</span>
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
		font-size: 0.85rem;
	}
</style>
