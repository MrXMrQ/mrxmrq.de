<script lang="ts">
	import { tr } from '$lib/i18n';
	import Switch from '../Switch.svelte';
	import { HARD_LETTERS, LETTERS, LETTERS_MIN } from './rules';
	import type { Settings } from './types';

	/** Which letters the server may draw, and whether one may come twice. Only the host sees this. */
	let { settings, onchange }: { settings: Settings; onchange: (changes: Partial<Settings>) => void } = $props();

	const withoutHard = [...LETTERS].filter((c) => !HARD_LETTERS.includes(c)).join('');
	const on = (letter: string) => settings.letters.includes(letter);

	function toggle(letter: string) {
		if (on(letter) && settings.letters.length <= LETTERS_MIN) return;
		onchange({ letters: on(letter) ? settings.letters.replace(letter, '') : [...settings.letters, letter].sort().join('') });
	}
</script>

<div class="editor">
	<p class="soft small">
		{tr('Der Server lost jede Runde einen Buchstaben aus. Q, X und Y bleiben drin, kommen aber seltener.', 'The server draws a letter every round. Q, X and Y stay in, but come up less often.')}
	</p>
	<div class="letters" role="group" aria-label={tr('Buchstaben im Spiel', 'Letters in the game')}>
		{#each LETTERS as letter (letter)}
			<button type="button" class="letter" aria-pressed={on(letter)} disabled={on(letter) && settings.letters.length <= LETTERS_MIN} onclick={() => toggle(letter)}>{letter}</button>
		{/each}
	</div>
	<div class="quick">
		<p class="count">{tr(`${settings.letters.length} von 26 im Spiel`, `${settings.letters.length} of 26 in the game`)}</p>
		<button type="button" class="btn small" onclick={() => onchange({ letters: LETTERS })}>{tr('Alle', 'All')}</button>
		<button type="button" class="btn small" onclick={() => onchange({ letters: withoutHard })}>{tr('Ohne Q, X, Y', 'Without Q, X, Y')}</button>
	</div>
	<Switch
		checked={settings.repeatLetters}
		label={tr('Buchstaben dürfen sich wiederholen', 'Letters may repeat')}
		hint={tr('Aus: Jeder kommt nur einmal, bis alle dran waren.', 'Off: each comes up once until all have been played.')}
		on={tr('Erlaubt', 'Allowed')}
		off={tr('Nein', 'No')}
		onchange={(repeatLetters) => onchange({ repeatLetters })}
	/>
</div>

<style>
	.editor {
		display: grid;
		gap: 12px;
	}

	p {
		margin: 0;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
		font-weight: 600;
	}

	.letters {
		display: grid;
		grid-template-columns: repeat(13, minmax(0, 1fr));
		gap: 4px;
	}

	@media (max-width: 620px) {
		.letters {
			grid-template-columns: repeat(9, minmax(0, 1fr));
		}
	}

	.letter {
		height: 38px;
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--ink-soft);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		opacity: 0.55;
		cursor: pointer;
		transition: translate var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.letter:not(:disabled):hover {
			translate: 0 -2px;
		}
	}

	.letter[aria-pressed='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		opacity: 1;
	}

	.letter:disabled {
		cursor: not-allowed;
	}

	.letter:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.quick {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 6px;
	}

	.count {
		flex: 1;
		min-width: 130px;
		font-weight: 800;
	}

	.quick .btn {
		margin-block: 0 8px;
	}
</style>
