<script lang="ts">
	import { tr } from '$lib/i18n';
	import { KEY_ROWS, MARK_NAMES, type Lang, type Mark } from './logic';

	/** On-screen keyboard in the colours the letters have had so far; QWERTZ with ä, ö, ü in German. */
	let {
		states,
		lang = 'en',
		disabled = false,
		onkey
	}: {
		states: Record<string, Mark>;
		lang?: Lang;
		disabled?: boolean;
		onkey: (key: string) => void;
	} = $props();
</script>

<div class="keyboard" role="group" aria-label={tr('Tastatur', 'Keyboard')}>
	{#each KEY_ROWS[lang] as row, r (row)}
		<div class="row">
			{#if r === 2}
				<button class="key wide" {disabled} onclick={() => onkey('Enter')}>{tr('Raten', 'Enter')}</button>
			{/if}
			{#each row as letter (letter)}
				{@const mark = states[letter]}
				<button
					class="key {mark ?? ''}"
					{disabled}
					aria-label={mark ? `${letter.toUpperCase()}, ${MARK_NAMES[mark]}` : letter.toUpperCase()}
					onclick={() => onkey(letter)}>{letter}</button
				>
			{/each}
			{#if r === 2}
				<button class="key wide" {disabled} aria-label={tr('Löschen', 'Delete')} onclick={() => onkey('Backspace')}>←</button>
			{/if}
		</div>
	{/each}
</div>

<style>
	.keyboard {
		--key: clamp(38px, 6.2svh, 54px);
		display: grid;
		gap: 6px;
		width: min(100%, 520px);
		user-select: none;
	}

	.row {
		display: flex;
		justify-content: center;
		gap: 5px;
	}

	.key {
		flex: 1 1 0;
		min-width: 0;
		max-width: 46px;
		height: var(--key);
		padding: 0;
		border: 0;
		background: color-mix(in srgb, var(--ink) 10%, var(--white));
		color: var(--ink);
		box-shadow: var(--bevel), var(--outline-thin);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-transform: uppercase;
		cursor: pointer;
		-webkit-tap-highlight-color: transparent;
		transition: transform var(--fast) var(--ease);
	}

	.key.wide {
		flex: 1.6 1 0;
		max-width: 76px;
		font-family: var(--font-body);
		font-size: 0.82rem;
		font-weight: 800;
	}

	.key:active {
		transform: translateY(2px);
	}

	.key:disabled {
		cursor: default;
		opacity: 0.7;
	}

	.key.g {
		background: var(--grass);
		color: var(--on-tone);
	}

	.key.y {
		background: var(--gold);
		color: var(--on-tone);
	}

	.key.b {
		background: #3b3a48;
		color: rgb(255 246 224 / 0.7);
	}
</style>
