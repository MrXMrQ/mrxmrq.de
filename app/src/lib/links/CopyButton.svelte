<script lang="ts">
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/** Copies `text` and says so for two seconds. */
	let { text, label, tone }: { text: string; label?: string; tone?: string } = $props();

	let copied = $state<'idle' | 'done' | 'failed'>('idle');
	let timer: ReturnType<typeof setTimeout>;

	async function copy() {
		try {
			await navigator.clipboard.writeText(text);
			copied = 'done';
		} catch {
			// no Clipboard API (plain http, older browsers): the old way
			const area = Object.assign(document.createElement('textarea'), { value: text });
			area.style.cssText = 'position:fixed;opacity:0';
			document.body.append(area);
			area.select();
			copied = document.execCommand('copy') ? 'done' : 'failed';
			area.remove();
		}
		clearTimeout(timer);
		timer = setTimeout(() => (copied = 'idle'), 2000);
	}
</script>

<button class="btn small" class:done={copied === 'done'} type="button" data-tone={tone} onclick={copy}>
	<PixelIcon name="link" size={16} />
	<span aria-live="polite">{copied === 'done' ? tr('Kopiert!', 'Copied!') : copied === 'failed' ? tr('Ging nicht', 'Didn’t work') : (label ?? tr('Kopieren', 'Copy'))}</span>
</button>

<style>
	.btn {
		margin-block: 0;
	}

	.done {
		--btn-bg: var(--grass);
		--btn-fg: var(--on-tone);
	}
</style>
