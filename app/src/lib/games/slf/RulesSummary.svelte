<script lang="ts">
	import { tr } from '$lib/i18n';
	import { clock, letterHint, STOP_HELP, STOP_LABELS, thresholdLine, thresholdNote, votersPerAnswer } from './rules';
	import type { Settings } from './types';

	/**
	 * What everyone in the lobby agrees to: the threshold in real numbers and, for those who can't
	 * see them in the editor, the other rules in words.
	 */
	let { settings, players, facts = true }: { settings: Settings; players: number; facts?: boolean } = $props();

	const voters = $derived(votersPerAnswer(players));
	const note = $derived(thresholdNote(voters, settings.approval));
</script>

<div class="threshold" data-tone="gold">
	<p class="strong">{thresholdLine(voters, settings.approval)}</p>
	{#if note}<p class="small">{note}</p>{/if}
	<p class="small">
		{tr(
			'Über jede Antwort stimmen die anderen ab, nie die Person, die sie geschrieben hat. Wer nicht abstimmt, stimmt nicht zu.',
			'The others vote on every answer, never the person who wrote it. Whoever doesn’t vote doesn’t approve.'
		)}
	</p>
</div>

{#if facts}
	<dl class="facts">
		<div><dt>{tr('Runden', 'Rounds')}</dt><dd>{settings.rounds}</dd></div>
		<div><dt>{tr('Pro Runde', 'Per round')}</dt><dd>{clock(settings.roundSeconds * 1000)}</dd></div>
		<div><dt>{tr('Abstimmen', 'Voting')}</dt><dd>{clock(settings.voteSeconds * 1000)}</dd></div>
		<div><dt>{tr('Buchstaben', 'Letters')}</dt><dd>{letterHint(settings)}</dd></div>
		<div class="wide"><dt>{STOP_LABELS[settings.stopRule]}</dt><dd class="help">{STOP_HELP[settings.stopRule]}</dd></div>
	</dl>
{/if}

<style>
	.threshold {
		display: grid;
		gap: 4px;
		padding: 10px 12px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.threshold p {
		margin: 0;
	}

	.strong {
		font-weight: 800;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
		font-weight: 600;
	}

	.facts {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(90px, 1fr));
		gap: 10px 14px;
		margin: 0;
	}

	.wide {
		grid-column: 1 / -1;
	}

	.help {
		font-size: 0.9rem;
		font-weight: 600;
	}

	dt {
		color: var(--ink-soft);
		font-size: 0.72rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}

	dd {
		margin: 0;
		font-weight: 800;
	}
</style>
