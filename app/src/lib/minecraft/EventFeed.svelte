<script lang="ts">
	import { tr } from '$lib/i18n';
	import { playerHref } from './api';
	import { fmtEventTime } from './format';
	import PlayerHead from './PlayerHead.svelte';
	import { reveal } from './reveal';
	import type { FeedEvent, PlayerRef } from './types';

	let {
		slug,
		events,
		pageSize = 10,
		empty
	}: { slug: string; events: FeedEvent[]; pageSize?: number; empty?: string } = $props();

	let pages = $state(1);
	const shown = $derived(events.slice(0, pages * pageSize));

	const key = (e: FeedEvent) => `${e.type}|${e.at}|${e.uuid}|${'id' in e ? e.id : ''}`;

	// Events that arrive with a refresh flash in; the first batch does not.
	let known: Set<string> | null = null;
	const fresh = $derived.by(() => {
		const keys = new Set(events.map(key));
		const isNew = known ? new Set([...keys].filter((k) => !known!.has(k))) : new Set<string>();
		known = keys;
		return isNew;
	});

	// keeps relative times ("vor 3 Min") current
	let now = $state(Date.now());
	$effect(() => {
		const id = setInterval(() => (now = Date.now()), 30_000);
		return () => clearInterval(id);
	});

	const ADV_VERB = $derived({
		task: [tr('hat den Fortschritt', 'made the advancement'), tr('erzielt', '')],
		goal: [tr('hat das Ziel', 'reached the goal'), tr('erreicht', '')],
		challenge: [tr('hat die Aufgabe', 'completed the challenge'), tr('gemeistert', '')]
	});
	const ADV_TONE = { task: 'grass', goal: 'sky', challenge: 'amethyst' } as const;

	/** Splits a death message so the player names in it become links. */
	function linkNames(message: string, players: PlayerRef[]): { text: string; player?: PlayerRef }[] {
		const names = players.map((p) => p.name).sort((a, b) => b.length - a.length);
		if (!names.length) return [{ text: message }];
		const re = new RegExp(`(${names.map((n) => n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'g');
		return message
			.split(re)
			.filter(Boolean)
			.map((part) => ({ text: part, player: players.find((p) => p.name === part) }));
	}
</script>

{#snippet who(p: PlayerRef)}
	<a class="name" href={playerHref(slug, p.name)}>{p.name}</a>
{/snippet}

{#snippet head(p: PlayerRef)}
	<a class="head-link" href={playerHref(slug, p.name)} title={tr(`Spielerseite von ${p.name}`, `Player page of ${p.name}`)}>
		<PlayerHead uuid={p.uuid} name={p.name} size={32} />
	</a>
{/snippet}

{#if shown.length}
	<ol class="feed">
		{#each shown as e, i (key(e))}
			<li
				use:reveal
				style:--i={i % 2}
				class="row"
				class:fresh={fresh.has(key(e))}
				class:first={e.type === 'advancement' && e.first}
				data-kind={e.type === 'advancement' ? e.frame : e.type}
			>
				{@render head(e)}
				<div class="body">
					<p class="msg">
						{#if e.type === 'advancement'}
							{@render who(e)}
							{ADV_VERB[e.frame][0]}
							<span class="adv" data-tone={ADV_TONE[e.frame]}>{e.title}</span>
							{ADV_VERB[e.frame][1]}
						{:else if e.type === 'death'}
							{#each linkNames(e.message, e.killer ? [e, e.killer] : [e]) as part, i (i)}
								{#if part.player}{@render who(part.player)}{:else}{part.text}{/if}
							{/each}
						{:else}
							{@render who(e)} {tr('ist zum ersten Mal auf dem Server. Willkommen!', 'is on the server for the first time. Welcome!')}
						{/if}
					</p>
					<time datetime={e.at}>{fmtEventTime(e.at, now)}</time>
				</div>
				{#if e.type === 'death' && e.killer}
					{@render head(e.killer)}
				{/if}
				{#if e.type === 'advancement' && e.first}
					<span class="first-badge" title={tr('Als Erstes auf dem Server geschafft', 'First on the server to do it')}>1.</span>
				{/if}
			</li>
		{/each}
	</ol>
	{#if events.length > shown.length}
		<button class="btn more" onclick={() => pages++}>{tr('Mehr anzeigen', 'Show more')}</button>
	{/if}
{:else}
	<p class="empty">{empty ?? tr('Noch ist nichts passiert. Das ändert sich.', 'Nothing has happened yet. That will change.')}</p>
{/if}

<style>
	.feed {
		display: grid;
		gap: 12px 20px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	@media (min-width: 760px) {
		.feed {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}
	}

	.row {
		--flash: var(--redstone);
		position: relative;
		display: grid;
		grid-template-columns: 32px minmax(0, 1fr) auto;
		align-items: center;
		gap: 12px;
		min-height: 60px;
		padding: 8px 12px;
		background: var(--paper);
		color: var(--ink);
		box-shadow: var(--outline);
		margin: var(--px);
		transition: transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.row:hover {
			transform: translateX(3px);
		}
	}

	.row[data-kind='task'],
	.row[data-kind='goal'],
	.row[data-kind='join'] {
		--flash: var(--grass);
	}

	.row[data-kind='challenge'] {
		--flash: var(--amethyst);
	}

	/* coloured edge on the left: red deaths, green progress, purple challenges */
	.row::before {
		content: '';
		position: absolute;
		inset: 0 auto 0 0;
		width: 6px;
		background: var(--flash);
	}

	.row.first {
		padding-right: 32px;
	}

	.row.fresh {
		animation: flash-in 0.6s steps(6, jump-none) both;
	}

	.head-link {
		display: block;
		text-decoration: none;
	}

	.head-link :global(.head) {
		margin: 0;
		box-shadow: 0 0 0 3px var(--line);
		transition: box-shadow var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.head-link:hover :global(.head) {
			box-shadow:
				0 0 0 3px var(--line),
				0 0 0 6px var(--gold);
		}
	}

	.body {
		min-width: 0;
	}

	.msg {
		margin: 0;
		font-weight: 600;
		line-height: 1.3;
		overflow-wrap: anywhere;
	}

	.name {
		font-weight: 800;
		text-decoration-color: color-mix(in srgb, currentColor 35%, transparent);
		text-underline-offset: 3px;
	}

	.name:hover {
		background: var(--gold);
		color: var(--on-tone);
	}

	.adv {
		display: inline-block;
		margin: 0 var(--px);
		padding: 0 6px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--outline-thin);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
		vertical-align: -1px;
	}

	time {
		display: block;
		margin-top: 2px;
		font-size: 0.85rem;
		opacity: 0.72;
	}

	.first-badge {
		position: absolute;
		top: -10px;
		right: -10px;
		padding: 0 6px;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--outline-thin);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
	}

	.more {
		margin-top: 20px;
	}

	.empty {
		margin: 0;
		font-size: 1.1rem;
		font-weight: 600;
	}

	@keyframes flash-in {
		0% {
			opacity: 0;
			background: var(--flash);
			transform: translateY(-12px);
		}
		50% {
			opacity: 1;
			background: var(--flash);
			transform: none;
		}
	}
</style>
