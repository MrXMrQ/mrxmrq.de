<script lang="ts">
	import { HEAD_FALLBACK, headUrl } from './api';

	let { uuid, name, size = 32 }: { uuid: string; name: string; size?: number } = $props();

	let failed = $state(false);
</script>

<img
	class="head"
	src={failed ? HEAD_FALLBACK : headUrl(uuid)}
	alt={name}
	width={size}
	height={size}
	loading="lazy"
	onerror={() => (failed = true)}
/>

<style>
	.head {
		display: block;
		flex: none;
		image-rendering: pixelated;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}
</style>
