<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { Action } from 'svelte/action';
	import type { QuizPlayer, QuizQuestion, QuizState } from './types';

	/** The row at the bottom: host and players with camera picture (or initials) and points. */
	let {
		state,
		streams,
		onkick
	}: {
		state: QuizState;
		/** camera pictures by seat id (the own one included) */
		streams: Record<string, MediaStream>;
		onkick?: (id: string) => void;
	} = $props();

	const game = $derived(state.game);
	const question = $derived<QuizQuestion | null>(game.question);
	const leader = $derived(Math.max(...game.players.map((p) => p.score), 1));

	const video: Action<HTMLVideoElement, MediaStream> = (node, stream) => {
		node.srcObject = stream;
		return { update: (next) => void (node.srcObject = next) };
	};

	const initials = (name: string) => name.slice(0, 2).toUpperCase();

	function badge(p: QuizPlayer): string | null {
		if (question?.answering === p.id) return 'antwortet';
		if (question?.locked.includes(p.id)) return 'falsch';
		if (game.turn === p.id && game.phase === 'board') return tr('wählt', 'picking');
		if (!p.connected) return 'offline';
		return null;
	}
</script>

<ul class="row" aria-label={tr('Kandidaten', 'Contestants')}>
	<li class="seat host-seat" class:off={!state.lobby.hostSeat.connected}>
		{@render picture('host', state.lobby.hostSeat.name, state.lobby.hostSeat.camera)}
		<span class="name">{state.lobby.hostSeat.name}</span>
		<span class="tag">Host</span>
	</li>
	{#each game.players as player (player.id)}
		{@const b = badge(player)}
		<li
			class="seat"
			class:answering={question?.answering === player.id}
			class:turn={game.turn === player.id && game.phase === 'board'}
			class:locked={question?.locked.includes(player.id)}
			class:off={!player.connected}
			class:me={player.id === state.you}
		>
			{@render picture(player.id, player.name, player.camera)}
			<span class="name">{player.name}{player.id === state.you ? ' (du)' : ''}</span>
			<span class="score num" class:lead={player.score === leader && player.score > 0}>{player.score}</span>
			{#if b}<span class="tag {b}">{b}</span>{/if}
			{#if onkick && game.phase === 'lobby' && state.role === 'host'}
				<button class="kick" onclick={() => onkick(player.id)} aria-label={tr(`${player.name} entfernen`, `Remove ${player.name}`)}>×</button>
			{/if}
		</li>
	{/each}
</ul>

{#snippet picture(id: string, name: string, camera: boolean)}
	{#if camera && streams[id]}
		<!-- camera only, no sound (voice is in Discord) -->
		<video class="cam" use:video={streams[id]} autoplay playsinline muted></video>
	{:else}
		<span class="cam initials" aria-hidden="true">{initials(name)}</span>
	{/if}
{/snippet}

<style>
	/* at most as wide as the page, so it scrolls itself on phones ("safe": the first seat stays reachable) */
	.row {
		display: flex;
		justify-content: safe center;
		max-width: 100%;
		box-sizing: border-box;
		gap: 10px;
		margin: 0;
		padding: 2px 2px 6px;
		list-style: none;
		overflow-x: auto;
		scrollbar-width: thin;
	}

	.seat {
		position: relative;
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: center;
		gap: 4px 8px;
		flex: 0 0 auto;
		width: clamp(120px, 14vw, 168px);
		padding: 6px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin), var(--shadow);
		margin: 2px 8px 8px 2px;
		transition: transform var(--fast) var(--ease), box-shadow var(--fast) var(--ease);
	}

	.cam {
		grid-column: 1 / -1;
		width: 100%;
		aspect-ratio: 4 / 3;
		object-fit: cover;
		background: var(--night);
	}

	.initials {
		display: grid;
		place-items: center;
		color: #fff6e0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
	}

	.host-seat .initials {
		background: var(--lapis);
	}

	.name {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-size: 0.85rem;
		font-weight: 800;
	}

	.score {
		line-height: 1;
	}

	.score.lead {
		color: var(--lava);
	}

	.tag {
		position: absolute;
		top: 10px;
		left: 10px;
		padding: 1px 6px;
		background: var(--paper);
		color: var(--ink);
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
		box-shadow: var(--outline-thin);
	}

	.tag.antwortet {
		background: var(--gold);
		color: var(--on-tone);
	}

	.tag.wählt {
		background: var(--diamond);
		color: var(--on-tone);
	}

	.tag.falsch {
		background: var(--redstone);
		color: var(--on-tone);
	}

	.seat.answering {
		transform: translateY(-6px);
		box-shadow: 0 0 0 4px var(--gold), var(--shadow);
		animation: pop 260ms var(--ease);
	}

	.seat.turn {
		box-shadow: 0 0 0 3px var(--diamond), var(--shadow);
	}

	.seat.locked .cam {
		opacity: 0.5;
	}

	.seat.off {
		opacity: 0.55;
	}

	.seat.me .name {
		text-decoration: underline 2px var(--diamond);
		text-underline-offset: 3px;
	}

	.kick {
		position: absolute;
		top: 8px;
		right: 8px;
		width: 26px;
		height: 26px;
		padding: 0;
		border: 0;
		background: var(--redstone);
		color: var(--on-tone);
		font-weight: 800;
		cursor: pointer;
	}

	@media (max-width: 720px) {
		.row {
			justify-content: flex-start;
		}

		.seat {
			width: 112px;
		}

		/* the tags sit on the picture: smaller initials leave them room */
		.initials {
			padding-top: 18px;
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}
</style>
