<script lang="ts">
	import { tr } from '$lib/i18n';
	import Segmented from './Segmented.svelte';
	import { approvalExample, approvalHint, APPROVALS, clock, ROUND_TIMES, ROUNDS, STOP_HELP, STOP_LABELS, STOP_RULES, VOTE_TIMES } from './rules';
	import type { Settings } from './types';

	/**
	 * The rules of a match besides categories and letters. Only the host can change them; the
	 * server checks each one and tells everyone. The line at the threshold counts the seats taken
	 * right now, so the host sees how strict a percentage really is.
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
	const percent = (p: number) => `${p} %`;
</script>

<div class="rules">
	<Segmented label={tr('Zustimmung', 'Approval')} hint={approvalHint(players, settings.approval)} options={APPROVALS} value={settings.approval} format={percent} detail={approvalExample} onchange={(approval) => onchange({ approval })} />
	<Segmented label={tr('Runden', 'Rounds')} options={ROUNDS} value={settings.rounds} onchange={(rounds) => onchange({ rounds })} />
	<Segmented label={tr('Zeit pro Runde', 'Time per round')} options={ROUND_TIMES} value={settings.roundSeconds} format={seconds} onchange={(roundSeconds) => onchange({ roundSeconds })} />
	<Segmented label={tr('Zeit zum Abstimmen', 'Time to vote')} hint={tr('Wer bis dahin nicht abstimmt, stimmt nicht zu.', 'Whoever hasn’t voted by then doesn’t approve.')} options={VOTE_TIMES} value={settings.voteSeconds} format={seconds} onchange={(voteSeconds) => onchange({ voteSeconds })} />
	<Segmented label={tr('Wann endet die Runde?', 'When does a round end?')} hint={STOP_HELP[settings.stopRule]} options={STOP_RULES} value={settings.stopRule} format={(rule) => STOP_LABELS[rule]} onchange={(stopRule) => onchange({ stopRule })} />
</div>

<style>
	.rules {
		display: grid;
		gap: 16px;
	}
</style>
