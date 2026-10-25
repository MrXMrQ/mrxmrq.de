<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import Board from '$lib/games/chess/Board.svelte';
	import {
		CASUAL_TIMES,
		captured,
		clockText,
		COLOR_CHOICES,
		kingSquare,
		MODE_LABELS,
		outcomeFor,
		parseFen,
		positions,
		resultText,
		squareIndex,
		timeLabel
	} from '$lib/games/chess/board';
	import { ChessConnection, chessSeats, playHref, tournamentHref } from '$lib/games/chess/connection.svelte';
	import MoveList from '$lib/games/chess/MoveList.svelte';
	import PlayerBar from '$lib/games/chess/PlayerBar.svelte';
	import { isMuted, setMuted, sounds } from '$lib/games/chess/sounds';
	import type { Color, GameView, LobbyInfo } from '$lib/games/chess/types';
	import GameShell from '$lib/games/GameShell.svelte';
	import Stat from '$lib/games/Stat.svelte';

	const game = getGame('chess')!;
	const NAME_KEY = 'chess:name';

	let id = $state<string | null>(null);
	let conn = $state<ChessConnection | null>(null);
	/** what an invitation shows to someone without a seat */
	let info = $state<LobbyInfo | null>(null);
	let problem = $state<string | null>(null);
	/** a finished game that is no longer live, from /api/chess/games/<id> */
	let past = $state<GameView | null>(null);
	let name = $state('');
	let joining = $state(false);
	let joinError = $state<string | null>(null);
	/** ply on the board while browsing old moves (null: the current position) */
	let shown = $state<number | null>(null);
	let now = $state(0);
	let muted = $state(false);
	let copied = $state(false);
	let confirmResign = $state(false);
	let resultOpen = $state(true);
	let boardSize = $state(0);

	const view = $derived(past ?? conn?.game ?? null);
	const lobby = $derived(past ? null : (conn?.lobby ?? null));
	const me = $derived<Color | null>(view?.you ?? null);
	const bottom = $derived<Color>(me ?? 'white');
	const top = $derived<Color>(bottom === 'white' ? 'black' : 'white');
	const active = $derived(view?.status === 'active');
	const ply = $derived(view ? Math.min(shown ?? view.position.ply, view.position.ply) : 0);
	const live = $derived(!!view && ply === view.position.ply);
	const history = $derived(view ? positions(view.position.uci) : []);
	const board = $derived(view ? (live ? parseFen(view.position.fen) : history[ply]) : []);
	const lastMove = $derived.by<[number, number] | null>(() => {
		const uci = view && ply > 0 ? view.position.uci[ply - 1] : null;
		return uci ? [squareIndex(uci.slice(0, 2)), squareIndex(uci.slice(2, 4))] : null;
	});
	const inCheck = $derived(view && live && view.position.check ? kingSquare(board, view.position.turn) : null);
	const legal = $derived(view && live && active && !past ? view.position.legal : []);
	const myTurn = $derived(active && me !== null && view?.position.turn === me);
	const since = $derived(now && conn ? Math.max(0, now - conn.at) : 0);
	const result = $derived(view && !active ? resultText(view) : null);
	const opponentName = $derived(view && me ? view[me === 'white' ? 'black' : 'white'].name : '');

	function clockOf(color: Color): number | null {
		if (!view) return null;
		const side = view[color];
		if (side.clock === null) return null;
		return view.running === color && !past ? side.clock - since : side.clock;
	}

	function material(color: Color) {
		return board.length ? captured(board, color) : { pieces: [], lead: 0 };
	}

	// the game comes from ?game= (only known in the browser: the page is prerendered); a rematch
	// changes it without leaving the page
	$effect(() => {
		if (!account.ready) return;
		const gid = page.url.searchParams.get('game')?.trim().toUpperCase() ?? '';
		return untrack(() => open(gid));
	});

	function open(gid: string) {
		muted = isMuted();
		id = gid || null;
		conn = null;
		past = null;
		info = null;
		problem = null;
		shown = null;
		resultOpen = true;
		confirmResign = false;
		if (!gid) {
			problem = 'Hier fehlt der Code der Partie.';
			return;
		}
		try {
			name = localStorage.getItem(NAME_KEY) ?? '';
		} catch {
			name = '';
		}
		const token = chessSeats.get(gid);
		if (token || account.user) connect(gid, token);
		else loadInfo(gid);
		return () => conn?.disconnect();
	}

	function connect(gid: string, token: string | null) {
		const connection = new ChessConnection(gid, token);
		connection.onGame = onGame;
		connection.onRematch = (next) => {
			const seat = chessSeats.get(gid);
			if (seat) chessSeats.keep(next, seat);
			goto(playHref(next));
		};
		connection.connect();
		conn = connection;
	}

	async function loadInfo(gid: string) {
		try {
			info = await api<LobbyInfo>(`chess/lobbies/${encodeURIComponent(gid)}`);
		} catch (err) {
			problem = errorText(err);
		}
	}

	// not seated here: maybe an open invitation; a finished game: shown from the API
	$effect(() => {
		const c = conn;
		if (!c?.closed || !id) return;
		const gid = id;
		if (c.finished) {
			const token = chessSeats.get(gid);
			api<{ game: GameView }>(`chess/games/${encodeURIComponent(gid)}`, undefined, token ? { 'x-chess-token': token } : {})
				.then((res) => (past = res.game))
				.catch((err) => (problem = errorText(err)));
		} else if (!c.game && !c.lobby) {
			untrack(() => loadInfo(gid));
		}
	});

	// the clocks and countdowns tick in the browser between two states of the server
	$effect(() => {
		if (!active || past) return;
		now = performance.now();
		const timer = setInterval(() => (now = performance.now()), 100);
		return () => clearInterval(timer);
	});

	function onGame(next: GameView, previous: GameView | null) {
		if (!previous) {
			if (next.status === 'active' && next.position.ply === 0) sounds.start();
			return;
		}
		if (next.position.ply > previous.position.ply) {
			const san = next.position.san.at(-1) ?? '';
			if (san.includes('+') || san.includes('#')) sounds.check();
			else if (san.includes('x')) sounds.capture();
			else sounds.move();
			if (shown !== null && shown >= previous.position.ply) shown = null; // follow the game if at the end
		}
		if (previous.status === 'active' && next.status !== 'active') {
			resultOpen = true;
			confirmResign = false;
			const outcome = next.you ? outcomeFor(next.result, next.you) : null;
			if (outcome === 'win') sounds.win();
			else if (outcome === 'loss') sounds.loss();
			else sounds.draw();
		}
		const theirs = next.you === 'white' ? 'black' : 'white';
		if (next.drawOffer && next.drawOffer !== next.you && previous.drawOffer !== next.drawOffer) sounds.offer();
		if (next.rematch && next.you && next.rematch[theirs] && !previous.rematch?.[theirs]) sounds.offer();
	}

	async function join(event: SubmitEvent) {
		event.preventDefault();
		if (!id) return;
		joining = true;
		joinError = null;
		try {
			const seat = await api<{ token: string }>(`chess/lobbies/${encodeURIComponent(id)}/join`, { name: account.user ? null : name });
			chessSeats.keep(id, seat.token);
			try {
				if (!account.user) localStorage.setItem(NAME_KEY, name);
			} catch {
				// remembering the name is only a convenience
			}
			info = null;
			connect(id, seat.token);
		} catch (err) {
			joinError = errorText(err);
		} finally {
			joining = false;
		}
	}

	function send(type: string, extra: Record<string, unknown> = {}) {
		conn?.send({ type, ...extra });
	}

	async function leaveLobby() {
		send('leave');
		if (id) chessSeats.keep(id, null);
		await goto('/games/chess/');
	}

	async function copyInvite() {
		if (!id) return;
		try {
			await navigator.clipboard.writeText(`${location.origin}${playHref(id)}`);
			copied = true;
			setTimeout(() => (copied = false), 2000);
		} catch {
			copied = false;
		}
	}

	function toggleSound() {
		muted = !muted;
		setMuted(muted);
	}

	function onkeydown(event: KeyboardEvent) {
		if (!view || (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight')) return;
		if ((event.target as HTMLElement).closest('input, select, textarea, [role="grid"]')) return;
		event.preventDefault();
		const at = ply + (event.key === 'ArrowLeft' ? -1 : 1);
		shown = Math.max(0, Math.min(view.position.ply, at));
	}

	const COLOR_TEXT: Record<string, string> = { white: 'Weiß', black: 'Schwarz', random: 'Zufall' };
</script>

<svelte:window {onkeydown} />

<svelte:head>
	<title>{myTurn ? '● Du bist am Zug · ' : ''}Schach · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell
	{game}
	eyebrow={view
		? `${MODE_LABELS[view.mode]}${view.mode === 'tournament' && view.rated ? ' · gewertet' : ''}${view.armageddon ? ' · Armageddon' : ''}`
		: lobby
			? `Lobby ${lobby.id}`
			: 'Online-Schach'}
	jumps={false}
>
	{#snippet status()}
		{#if view?.timeControl}
			<Stat label="Bedenkzeit" value={`${view.timeControl.base.white / 60000}+${view.timeControl.inc / 1000}`} />
		{/if}
		{#if view}<Stat label="Zug" value={Math.floor(view.position.ply / 2) + 1} />{/if}
		<button class="sound" onclick={toggleSound} aria-pressed={!muted}>{muted ? 'Ton aus' : 'Ton an'}</button>
	{/snippet}

	<div class="play">
		{#if problem}
			<div class="box flat note" role="alert">
				<p class="strong">{problem}</p>
				<a class="btn small" data-tone={game.tone} href="/games/chess/">Zur Schach-Übersicht</a>
			</div>
		{:else if info && !view && !lobby}
			{@render invitation(info)}
		{:else if conn?.closed && !view && !lobby && !info}
			<div class="box flat note" role="alert">
				<p class="strong">{conn.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/chess/">Zur Schach-Übersicht</a>
			</div>
		{:else if lobby}
			{@render waitingRoom(lobby)}
		{:else if view}
			{@render arena(view)}
		{:else}
			<div class="loading" aria-busy="true" aria-label="Verbinde"><span class="skeleton"></span></div>
		{/if}
	</div>
</GameShell>

{#snippet invitation(invite: LobbyInfo)}
	<section class="box panel">
		{#if invite.status === 'open'}
			<p class="eyebrow">Einladung</p>
			<h2 class="title">{invite.host} fordert dich heraus</h2>
			<p class="soft">
				{timeLabel(invite.time ?? 'none')} · {invite.host} spielt {COLOR_TEXT[invite.color ?? 'random']} · privat, ohne Wertung
			</p>
			<form class="join" onsubmit={join}>
				{#if account.user}
					<p class="soft small">Du spielst als <strong>{account.user.name}</strong>.</p>
				{:else}
					<label>
						<span>Dein Name</span>
						<input class="input" bind:value={name} required minlength="2" maxlength="16" autocomplete="nickname" />
					</label>
				{/if}
				<button class="btn" data-tone="grass" disabled={joining}>Annehmen</button>
				{#if joinError}<p class="error" role="alert">{joinError}</p>{/if}
			</form>
			{#if !account.user}<p class="soft small">Ohne Konto spielst du als Gast. Gewertete Partien und Turniere gibt es mit <a href="/account/">Konto</a>.</p>{/if}
		{:else if invite.status === 'full'}
			<h2 class="title">Die Lobby ist schon voll</h2>
			<p class="soft">{invite.host} hat schon einen Gegner.</p>
		{:else}
			<h2 class="title">Diese Partie ist privat</h2>
			<p class="soft">Nur die beiden Spieler können sie sehen.</p>
		{/if}
		<a class="btn small" href="/games/chess/">Zur Schach-Übersicht</a>
	</section>
{/snippet}

{#snippet waitingRoom(l: NonNullable<typeof lobby>)}
	{@const host = l.you === 'host'}
	<section class="box panel">
		<p class="eyebrow">Private Lobby · ohne Wertung</p>
		<h2 class="title">
			{#if host}{l.guest ? `${l.guest.name} ist da` : 'Warte auf deinen Gegner'}{:else}Partie gegen {l.host.name}{/if}
		</h2>

		{#if host}
			<div class="invite">
				<p class="code">Code <span class="num">{l.id}</span></p>
				<button class="btn small" data-tone={game.tone} onclick={copyInvite}>{copied ? 'Link kopiert ✓' : 'Einladungslink kopieren'}</button>
			</div>
		{/if}

		<div class="settings">
			<label>
				<span>Bedenkzeit</span>
				<select class="input" value={l.time} disabled={!host} onchange={(e) => send('settings', { time: e.currentTarget.value })}>
					{#each CASUAL_TIMES as key (key)}<option value={key}>{timeLabel(key)}</option>{/each}
				</select>
			</label>
			<fieldset>
				<legend>{host ? 'Du spielst' : `${l.host.name} spielt`}</legend>
				<div class="choices">
					{#each COLOR_CHOICES as [value, text] (value)}
						<label class="choice" class:on={l.color === value}>
							<input
								class="visually-hidden"
								type="radio"
								name="color"
								{value}
								checked={l.color === value}
								disabled={!host}
								onchange={() => send('settings', { color: value })}
							/>
							{text}
						</label>
					{/each}
				</div>
			</fieldset>
		</div>

		<ul class="seats">
			<li>
				<span class="dot" class:on={l.host.connected}></span>
				<strong>{l.host.name}</strong> <span class="soft">Host</span>
			</li>
			<li>
				{#if l.guest}
					<span class="dot" class:on={l.guest.connected}></span>
					<strong>{l.guest.name}</strong>
					{#if l.guest.guest}<span class="soft">Gast</span>{/if}
					<span class="chip" class:ready={l.ready}>{l.ready ? 'Bereit' : 'Noch nicht bereit'}</span>
					{#if host}<button class="link" onclick={() => send('kick')}>Entfernen</button>{/if}
				{:else}
					<span class="dot"></span><span class="soft">Noch frei, schick deinem Gegner den Link oder den Code.</span>
				{/if}
			</li>
		</ul>

		<div class="actions">
			{#if host}
				<button class="btn" data-tone="grass" disabled={!l.guest || !l.ready || !l.guest.connected} onclick={() => send('start')}>Partie starten</button>
				<button class="btn small" onclick={() => send('close')}>Lobby schließen</button>
			{:else}
				<button class="btn" data-tone={l.ready ? 'gold' : 'grass'} onclick={() => send('ready', { ready: !l.ready })}>
					{l.ready ? 'Doch nicht bereit' : 'Bereit'}
				</button>
				<button class="btn small" onclick={leaveLobby}>Lobby verlassen</button>
			{/if}
		</div>
		<p class="message" role="status">
			{#if conn?.status === 'reconnecting'}Verbindung weg, verbinde neu …{:else if conn?.error}{conn.error}{:else if host && l.guest && !l.ready}Sobald {l.guest.name} bereit ist, kannst du starten.{:else if !host && l.ready}Warte, bis {l.host.name} startet …{/if}
		</p>
	</section>
{/snippet}

{#snippet arena(v: GameView)}
	<div class="arena">
		<div class="status box flat" class:mine={myTurn} role="status" aria-live="polite">
			{#if past || !active}
				<p class="strong">{result?.title}</p>
				<p class="soft">{result?.reason}</p>
			{:else if conn?.status === 'reconnecting'}
				<p class="strong warn">Verbindung weg, verbinde neu …</p>
				<p class="soft">Deine Uhr läuft weiter.</p>
			{:else if me === null}
				<p class="strong">Du schaust zu</p>
				<p class="soft">{v.position.turn === 'white' ? v.white.name : v.black.name} ist am Zug.</p>
			{:else if v.opponentGrace !== null}
				<p class="strong warn">{opponentName} ist nicht mehr verbunden</p>
				<p class="soft">Kommt {opponentName} nicht zurück, gewinnst du in <span class="num">{clockText(Math.max(0, v.opponentGrace - since)).replace(/\.\d$/, '')}</span>.</p>
			{:else if v.firstMove !== null}
				<p class="strong">{myTurn ? 'Dein erster Zug' : `${opponentName} macht den ersten Zug`}</p>
				<p class="soft">
					Noch <span class="num">{Math.ceil(Math.max(0, v.firstMove - since) / 1000)}</span> s{v.mode === 'tournament'
						? ', sonst ist die Partie verloren.'
						: ', sonst wird die Partie abgebrochen.'}
				</p>
			{:else}
				<p class="strong">{myTurn ? 'Du bist am Zug' : `${opponentName} ist am Zug`}</p>
				{#if v.position.check}<p class="soft">Schach!</p>{:else if !live}<p class="soft">Du siehst eine frühere Stellung.</p>{/if}
			{/if}
			{#if conn?.error && !past}<p class="error">{conn.error}</p>{/if}
		</div>

		<div class="board-col" style:--board={boardSize ? `${boardSize}px` : '100%'}>
			<PlayerBar
				side={v[top]}
				color={top}
				clock={clockOf(top)}
				running={v.running === top}
				toMove={active && v.position.turn === top}
				taken={material(top).pieces}
				lead={material(top).lead}
				outcome={!active ? outcomeFor(v.result, top) : null}
			/>
			<div class="board-wrap">
				<Board {board} orientation={bottom} {legal} {lastMove} check={inCheck} bind:size={boardSize} onmove={(uci) => conn?.move(uci)} />
				{#if result && resultOpen}
					<div class="result" data-tone={me && outcomeFor(v.result, me) === 'win' ? 'grass' : me && outcomeFor(v.result, me) === 'loss' ? 'redstone' : 'gold'}>
						<p class="eyebrow">{result.reason}</p>
						<h2 class="title">{result.title}</h2>
						{#if me && v[me].delta !== null}
							{@const delta = v[me].delta ?? 0}
							<p class="rating">Wertung <span class="num">{(v[me].rating ?? 0) + delta}</span> <strong>({delta >= 0 ? '+' : '−'}{Math.abs(delta)})</strong></p>
						{/if}
						<div class="actions">
							{#if v.mode === 'casual' && me && !past && v.rematch}
								{#if v.rematch[me]}
									<span class="chip">Revanche angefragt …</span>
								{:else}
									<button class="btn small" data-tone="grass" onclick={() => send('rematch')}>
										{v.rematch[me === 'white' ? 'black' : 'white'] ? 'Revanche annehmen' : 'Revanche'}
									</button>
								{/if}
							{:else if v.mode === 'ranked' && me}
								<a class="btn small" data-tone="grass" href="/games/chess/#gewertet">Neue Partie suchen</a>
							{:else if v.tournament}
								<a class="btn small" data-tone="grass" href={tournamentHref(v.tournament)}>Zum Turnier</a>
							{/if}
							<button class="btn small" onclick={() => (resultOpen = false)}>Brett ansehen</button>
						</div>
					</div>
				{/if}
			</div>
			<PlayerBar
				side={v[bottom]}
				color={bottom}
				clock={clockOf(bottom)}
				running={v.running === bottom}
				toMove={active && v.position.turn === bottom}
				you={me === bottom}
				taken={material(bottom).pieces}
				lead={material(bottom).lead}
				outcome={!active ? outcomeFor(v.result, bottom) : null}
			/>
		</div>

		<div class="side-col">
			{#if active && me && !past}
				<div class="controls">
					{#if v.drawOffer && v.drawOffer !== me}
						<div class="offer box flat" data-tone="gold">
							<p class="strong">{opponentName} bietet Remis an</p>
							<div class="actions">
								<button class="btn small" data-tone="grass" onclick={() => send('draw-answer', { accept: true })}>Annehmen</button>
								<button class="btn small" onclick={() => send('draw-answer', { accept: false })}>Ablehnen</button>
							</div>
						</div>
					{/if}
					{#if confirmResign}
						<div class="offer box flat" data-tone="redstone">
							<p class="strong">Wirklich aufgeben?</p>
							<div class="actions">
								<button class="btn small" data-tone="redstone" onclick={() => send('resign')}>Ja, aufgeben</button>
								<button class="btn small" onclick={() => (confirmResign = false)}>Weiterspielen</button>
							</div>
						</div>
					{:else}
						<div class="buttons">
							{#if v.canAbort}
								<button class="btn small" onclick={() => send('abort')}>Abbrechen</button>
							{/if}
							<button class="btn small" disabled={!v.canOffer} onclick={() => send('draw-offer')}>
								{v.drawOffer === me ? 'Remis angeboten' : 'Remis anbieten'}
							</button>
							<button class="btn small" onclick={() => (confirmResign = true)}>Aufgeben</button>
						</div>
					{/if}
					{#if v.canAbort}<p class="soft small">Abbrechen geht, bis beide gezogen haben: ohne Ergebnis{v.rated ? ' und ohne Wertung' : ''}.</p>{/if}
				</div>
			{:else if !active && result && !resultOpen}
				<button class="btn small" onclick={() => (resultOpen = true)}>Ergebnis zeigen</button>
			{/if}
			<MoveList san={v.position.san} shown={ply} onshow={(p) => (shown = p === v.position.ply ? null : p)} />
			<p class="soft small facts">
				{v.mode === 'ranked' ? 'Gewertet' : `${MODE_LABELS[v.mode]}${v.rated ? ', gewertet' : ', ohne Wertung'}`}{v.timeControl
					? ` · ${timeLabel(`${v.timeControl.base.white / 60000}+${v.timeControl.inc / 1000}`)}`
					: ' · ohne Uhr'}{v.armageddon ? ' · Armageddon: Schwarz hat weniger Zeit, ein Remis gewinnt für Schwarz' : ''}
			</p>
			{#if v.tournament && (!active || me === null)}<a class="btn small" href={tournamentHref(v.tournament)}>Zum Turnier</a>{/if}
		</div>
	</div>
{/snippet}

<style>
	.play {
		display: flex;
		flex-direction: column;
		align-items: center;
		width: 100%;
	}

	.panel {
		display: grid;
		gap: 12px;
		width: min(100%, 620px);
	}

	.panel p {
		margin: 0;
	}

	.title {
		margin: 0;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.strong {
		margin: 0;
		font-weight: 800;
	}

	.small {
		font-size: 0.85rem;
	}

	.note {
		width: min(100%, 520px);
	}

	.note p {
		margin: 0 0 8px;
	}

	.join {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 8px 14px;
	}

	.join label,
	.settings label {
		display: grid;
		gap: 4px;
		font-size: 0.85rem;
		font-weight: 800;
	}

	.join .input {
		width: 220px;
		margin: 2px;
	}

	.join .btn,
	.actions .btn {
		margin-block: 0 8px;
	}

	.error {
		flex-basis: 100%;
		margin: 0;
		color: var(--redstone);
		font-weight: 700;
	}

	.invite {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 16px;
	}

	.code {
		font-weight: 800;
		text-transform: uppercase;
	}

	.code .num {
		margin-left: 6px;
		padding: 6px 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		letter-spacing: 0;
	}

	.settings {
		display: flex;
		flex-wrap: wrap;
		gap: 12px 20px;
	}

	.settings select {
		margin: 2px;
	}

	fieldset {
		margin: 0;
		padding: 0;
		border: 0;
	}

	legend {
		margin-bottom: 4px;
		font-size: 0.85rem;
		font-weight: 800;
	}

	.choices {
		display: flex;
		gap: 6px;
	}

	.choice {
		display: flex;
		align-items: center;
		gap: 6px;
		padding: 8px 12px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-weight: 700;
		cursor: pointer;
	}

	.choice.on {
		background: var(--gold);
		color: var(--on-tone);
	}

	.choice:has(input:disabled) {
		cursor: default;
	}

	.choice:has(input:focus-visible) {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.seats {
		display: grid;
		gap: 8px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.seats li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px;
		padding: 8px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
		font-weight: 600;
	}

	.dot {
		width: 10px;
		height: 10px;
		background: var(--ink-soft);
		opacity: 0.4;
	}

	.dot.on {
		background: var(--grass);
		opacity: 1;
	}

	.chip.ready {
		background: var(--grass);
		color: var(--on-tone);
	}

	.link {
		padding: 0;
		border: 0;
		background: none;
		color: var(--redstone);
		font: inherit;
		font-weight: 800;
		text-decoration: underline 2px;
		cursor: pointer;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 6px;
	}

	.message {
		min-height: 24px;
		font-weight: 700;
	}

	/* ----- the game: board on the left, panel on the right (below on phones) ----- */
	.arena {
		display: grid;
		grid-template-areas: 'status' 'board' 'side';
		gap: 10px;
		width: 100%;
		max-width: 980px;
	}

	@media (min-width: 900px) {
		.arena {
			grid-template-areas: 'board status' 'board side';
			grid-template-columns: minmax(0, 1fr) 300px;
			grid-template-rows: auto 1fr;
			align-items: start;
			gap: 10px 24px;
		}
	}

	.status {
		grid-area: status;
		display: grid;
		gap: 2px;
		margin: 2px;
	}

	.status.mine {
		box-shadow:
			var(--outline-thin),
			inset 4px 0 0 var(--grass);
	}

	.warn {
		color: var(--redstone);
	}

	.board-col {
		grid-area: board;
		display: grid;
		justify-items: center;
		gap: 8px;
		width: min(100%, max(300px, calc(var(--room) - 40px)));
		justify-self: center;
	}

	.board-wrap {
		position: relative;
		width: 100%;
	}

	/* the player bars line up with the board */
	.board-col > :global(.bar) {
		width: calc(var(--board) + 2px);
		max-width: 100%;
		box-sizing: border-box;
	}

	.result {
		position: absolute;
		top: 50%;
		left: 50%;
		z-index: 20;
		display: grid;
		gap: 8px;
		width: min(88%, 360px);
		padding: 16px 18px 10px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline), var(--drop);
		translate: -50% -50%;
		text-align: center;
	}

	.result p {
		margin: 0;
	}

	.result .eyebrow {
		opacity: 0.8;
	}

	.result .rating {
		font-weight: 700;
	}

	.result .actions {
		justify-content: center;
		margin-top: 4px;
	}

	.side-col {
		grid-area: side;
		display: grid;
		gap: 10px;
		align-content: start;
	}

	.controls {
		display: grid;
		gap: 8px;
	}

	.controls p {
		margin: 0;
	}

	.buttons {
		display: flex;
		flex-wrap: wrap;
		gap: 0 6px;
	}

	.buttons .btn {
		margin-block: 0 8px;
	}

	.offer {
		display: grid;
		gap: 6px;
	}

	.offer p {
		margin: 0;
	}

	.facts {
		margin: 0;
	}

	/* not possible right now: clearly not clickable */
	.play .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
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

	.loading .skeleton {
		display: block;
		width: min(560px, 90vw);
		height: min(560px, 90vw);
	}
</style>
