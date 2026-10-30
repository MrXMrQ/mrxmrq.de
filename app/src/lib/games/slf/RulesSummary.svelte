<script lang="ts">
	import { tr } from '$lib/i18n';
	import { clock, letterHint, STOP_HELP, STOP_LABELS, thresholdLine, thresholdNote } from './rules';
	import type { Settings } from './types';

	/** What everyone in the lobby agrees to: the rules in words, the threshold in real numbers. */
	let { settings, players }: { settings: Settings; players: number } = $props();

	const voters = $derived(Math.max(2, players));
	const note = $derived(thresholdNote(voters, settings.approval));
</script>

<div class="threshold" data-tone="gold">
	<p class="strong">{thresholdLine(voters, settings.approval)}</p>
	{#if note}<p class="small">{note}</p>{/if}
	<p class="small">
		{tr(
			'Alle stimmen über alle Antworten ab, auch über die eigene. Wer nicht abstimmt, stimmt nicht zu.',
			'Everyone votes on every answer, including their own. Whoever doesn’t vote doesn’t approve.'
		)}
	</p>
</div>

<dl class="facts">
	<div><dt>{tr('Runden', 'Rounds')}</dt><dd>{settings.rounds}</dd></div>
	<div><dt>{tr('Pro Runde', 'Per round')}</dt><dd>{clock(settings.roundSeconds * 1000)}</dd></div>
	<div><dt>{tr('Abstimmen', 'Voting')}</dt><dd>{clock(settings.voteSeconds * 1000)}</dd></div>
	<div><dt>{tr('Rundenende', 'Round ends')}</dt><dd title={STOP_HELP[settings.stopRule]}>{STOP_LABELS[settings.stopRule]}</dd></div>
	<div><dt>{tr('Buchstaben', 'Letters')}</dt><dd>{letterHint(settings)}</dd></div>
</dl>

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

	.small {
		font-size: 0.85rem;
		font-weight: 600;
	}

	.facts {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(110px, 1fr));
		gap: 8px 14px;
		margin: 0;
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
