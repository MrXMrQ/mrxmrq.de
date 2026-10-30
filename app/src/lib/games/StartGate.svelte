<script lang="ts">
	import { tr } from '$lib/i18n';

	/**
	 * In front of a daily puzzle that isn't started yet: opening the page starts nothing, the clock
	 * of the run begins with this button (GameRun.peek, then GameRun.start).
	 */
	let { tone, busy = false, onstart }: { tone: string; busy?: boolean; onstart: () => void } = $props();
</script>

<div class="gate box flat">
	<p class="big">{tr('Bereit?', 'Ready?')}</p>
	<button class="btn" data-tone={tone} disabled={busy} onclick={onstart}>Start</button>
	<p class="small">{tr('Die Zeit läuft erst, wenn du startest.', 'The clock only runs once you start.')}</p>
</div>

<style>
	.gate {
		display: grid;
		justify-items: center;
		gap: 14px;
		width: min(100%, 420px);
		margin-inline: auto;
		padding: 36px 20px;
		text-align: center;
	}

	.big {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
	}

	.small {
		margin: 0;
		font-size: 0.85rem;
		color: var(--ink-soft);
	}
</style>
