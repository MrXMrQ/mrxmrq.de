<script lang="ts">
	import { untrack } from 'svelte';
	import { tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import { goto } from '$app/navigation';
	import { getGame } from '$lib/games';
	import { unlockAudio } from '$lib/games/beep';
	import GameShell from '$lib/games/GameShell.svelte';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import Board from '$lib/games/quiz/Board.svelte';
	import ConfirmButton from '$lib/games/quiz/ConfirmButton.svelte';
	import { QuizConnection } from '$lib/games/quiz/connection.svelte';
	import Contestants from '$lib/games/quiz/Contestants.svelte';
	import ModeratorPanel from '$lib/games/quiz/ModeratorPanel.svelte';
	import QuestionView from '$lib/games/quiz/QuestionView.svelte';
	import { JinglePlayback } from '$lib/games/quiz/jingle';
	import Results from '$lib/games/quiz/Results.svelte';
	import { Cameras } from '$lib/games/quiz/rtc.svelte';
	import { keepSeat, seatFor } from '$lib/games/quiz/seats';
	import { canHear, isMuted, setMuted, sounds } from '$lib/games/quiz/sounds';
	import type { QuizEvent, QuizResult } from '$lib/games/quiz/types';
	import Stat from '$lib/games/Stat.svelte';

	const game = getGame('pixel-quiz')!;

	// the lobby comes from ?lobby= (only known in the browser: the page is prerendered)
	let lobbyId = $state<string | null>(null);
	let missing = $state(false);
	let conn = $state<QuizConnection | null>(null);
	let muted = $state(false);
	let copied = $state(false);
	let cameras = $state<Cameras | null>(null);
	// the jingle: whether it plays here (until its sound ended), and a note if it couldn't be heard
	let jinglePlaying = $state(false);
	const jingle = new JinglePlayback((playing) => (jinglePlaying = playing));
	let jingleNote = $state<string | null>(null);
	// the final places stay on screen when the lobby closes afterwards
	let finalResults = $state<QuizResult[] | null>(null);

	const info = $derived(conn?.state ?? null);
	const play = $derived(info?.game ?? null);
	const host = $derived(info?.role === 'host');
	const picker = $derived(play?.players.find((p) => p.id === play.turn)?.name ?? null);
	const ranking = $derived(play ? [...play.players].sort((a, b) => b.score - a.score) : []);
	const timesLine = $derived(
		play
			? tr(
					`Countdown: ${play.times.answer} s Antwortzeit · ${play.times.buzzer} s nach dem Buzzern`,
					`Countdown: ${play.times.answer} s answer time · ${play.times.buzzer} s after a buzz`
				)
			: ''
	);

	$effect(() => {
		if (play?.results) finalResults = play.results;
		else if (play) finalResults = null;
	});
	// the other seats, connected right now
	const seats = $derived(
		info ? [info.lobby.hostSeat, ...info.game.players].filter((seat) => seat.connected && seat.id !== info.you) : []
	);
	// camera connections only go to seats that agreed to them
	const others = $derived(seats.filter((seat) => seat.watching).map((seat) => seat.id));
	const cameraOffer = $derived(!!cameras && !cameras.on && (cameras.watching || seats.some((seat) => seat.camera)));

	const EVENT_SOUNDS: Partial<Record<QuizEvent['event'], () => void>> = {
		open: sounds.open,
		reveal: sounds.reveal,
		release: sounds.release,
		buzz: sounds.buzz,
		solve: sounds.solve,
		timeout: sounds.timeout,
		close: sounds.close,
		end: sounds.end
	};

	async function playJingle(id: number) {
		if (!jingle.start(id, sounds.jingle)) return; // played already
		const hear = await canHear();
		jingleNote =
			hear === 'blocked'
				? tr(
						'Der Browser hält den Ton zurück: tippe einmal auf die Seite, dann hörst du den Jingle beim nächsten Mal.',
						'The browser is holding the sound back: tap the page once, then you’ll hear the jingle next time.'
					)
				: hear === 'muted' && host
					? tr('Der Jingle läuft bei den anderen; bei dir ist der Ton aus.', 'The jingle plays for the others; your sound is off.')
					: null;
	}

	// a tap or key press lets the browser play sound from now on
	function allowSound() {
		unlockAudio();
		jingleNote = null;
	}

	function sendJingle() {
		conn?.action('jingle');
	}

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
			else if (event.event === 'jingle') playJingle(event.id ?? 0);
			else if (event.event === 'countdown') {
				if (event.op === 'start' || event.op === 'reset') sounds.countdown();
			} else EVENT_SOUNDS[event.event]?.();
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

	// a reconnect is a fresh seat on the server: it hears again what this seat agreed to
	$effect(() => {
		if (conn?.status !== 'open' || !cameras) return;
		const [sending, watching] = untrack(() => [cameras?.on, cameras?.watching]);
		if (sending) conn.send({ type: 'camera', on: true });
		else if (watching) conn.send({ type: 'watch', on: true });
	});

	function toggleWatching() {
		if (!cameras) return;
		cameras.watch(!cameras.watching);
		conn?.send({ type: 'watch', on: cameras.watching });
	}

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

<svelte:window {onkeydown} onpointerdown={allowSound} onkeydowncapture={allowSound} />

<svelte:head>
	<title>{info ? `${info.lobby.name} · ` : ''}Pixel-Quiz · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell {game} eyebrow={info ? `Lobby ${info.lobby.id} · ${st(info.lobby.board)}` : 'Pixel-Quiz'} jumps={false}>
	{#snippet status()}
		{#if play}
			{#if play.phase !== 'lobby' && play.phase !== 'end'}
				<Stat label={tr('Runde', 'Round')} value="{play.round + 1}/{play.rounds}" />
				{#if play.multiplier > 1}<Stat label={tr('Punkte', 'Points')} value="×{play.multiplier}" tone="gold" />{/if}
			{/if}
			{#if picker && play.phase === 'board'}<Stat label={tr('Wählt', 'Picking')} value={picker} tone="diamond" />{/if}
		{/if}
		{#if info}
			<MediaToggle kind="camera" on={cameras?.on ?? false} onclick={toggleCamera} />
		{/if}
		<MediaToggle kind="sound" on={!muted} onclick={toggleSound} />
	{/snippet}

	<div class="play">
		{#if missing}
			<div class="box flat note">
				<p class="strong">{tr('Du bist in dieser Lobby nicht dabei.', 'You’re not in this lobby.')}</p>
				<p class="soft">{tr('Tritt über die Lobby-Liste bei.', 'Join from the lobby list.')}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-quiz/">{tr('Zu den Lobbys', 'To the lobbies')}</a>
			</div>
		{:else if conn?.closed}
			<div class="box flat note" role="alert">
				<p class="strong">{conn.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-quiz/">{tr('Zu den Lobbys', 'To the lobbies')}</a>
			</div>
			{#if finalResults}<Results results={finalResults} you={info?.you ?? ''} />{/if}
		{:else if !info || !play}
			<div class="loading" aria-busy="true" aria-label={tr('Verbinde', 'Connecting')}><span class="skeleton"></span></div>
		{:else}
			<div class="stage-area">
				{#if play.phase === 'lobby'}
					<section class="box waiting">
						<h2 class="title">{info.lobby.name}</h2>
						<p class="soft">
							Board: <strong>{st(info.lobby.board)}</strong> · {play.players.length}/{info.lobby.maxPlayers}
							{tr('Spieler', 'players')}
							{#if info.lobby.locked}· {tr('mit Passwort', 'with password')}{/if}
						</p>
						<p class="soft small">{timesLine}</p>
						{#if host}
							<p>{tr('Deine Freunde finden die Lobby unter Games → Pixel-Quiz. Sobald alle da sind, startest du.', 'Your friends find the lobby under Games → Pixel-Quiz. Once everyone is here, you start.')}</p>
							<div class="actions">
								<button class="btn" data-tone="grass" disabled={!play.players.length} onclick={() => conn?.action('start')}>{tr('Spiel starten', 'Start game')}</button>
								<button class="btn small" onclick={copyInvite}>{copied ? tr('Link kopiert ✓', 'Link copied ✓') : tr('Link kopieren', 'Copy link')}</button>
							</div>
							<p class="soft small">
								{tr('Der Start-Jingle unten spielt nur Musik für alle, das Spiel startet erst mit „Spiel starten“.', 'The start jingle below only plays music for everyone; the game starts with “Start game”.')}
							</p>
						{:else}
							<p>{tr(`Warte, bis ${info.lobby.hostSeat.name} das Spiel startet …`, `Waiting for ${info.lobby.hostSeat.name} to start the game …`)}</p>
							<button class="btn small" onclick={leave}>{tr('Lobby verlassen', 'Leave lobby')}</button>
						{/if}
					</section>
				{:else if play.phase === 'board'}
					<p class="banner">
						{#if host}{tr('Klick die Frage an, die', 'Click the question that')} <strong>{picker}</strong> {tr('ansagt.', 'calls.')}
						{:else if play.turn === info.you}{tr('Du bist dran: sag deine Frage an!', 'Your turn: call your question!')}
						{:else}<strong>{picker}</strong> {tr('wählt eine Frage.', 'is picking a question.')}{/if}
					</p>
					<Board board={play.board} {host} onpick={(cat, q) => conn?.action('pick', { cat, q })} />
				{:else if play.phase === 'question' && play.question}
					<div class="question-stage" class:console={host}>
						<QuestionView
							question={play.question}
							players={play.players}
							{host}
							you={info.you}
							onbuzz={() => conn?.send({ type: 'buzz' })}
							ontick={sounds.tick}
						/>
						{#if host}
							<ModeratorPanel
								question={play.question}
								players={play.players}
								times={play.times}
								pending={conn?.pending ?? false}
								onaction={(action, extra) => conn?.action(action, extra)}
								ontick={sounds.tick}
							/>
						{/if}
					</div>
				{:else if play.phase === 'round-end'}
					<section class="box waiting">
						<p class="eyebrow">{tr('Zwischenstand', 'Standings')}</p>
						<h2 class="title">{tr(`Runde ${play.round + 1} vorbei`, `Round ${play.round + 1} over`)}</h2>
						{@render standings()}
						{#if host}
							<button class="btn" data-tone="grass" onclick={() => conn?.action('next-round')}>
								{play.round + 1 < play.rounds ? tr('Runde 2 starten (doppelte Punkte)', 'Start round 2 (double points)') : tr('Zum Ergebnis', 'To the result')}
							</button>
						{:else}
							<p class="soft">{tr('Gleich geht’s weiter.', 'More in a moment.')}</p>
						{/if}
					</section>
				{:else if play.phase === 'end'}
					<Results results={play.results ?? []} you={info.you}>
						{#snippet actions()}
							{#if host}
								<button class="btn" data-tone="grass" onclick={() => conn?.action('again')}>{tr('Nochmal spielen', 'Play again')}</button>
								<a class="btn small" data-tone={game.tone} href="/games/pixel-quiz/host/">{tr('Neue Lobby', 'New lobby')}</a>
							{:else}
								<p class="soft small wait">{tr('Der Host kann mit euch nochmal spielen.', 'The host can play with you again.')}</p>
							{/if}
							<a class="btn small" href="/games/pixel-quiz/">{tr('Zu den Lobbys', 'To the lobbies')}</a>
						{/snippet}
					</Results>
				{/if}
			</div>

			{#if host && play.phase !== 'end'}
				<div class="host-bar" role="group" aria-label={tr('Spiel', 'Game')}>
					{#if play.phase !== 'lobby'}<span class="times soft small">{timesLine}</span>{/if}
					<button class="btn small" data-tone="amethyst" disabled={jinglePlaying} onclick={sendJingle}>
						{jinglePlaying ? tr('Jingle läuft ♪', 'Jingle playing ♪') : tr('Start-Jingle abspielen', 'Play start jingle')}
					</button>
					{#if play.phase === 'board' || play.phase === 'question'}
						<ConfirmButton label={tr('Spiel beenden', 'End game')} confirm={tr('Wirklich beenden?', 'Really end?')} onconfirm={() => conn?.action('end')} />
					{/if}
				</div>
			{/if}
			{#if jingleNote}<p class="note-line soft small" role="status">{jingleNote}</p>{/if}

			<p class="message" role="status">
				{#if conn?.status === 'reconnecting'}{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}{:else if conn?.error}{conn.error}{:else if cameras?.error}{cameras.error}{/if}
			</p>

			{#if cameraOffer}
				<div class="camera-offer box flat">
					<p class="small">
						{#if cameras?.watching}
							{tr('Du siehst die Kameras der anderen.', 'You’re seeing the others’ cameras.')}
						{:else}
							{tr('Jemand hat die Kamera an. Wenn du sie anzeigst, sehen die anderen und der STUN-Dienst von Cloudflare deine IP-Adresse.', 'Someone has their camera on. If you show it, the others and Cloudflare’s STUN service see your IP address.')}
							<a href="/datenschutz/">{tr('Mehr dazu', 'More about this')}</a>
						{/if}
					</p>
					<button class="btn small" onclick={toggleWatching}>
						{cameras?.watching ? tr('Kameras ausblenden', 'Hide cameras') : tr('Kameras der anderen anzeigen', 'Show the others’ cameras')}
					</button>
				</div>
			{/if}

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

	.question-stage {
		display: grid;
		justify-items: center;
		gap: 12px;
		width: 100%;
	}

	/* the host: question and console side by side where there is room, else one below the other */
	@media (min-width: 1100px) {
		.question-stage.console {
			grid-template-columns: minmax(0, 1fr) minmax(0, 430px);
			align-items: start;
		}
	}

	.host-bar {
		display: flex;
		flex-wrap: wrap;
		justify-content: flex-end;
		align-items: center;
		gap: 0 4px;
		width: min(100%, 860px);
	}

	.times {
		margin-right: auto;
		font-weight: 700;
	}

	.host-bar .btn:disabled {
		cursor: default;
		opacity: 0.75;
		transform: none;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
	}

	.wait {
		margin: 0 8px 0 0;
	}

	.camera-offer {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 10px 16px;
		width: min(100%, 720px);
		margin-inline: auto;
		padding: 10px 14px;
	}

	.camera-offer p {
		flex: 1 1 260px;
		margin: 0;
	}

	.note-line {
		margin: 0;
		text-align: center;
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
