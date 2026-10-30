<script lang="ts">
	import { tr } from '$lib/i18n';
	import Switch from '../Switch.svelte';
	import Segmented from './Segmented.svelte';
	import { APPROVALS, clock, HARD_LETTERS, LETTERS, LETTERS_MIN, letterHint, requiredVotes, ROUND_TIMES, ROUNDS, STOP_HELP, STOP_LABELS, STOP_RULES, VOTE_TIMES } from './rules';
	import type { Settings } from './types';

	/**
	 * The rules of a match besides the categories. Only the host can change them; the server
	 * checks each one and tells everyone. The numbers next to the threshold are for the
	 * seats taken right now, so the host sees how strict a percentage really is.
	 */
	let {
		settings,
		players,
		onchange
	}: {
		settings: Settings;
		players: number;
		onchange: (changes: Partial<Settings>) => void;
	} = $props();

	const seconds = (s: number) => clock(s * 1000);
	const need = (percent: number) => `${percent} % · ${requiredVotes(Math.max(2, players), percent)}/${Math.max(2, players)}`;

	function toggleLetter(letter: string) {
		const on = settings.letters.includes(letter);
		if (on && settings.letters.length <= LETTERS_MIN) return;
		onchange({ letters: on ? settings.letters.replace(letter, '') : [...settings.letters, letter].sort().join('') });
	}

	const withoutHard = [...LETTERS].filter((c) => !HARD_LETTERS.includes(c)).join('');
</script>

<div class="rules">
	<Segmented label={tr('Zustimmung', 'Approval')} hint={tr('So viele Stimmen braucht eine Antwort, um zu zählen.', 'How many votes an answer needs to count.')} options={APPROVALS} value={settings.approval} format={need} onchange={(approval) => onchange({ approval })} />
	<Segmented label={tr('Runden', 'Rounds')} options={ROUNDS} value={settings.rounds} onchange={(rounds) => onchange({ rounds })} />
	<Segmented label={tr('Zeit pro Runde', 'Time per round')} options={ROUND_TIMES} value={settings.roundSeconds} format={seconds} onchange={(roundSeconds) => onchange({ roundSeconds })} />
	<Segmented label={tr('Zeit zum Abstimmen', 'Time to vote')} hint={tr('Wer bis dahin nicht abstimmt, stimmt nicht zu.', 'Whoever hasn’t voted by then doesn’t approve.')} options={VOTE_TIMES} value={settings.voteSeconds} format={seconds} onchange={(voteSeconds) => onchange({ voteSeconds })} />
	<Segmented label={tr('Wann endet die Runde?', 'When does a round end?')} hint={STOP_HELP[settings.stopRule]} options={STOP_RULES} value={settings.stopRule} format={(rule) => STOP_LABELS[rule]} onchange={(stopRule) => onchange({ stopRule })} />

	<details>
		<summary>{tr('Buchstaben', 'Letters')} <span class="soft">· {letterHint(settings)}</span></summary>
		<p class="soft small">
			{tr('Der Server lost jede Runde einen Buchstaben aus. Q, X und Y bleiben drin, kommen aber seltener.', 'The server draws a letter every round. Q, X and Y stay in, but come up less often.')}
		</p>
		<div class="letters" role="group" aria-label={tr('Buchstaben im Spiel', 'Letters in the game')}>
			{#each LETTERS as letter (letter)}
				<button type="button" class="letter" aria-pressed={settings.letters.includes(letter)} onclick={() => toggleLetter(letter)}>{letter}</button>
			{/each}
		</div>
		<div class="quick">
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
	</details>
</div>

<style>
	.rules {
		display: grid;
		gap: 14px;
	}

	details {
		display: grid;
		gap: 8px;
	}

	summary {
		font-size: 0.85rem;
		font-weight: 800;
		cursor: pointer;
	}

	.small {
		margin: 8px 0;
		font-size: 0.85rem;
	}

	.letters {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(36px, 1fr));
		gap: 4px;
		margin-bottom: 8px;
	}

	.letter {
		height: 36px;
		padding: 0;
		border: 0;
		background: var(--paper-2);
		color: var(--ink-soft);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.letter[aria-pressed='true'] {
		background: var(--white);
		color: var(--ink);
	}

	.letter[aria-pressed='false'] {
		text-decoration: line-through;
	}

	.letter:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.quick {
		display: flex;
		flex-wrap: wrap;
		gap: 0 6px;
	}
</style>
