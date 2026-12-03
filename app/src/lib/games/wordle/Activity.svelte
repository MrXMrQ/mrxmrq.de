<script lang="ts">
	import { tr } from '$lib/i18n';
	import { api } from '$lib/account.svelte';
	import type { WordleActivity } from '../types';

	/**
	 * Who else plays today's Wordle (in the language shown), like Discord's activity: colour patterns only, never letters.
	 * Asks every few seconds while the tab is visible; asking with the own run keeps the player
	 * listed for the others (the server drops anyone silent for a minute).
	 */
	let { runId, token, lang = 'en' }: { runId: string | null; token?: string | null; lang?: 'en' | 'de' } = $props();

	const EVERY = 5000;
	// while the server does not answer, ask less often (up to once a minute)
	const SLOWEST = 60000;
	let activity = $state<WordleActivity | null>(null);
	let failed = $state(false);

	$effect(() => {
		const id = runId;
		const language = lang;
		activity = null;
		let timer: ReturnType<typeof setTimeout>;
		let stopped = false;
		let failures = 0;

		async function poll() {
			if (document.visibilityState === 'visible') {
				try {
					const params = new URLSearchParams();
					if (id) params.set('run', id);
					if (language !== 'en') params.set('lang', language);
					const query = params.size ? `?${params}` : '';
					activity = await api<WordleActivity>(`games/wordle/activity${query}`, undefined, token ? { 'x-run-token': token } : undefined);
					failed = false;
					failures = 0;
				} catch {
					failed = true;
					failures++;
				}
			}
			if (!stopped) timer = setTimeout(poll, Math.min(SLOWEST, EVERY * 2 ** failures));
		}

		const wake = () => document.visibilityState === 'visible' && (clearTimeout(timer), poll());
		document.addEventListener('visibilitychange', wake);
		poll();
		return () => {
			stopped = true;
			clearTimeout(timer);
			document.removeEventListener('visibilitychange', wake);
		};
	});

	const LABELS = $derived<Record<string, string>>({ g: tr('grün', 'green'), y: tr('gelb', 'yellow'), b: tr('grau', 'grey') });
	const describe = (rows: string[]) =>
		rows.length
			? rows.map((r, i) => tr(`Zeile ${i + 1}`, `Row ${i + 1}`) + `: ${[...r].map((m) => LABELS[m]).join(' ')}`).join('; ')
			: tr('noch kein Versuch', 'no guess yet');
</script>

<section class="panel" aria-labelledby="activity-h">
	<h2 id="activity-h" class="eyebrow">{tr('Spielen gerade', 'Playing now')}</h2>

	{#if !activity}
		<p class="quiet">{failed ? tr('Gerade nicht erreichbar.', 'Can’t be reached right now.') : tr('Wird geladen …', 'Loading …')}</p>
	{:else}
		{#if activity.playing.length}
			<ul aria-label={tr('Spielen gerade', 'Playing now')}>
				{#each activity.playing as player (player.name)}
					<li>
						<span class="who"><span class="dot pulse" aria-hidden="true"></span>{player.name}</span>
						{@render mini(player.rows)}
						<span class="visually-hidden">{describe(player.rows)}</span>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="quiet">{tr('Gerade spielt sonst niemand mit Konto.', 'Nobody else with an account is playing right now.')}</p>
		{/if}
		{#if activity.guests}
			<p class="quiet">{activity.guests === 1 ? tr('Dazu 1 Gast', 'Plus 1 guest') : tr(`Dazu ${activity.guests} Gäste`, `Plus ${activity.guests} guests`)}</p>
		{/if}

		{#if activity.finished.length}
			<h3 class="eyebrow done-h">{tr('Heute fertig', 'Done today')}</h3>
			<ul aria-label={tr('Heute fertig', 'Done today')}>
				{#each activity.finished as player (player.name)}
					<li class="finished">
						<span class="who">
							<span class="badge {player.status}">{player.status === 'won' ? `${player.rows.length}/6` : 'X/6'}</span>
							{player.name}
						</span>
						{@render mini(player.rows)}
						<span class="visually-hidden">{player.status === 'won' ? tr('gelöst', 'solved') : tr('nicht gelöst', 'not solved')}, {describe(player.rows)}</span>
					</li>
				{/each}
			</ul>
		{/if}
	{/if}
	<p class="note">
	{tr('Nur Farben, nie Buchstaben. Wer ohne Bestenlisten spielt, taucht hier nicht auf.', 'Only colours, never letters. Whoever plays without leaderboards doesn’t show up here.')}
</p>
</section>

{#snippet mini(rows: string[])}
	<span class="mini" aria-hidden="true">
		{#each rows as row, r (r)}
			<span class="mini-row">
				{#each row as mark, i (i)}<span class="sq {mark}"></span>{/each}
			</span>
		{/each}
	</span>
{/snippet}

<style>
	.panel {
		padding: 16px;
		background: color-mix(in srgb, var(--white) 70%, transparent);
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 18%, transparent);
	}

	.eyebrow {
		margin-bottom: 12px;
		font-size: var(--pix-2);
	}

	.done-h {
		margin-top: 18px;
	}

	ul {
		display: grid;
		gap: 10px;
		margin: 0;
		padding: 0;
		list-style: none;
		/* a long list scrolls inside the panel, the game stays in place */
		max-height: 34svh;
		overflow-y: auto;
	}

	li {
		display: flex;
		align-items: flex-start;
		justify-content: space-between;
		gap: 10px;
	}

	.who {
		display: flex;
		align-items: center;
		gap: 8px;
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 700;
	}

	.dot {
		flex: none;
		width: 8px;
		height: 8px;
		background: var(--grass);
		box-shadow: 0 0 0 2px var(--paper);
		animation: pulse 2s var(--ease) infinite;
	}

	.badge {
		flex: none;
		padding: 1px 6px;
		background: var(--grass);
		color: var(--on-tone);
		font-size: 0.75rem;
		font-weight: 800;
	}

	.badge.lost {
		background: var(--redstone);
	}

	.finished {
		opacity: 0.85;
	}

	.mini {
		display: grid;
		gap: 2px;
		flex: none;
	}

	.mini-row {
		display: grid;
		grid-template-columns: repeat(5, 9px);
		gap: 2px;
	}

	.sq {
		height: 9px;
		background: #3b3a48;
	}

	.sq.g {
		background: var(--grass);
	}

	.sq.y {
		background: var(--gold);
	}

	.quiet {
		margin: 0 0 8px;
		font-weight: 600;
		opacity: 0.75;
	}

	.note {
		margin: 16px 0 0;
		font-size: 0.82rem;
		opacity: 0.65;
	}
</style>
