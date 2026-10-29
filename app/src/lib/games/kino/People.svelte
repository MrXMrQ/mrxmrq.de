<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { KinoConnection } from './connection.svelte';
	import { syncText } from './sync';

	/** Who is in the room, how their player is doing, and (for the host) handing over or removing. */
	let { conn }: { conn: KinoConnection } = $props();

	let asking = $state<{ id: string; what: 'host' | 'kick' } | null>(null);

	const room = $derived(conn.room);
	const host = $derived(conn.isHost);

	function confirm() {
		if (!asking) return;
		conn.send(asking.what === 'host' ? { type: 'host', to: asking.id } : { type: 'kick', who: asking.id });
		asking = null;
	}
</script>

{#if room}
	<section class="people" aria-labelledby="people-h">
		<h2 id="people-h" class="eyebrow">{tr('Im Raum', 'In the room')} · {room.people.length}/{room.room.max}</h2>
		<ul>
			{#each room.people as p (p.id)}
				{@const s = syncText(p.player, p.drift, p.connected)}
				<li class:gone={!p.connected}>
					<span class="name">
						{p.name}
						{#if p.id === room.you}<small>{tr('(du)', '(you)')}</small>{/if}
					</span>
					<span class="tags">
						{#if p.host}<span class="tag host">Host</span>{/if}
						{#if p.guest}<span class="tag">{tr('Gast', 'Guest')}</span>{/if}
						<span class="tag state" data-tone={s.tone} title={p.error ? `${tr('Fehler', 'Error')} ${p.error}` : undefined}>{s.text}</span>
					</span>
					{#if host && p.id !== room.you}
						<span class="acts">
							<button type="button" class="mini" onclick={() => (asking = { id: p.id, what: 'host' })}>{tr('Host machen', 'Make host')}</button>
							<button type="button" class="mini" onclick={() => (asking = { id: p.id, what: 'kick' })}>{tr('Entfernen', 'Remove')}</button>
						</span>
					{/if}
					{#if asking?.id === p.id}
						<span class="ask" role="alertdialog" aria-label={tr('Bestätigen', 'Confirm')}>
							{asking.what === 'host'
								? tr(`${p.name} wird Host, du schaust mit.`, `${p.name} becomes host, you watch along.`)
								: tr(`${p.name} aus dem Raum nehmen?`, `Remove ${p.name} from the room?`)}
							<button type="button" class="mini yes" onclick={confirm}>{tr('Ja', 'Yes')}</button>
							<button type="button" class="mini" onclick={() => (asking = null)}>{tr('Nein', 'No')}</button>
						</span>
					{/if}
				</li>
			{/each}
		</ul>
	</section>
{/if}

<style>
	.people h2 {
		margin: 0 0 8px;
	}

	ul {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 8px;
		padding: 8px 10px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.gone {
		opacity: 0.6;
	}

	.name {
		flex: 1 1 auto;
		min-width: 0;
		font-weight: 750;
		overflow-wrap: anywhere;
	}

	.name small {
		color: var(--ink-soft);
		font-weight: 600;
	}

	.tags {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}

	.tag {
		padding: 1px 6px;
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.03em;
		box-shadow: var(--outline-thin);
		margin: 1px;
	}

	.tag.host {
		background: var(--gold);
		color: var(--on-tone);
	}

	.tag.state[data-tone] {
		background: var(--tone);
		color: var(--tone-fg);
	}

	.acts,
	.ask {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 8px;
		flex-basis: 100%;
		font-size: 0.85rem;
	}

	.mini {
		padding: 2px 8px;
		border: 0;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 1px;
		font: inherit;
		font-size: 0.8rem;
		font-weight: 750;
		cursor: pointer;
	}

	.mini.yes {
		background: var(--gold);
	}
</style>
