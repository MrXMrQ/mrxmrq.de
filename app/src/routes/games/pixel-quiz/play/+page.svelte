<script lang="ts">
	import { goto } from '$app/navigation';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import Board from '$lib/games/quiz/Board.svelte';
	import { QuizConnection } from '$lib/games/quiz/connection.svelte';
	import Contestants from '$lib/games/quiz/Contestants.svelte';
	import QuestionView from '$lib/games/quiz/QuestionView.svelte';
	import { Cameras } from '$lib/games/quiz/rtc.svelte';
	import { keepSeat, seatFor } from '$lib/games/quiz/seats';
	import { isMuted, setMuted, sounds } from '$lib/games/quiz/sounds';
	import type { QuizEvent } from '$lib/games/quiz/types';
	import Stat from '$lib/games/Stat.svelte';

	const game = getGame('pixel-quiz')!;

	// the lobby comes from ?lobby= (only known in the browser: the page is prerendered)
	let lobbyId = $state<string | null>(null);
	let missing = $state(false);
	let conn = $state<QuizConnection | null>(null);
	let muted = $state(false);
	let copied = $state(false);
	let cameras = $state<Cameras | null>(null);

	const info = $derived(conn?.state ?? null);
	const play = $derived(info?.game ?? null);
	const host = $derived(info?.role === 'host');
	const picker = $derived(play?.players.find((p) => p.id === play.turn)?.name ?? null);
	const ranking = $derived(play ? [...play.players].sort((a, b) => b.score - a.score) : []);
	// the other seats that are connected right now (for the camera connections)
	const others = $derived(
		info
			? [...(info.lobby.hostSeat.connected ? ['host'] : []), ...info.game.players.filter((p) => p.connected).map((p) => p.id)].filter(
					(id) => id !== info.you
				)
			: []
	);

	const EVENT_SOUNDS: Partial<Record<QuizEvent['event'], () => void>> = {
		open: sounds.open,
		reveal: sounds.reveal,
		release: sounds.release,
		buzz: sounds.buzz,
		close: sounds.close,
		end: sounds.end
	};

	$effect(() => {
		muted = isMuted();
		const id = new URLSearchParams(location.search).get('lobby');
		const seat = id ? seatFor(id) : null;
		if (!id || !seat) {
			missing = true;
			return;
		}
		lobbyId = id;
		const connection = new QuizConnection(id, seat.token);
		connection.onEvent = (event) => {
			if (event.event === 'judge') (event.result === 'correct' ? sounds.correct : sounds.wrong)();
			else EVENT_SOUNDS[event.event]?.();
			// someone left or dropped: a fresh camera connection when they are back
			if ((event.event === 'gone' || event.event === 'leave') && event.player) cameras?.drop(event.player);
		};
		connection.onSignal = (from, data) => cameras?.signal(from, data);
		connection.connect();
		conn = connection;
		return () => {
			connection.disconnect();
			cameras?.destroy();
		};
	});

	// cameras need to know who this seat is: from the first state on
	$effect(() => {
		const me = info?.you;
		if (conn && me && !cameras) cameras = new Cameras(me, (to, data) => conn?.send({ type: 'signal', to, data }));
	});

	$effect(() => {
		cameras?.sync(others);
	});

	async function toggleCamera() {
		if (!cameras) return;
		if (cameras.on) {
			cameras.stop();
			conn?.send({ type: 'camera', on: false });
		} else if (await cameras.start(others)) {
			conn?.send({ type: 'camera', on: true });
		}
	}

	// the seat is gone for good: forget its token
	$effect(() => {
		if (conn?.closed && lobbyId) keepSeat(lobbyId, null);
	});

	function onkeydown(event: KeyboardEvent) {
		if (event.key !== ' ' || host || !play?.question) return;
		if ((event.target as HTMLElement).closest('input, textarea, button, a')) return;
		event.preventDefault();
		conn?.send({ type: 'buzz' });
	}

	function toggleSound() {
		muted = !muted;
		setMuted(muted);
	}

	async function leave() {
		conn?.send({ type: 'leave' });
		conn?.disconnect();
		if (lobbyId) keepSeat(lobbyId, null);
		await goto('/games/pixel-quiz/');
	}

	async function copyInvite() {
		try {
			await navigator.clipboard.writeText(`${location.origin}/games/pixel-quiz/`);
			copied = true;
			setTimeout(() => (copied = false), 2000);
		} catch {
			copied = false;
		}
	}
</script>

<svelte:window {onkeydown} />

<svelte:head>
	<title>{info ? `${info.lobby.name} · ` : ''}Pixel-Quiz · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell {game} eyebrow={info ? `Lobby ${info.lobby.id} · ${info.lobby.board}` : 'Pixel-Quiz'} jumps={false}>
	{#snippet status()}
		{#if play}
			{#if play.phase !== 'lobby'}
				<Stat label="Runde" value="{play.round + 1}/{play.rounds}" />
				{#if play.multiplier > 1}<Stat label="Punkte" value="×{play.multiplier}" tone="gold" />{/if}
			{/if}
			{#if picker && play.phase === 'board'}<Stat label="Wählt" value={picker} tone="diamond" />{/if}
		{/if}
		{#if info}
			<button class="sound" onclick={toggleCamera} aria-pressed={cameras?.on ?? false}>{cameras?.on ? 'Kamera aus' : 'Kamera an'}</button>
		{/if}
		<button class="sound" onclick={toggleSound} aria-pressed={!muted}>{muted ? 'Ton aus' : 'Ton an'}</button>
	{/snippet}

	<div class="play">
		{#if missing}
			<div class="box flat note">
				<p class="strong">Du bist in dieser Lobby nicht dabei.</p>
				<p class="soft">Tritt über die Lobby-Liste bei.</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-quiz/">Zu den Lobbys</a>
			</div>
		{:else if conn?.closed}
			<div class="box flat note" role="alert">
				<p class="strong">{conn.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-quiz/">Zu den Lobbys</a>
			</div>
		{:else if !info || !play}
			<div class="loading" aria-busy="true" aria-label="Verbinde"><span class="skeleton"></span></div>
		{:else}
			<div class="stage-area">
				{#if play.phase === 'lobby'}
					<section class="box waiting">
						<h2 class="title">{info.lobby.name}</h2>
						<p class="soft">
							Board: <strong>{info.lobby.board}</strong> · {play.players.length}/{info.lobby.maxPlayers} Spieler
							{#if info.lobby.locked}· mit Passwort{/if}
						</p>
						{#if host}
							<p>Deine Freunde finden die Lobby unter Games → Pixel-Quiz. Sobald alle da sind, startest du.</p>
							<div class="actions">
								<button class="btn" data-tone="grass" disabled={!play.players.length} onclick={() => conn?.action('start')}>Spiel starten</button>
								<button class="btn small" onclick={copyInvite}>{copied ? 'Link kopiert ✓' : 'Link kopieren'}</button>
							</div>
						{:else}
							<p>Warte, bis {info.lobby.hostSeat.name} das Spiel startet …</p>
							<button class="btn small" onclick={leave}>Lobby verlassen</button>
						{/if}
					</section>
				{:else if play.phase === 'board'}
					<p class="banner">
						{#if host}Klick die Frage an, die <strong>{picker}</strong> ansagt.
						{:else if play.turn === info.you}Du bist dran: sag deine Frage an!
						{:else}<strong>{picker}</strong> wählt eine Frage.{/if}
					</p>
					<Board board={play.board} {host} onpick={(cat, q) => conn?.action('pick', { cat, q })} />
					{#if host}<button class="btn small end" onclick={() => conn?.action('end')}>Spiel beenden</button>{/if}
				{:else if play.phase === 'question' && play.question}
					<QuestionView
						question={play.question}
						players={play.players}
						{host}
						you={info.you}
						onaction={(action, extra) => conn?.action(action, extra)}
						onbuzz={() => conn?.send({ type: 'buzz' })}
					/>
				{:else if play.phase === 'round-end'}
					<section class="box waiting">
						<h2 class="title">Runde {play.round + 1} vorbei</h2>
						{@render standings()}
						{#if host}
							<button class="btn" data-tone="grass" onclick={() => conn?.action('next-round')}>
								{play.round + 1 < play.rounds ? 'Runde 2 starten (doppelte Punkte)' : 'Zum Ergebnis'}
							</button>
						{:else}
							<p class="soft">Gleich geht's weiter.</p>
						{/if}
					</section>
				{:else if play.phase === 'end'}
					<section class="box waiting">
						<h2 class="title">{ranking[0] ? `${ranking[0].name} gewinnt!` : 'Spiel vorbei'}</h2>
						{@render standings()}
						<div class="actions">
							{#if host}<a class="btn" data-tone={game.tone} href="/games/pixel-quiz/host/">Neue Lobby</a>{/if}
							<a class="btn small" href="/games/pixel-quiz/">Zu den Lobbys</a>
						</div>
					</section>
				{/if}
			</div>

			<p class="message" role="status">
				{#if conn?.status === 'reconnecting'}Verbindung weg, verbinde neu …{:else if conn?.error}{conn.error}{:else if cameras?.error}{cameras.error}{/if}
			</p>

			<Contestants state={info} streams={cameras?.streams ?? {}} onkick={(id) => conn?.action('kick', { player: id })} />
		{/if}
	</div>
</GameShell>

{#snippet standings()}
	<ol class="standings">
		{#each ranking as player, i (player.id)}
			<li><span class="rank num">{i + 1}</span><span class="who">{player.name}</span><span class="num">{player.score}</span></li>
		{/each}
	</ol>
{/snippet}

<style>
	.play {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 10px;
		width: 100%;
	}

	.stage-area {
		display: flex;
		flex-direction: column;
		align-items: center;
		gap: 10px;
		width: 100%;
	}

	.banner {
		margin: 0;
		font-weight: 700;
		text-align: center;
	}

	.waiting {
		display: grid;
		gap: 10px;
		width: min(100%, 620px);
	}

	.waiting p {
		margin: 0;
		font-weight: 600;
	}

	.title {
		margin: 0;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 6px;
	}

	.end {
		align-self: flex-end;
	}

	.standings {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.standings li {
		display: grid;
		grid-template-columns: 2rem minmax(0, 1fr) auto;
		align-items: center;
		gap: 10px;
		padding: 6px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
		font-weight: 700;
	}

	.standings li:first-child {
		border-top: 0;
	}

	.rank {
		text-align: center;
	}

	.standings li:first-child .rank {
		background: var(--gold);
		color: var(--on-tone);
	}

	.message {
		min-height: 24px;
		margin: 0;
		font-weight: 700;
		color: var(--redstone);
	}

	.sound {
		align-self: stretch;
		padding: 6px 12px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.8rem;
		font-weight: 800;
		text-transform: uppercase;
		cursor: pointer;
	}

	.note {
		width: min(100%, 520px);
	}

	.note p {
		margin: 0 0 8px;
	}

	.strong {
		font-weight: 800;
	}

	.loading .skeleton {
		width: min(860px, 90vw);
		height: 360px;
	}
</style>
