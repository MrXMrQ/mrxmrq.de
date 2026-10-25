<script lang="ts">
	import { goto } from '$app/navigation';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import { CASUAL_TIMES, COLOR_CHOICES, TOURNAMENT_TIMES, timeLabel } from '$lib/games/chess/board';
	import ChessProfile from '$lib/games/chess/ChessProfile.svelte';
	import { chessSeats, playHref, profileHref, tournamentHref } from '$lib/games/chess/connection.svelte';
	import { RankedQueue } from '$lib/games/chess/queue.svelte';
	import { sounds } from '$lib/games/chess/sounds';
	import type { Overview, RatingRow } from '$lib/games/chess/types';
	import GameShell from '$lib/games/GameShell.svelte';
	import Stat from '$lib/games/Stat.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('chess')!;

	let overview = $state<Overview | null>(null);
	let loadError = $state<string | null>(null);
	let board = $state<RatingRow[] | null>(null);
	const queue = new RankedQueue();
	let now = $state(0);

	let lobbyTime = $state('5+3');
	let lobbyColor = $state<'random' | 'white' | 'black'>('random');
	let code = $state('');
	let cupName = $state('');
	let cupTime = $state('5+3');
	let cupSeeding = $state<'rating' | 'random'>('rating');
	let cupRated = $state(false);
	let cupCode = $state('');
	let busy = $state<string | null>(null);
	let formError = $state<Record<string, string | null>>({});

	const me = $derived(overview?.me ?? null);
	const waited = $derived(queue.status ? queue.status.waited + Math.max(0, now - queue.status.at) : 0);
	const offerLeft = $derived(queue.offer ? Math.max(0, queue.offer.until - now) : 0);

	async function load() {
		try {
			overview = await api<Overview>('chess/me');
			loadError = null;
		} catch (err) {
			loadError = errorText(err);
		}
	}

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		load();
		api<{ players: RatingRow[] }>('chess/leaderboard')
			.then((res) => (board = res.players))
			.catch(() => (board = []));
	});

	// queue figures and the offer countdown tick in the browser
	$effect(() => {
		if (queue.phase === 'idle' || queue.phase === 'closed') return;
		now = performance.now();
		const timer = setInterval(() => (now = performance.now()), 250);
		return () => clearInterval(timer);
	});

	queue.onFound = () => sounds.found();
	queue.onMatched = (gid) => goto(playHref(gid));
	$effect(() => () => queue.stop());

	async function createLobby(event: SubmitEvent) {
		event.preventDefault();
		busy = 'lobby';
		formError.lobby = null;
		try {
			const lobby = await api<{ id: string; token: string }>('chess/lobbies', { time: lobbyTime, color: lobbyColor });
			chessSeats.keep(lobby.id, lobby.token);
			await goto(playHref(lobby.id));
		} catch (err) {
			formError.lobby = errorText(err);
		} finally {
			busy = null;
		}
	}

	function joinCode(event: SubmitEvent, kind: 'game' | 'cup') {
		event.preventDefault();
		const value = (kind === 'game' ? code : cupCode).trim().toUpperCase();
		if (value) goto(kind === 'game' ? playHref(value) : tournamentHref(value));
	}

	async function createCup(event: SubmitEvent) {
		event.preventDefault();
		busy = 'cup';
		formError.cup = null;
		try {
			const cup = await api<{ id: string }>('chess/tournaments', { name: cupName, time: cupTime, rated: cupRated, seeding: cupSeeding });
			await goto(tournamentHref(cup.id));
		} catch (err) {
			formError.cup = errorText(err);
		} finally {
			busy = null;
		}
	}

	const RUNNING = { casual: 'Deine private Partie', ranked: 'Deine gewertete Partie', tournament: 'Deine Turnierpartie' };

	const seconds = (ms: number) => {
		const s = Math.floor(ms / 1000);
		return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
	};
</script>

<svelte:head>
	<title>Schach · Games · mrxmrq</title>
	<meta name="description" content="Online-Schach mit Uhr: gewertete Partien mit Elo, private Lobbys für Freunde und K.-o.-Turniere für bis zu vier." />
</svelte:head>

<GameShell {game} eyebrow="Online-Schach">
	{#snippet status()}
		{#if me}<Stat label="Deine Wertung" value={me.rating} tone={game.tone} />{/if}
		<Stat label="Partien laufen" value={overview?.playing ?? '–'} />
		<Stat label="Suchen" value={overview?.searching ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">Fair Play</h2>
			<ul>
				<li>Der Server prüft jeden Zug und führt die Uhr. Ergebnisse und Wertung rechnet nur er.</li>
				<li>Die Uhr läuft, sobald beide gezogen haben. Für den ersten Zug hast du 60 Sekunden, im Turnier 2 Minuten.</li>
				<li>Wer länger als 60 Sekunden weg ist, während der Gegner wartet, verliert die Partie.</li>
				<li>Wiederholung, 50-Züge-Regel und zu wenig Material sind automatisch Remis.</li>
			</ul>
			<p class="soft">Nur gewertete Partien verändern deine Elo-Zahl, private und Turnierpartien nicht (außer bei gewerteten Turnieren).</p>
		</section>
	{/snippet}

	<div class="modes">
		{#if me?.active.length}
			<div class="box flat running" data-tone="gold">
				{#each me.active as running (running.id)}
					<p>
						<strong>{RUNNING[running.mode]} gegen {running.opponent} läuft.</strong>
						<a class="btn small" data-tone="grass" href={playHref(running.id)}>Weiterspielen</a>
					</p>
				{/each}
			</div>
		{/if}
		{#if loadError}<p class="box flat" role="alert">{loadError}</p>{/if}

		<section id="gewertet" class="box mode" aria-labelledby="ranked-h">
			<div class="mode-head">
				<h2 id="ranked-h" class="h3">Gewertet</h2>
				<span class="chip">{timeLabel(overview?.ranked ?? '10+5')}</span>
			</div>
			<p class="soft">Ein Gegner in deiner Stärke, Elo-Wertung. Der Suchbereich wird größer, je länger du wartest.</p>
			{#if !account.ready}
				<span class="skeleton line"></span>
			{:else if !account.user}
				<a class="btn" href="/account/">Anmelden zum Spielen</a>
				<p class="soft small">Gewertete Partien gibt es nur mit Konto, damit deine Wertung dir gehört.</p>
			{:else if queue.phase === 'idle' || queue.phase === 'closed'}
				<button class="btn" data-tone="grass" onclick={() => queue.start()}>Gegner suchen</button>
				{#if queue.notice}
					<p class="notice" role="status">
						{queue.notice}
						{#if queue.game}<a href={playHref(queue.game)}>Zur Partie</a>{/if}
						{#if me?.tournament}<a href={tournamentHref(me.tournament)}>Zum Turnier</a>{/if}
					</p>
				{/if}
			{:else if queue.phase === 'searching'}
				<div class="search" role="status">
					<span class="spinner" aria-hidden="true"></span>
					<div>
						<p class="strong">Suche Gegner … <span class="num">{seconds(waited)}</span></p>
						{#if queue.status}
							<p class="soft small">
								Deine Wertung {queue.status.rating} · Bereich ±{queue.status.range} · {queue.status.players}
								{queue.status.players === 1 ? 'Spieler sucht' : 'Spieler suchen'}
							</p>
						{/if}
						{#if queue.reconnecting}<p class="soft small">Verbindung weg, verbinde neu …</p>{/if}
						{#if queue.notice}<p class="soft small">{queue.notice}</p>{/if}
					</div>
					<button class="btn small" onclick={() => queue.stop()}>Abbrechen</button>
				</div>
			{:else if (queue.phase === 'offer' || queue.phase === 'accepted') && queue.offer}
				<div class="found" role="alertdialog" aria-labelledby="found-h">
					<p id="found-h" class="strong">Gegner gefunden: {queue.offer.opponent.name} ({queue.offer.opponent.rating})</p>
					<div class="countdown" aria-hidden="true"><span style:width="{(offerLeft / 15_000) * 100}%"></span></div>
					{#if queue.phase === 'offer'}
						<div class="actions">
							<button class="btn" data-tone="grass" onclick={() => queue.accept()}>Annehmen ({Math.ceil(offerLeft / 1000)})</button>
							<button class="btn small" onclick={() => queue.decline()}>Ablehnen</button>
						</div>
					{:else}
						<p class="soft">Angenommen, warte auf {queue.offer.opponent.name} …</p>
					{/if}
				</div>
			{:else if queue.phase === 'matched'}
				<p class="strong" role="status">Los geht's …</p>
			{/if}
		</section>

		<section class="box mode" aria-labelledby="private-h">
			<div class="mode-head">
				<h2 id="private-h" class="h3">Mit Freunden</h2>
				<span class="chip">ohne Wertung</span>
			</div>
			<p class="soft">Lobby öffnen, Link schicken, losspielen. Dein Gegner braucht kein Konto.</p>
			{#if account.user}
				<form class="form" onsubmit={createLobby}>
					<label>
						<span>Bedenkzeit</span>
						<select class="input" bind:value={lobbyTime}>
							{#each CASUAL_TIMES as key (key)}<option value={key}>{timeLabel(key)}</option>{/each}
						</select>
					</label>
					<label>
						<span>Du spielst</span>
						<select class="input" bind:value={lobbyColor}>
							{#each COLOR_CHOICES as [value, text] (value)}<option {value}>{text}</option>{/each}
						</select>
					</label>
					<button class="btn" data-tone={game.tone} disabled={busy === 'lobby'}>Lobby erstellen</button>
					{#if formError.lobby}<p class="error" role="alert">{formError.lobby}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">Zum Erstellen brauchst du ein <a href="/account/">Konto</a>, beitreten geht auch so.</p>
			{/if}
			<form class="form code" onsubmit={(e) => joinCode(e, 'game')}>
				<label>
					<span>Einladungscode</span>
					<input class="input" bind:value={code} maxlength="8" placeholder="z. B. K7QH2M" autocomplete="off" spellcheck="false" />
				</label>
				<button class="btn small" disabled={!code.trim()}>Beitreten</button>
			</form>
		</section>

		<section class="box mode" aria-labelledby="cup-h">
			<div class="mode-head">
				<h2 id="cup-h" class="h3">Turnier</h2>
				<span class="chip">2 bis 4 Spieler</span>
			</div>
			<p class="soft">K.-o.-System mit Halbfinale, Finale und Spiel um Platz 3. Bei drei Spielern hat der Erste der Setzliste ein Freilos.</p>
			{#if me?.tournament}
				<a class="btn" data-tone="grass" href={tournamentHref(me.tournament)}>Zu deinem Turnier</a>
			{:else if account.user}
				<form class="form" onsubmit={createCup}>
					<label class="wide">
						<span>Name</span>
						<input class="input" bind:value={cupName} required minlength="2" maxlength="40" placeholder="Freitagsturnier" />
					</label>
					<label>
						<span>Bedenkzeit</span>
						<select class="input" bind:value={cupTime}>
							{#each TOURNAMENT_TIMES as key (key)}<option value={key}>{timeLabel(key)}</option>{/each}
						</select>
					</label>
					<label>
						<span>Setzliste</span>
						<select class="input" bind:value={cupSeeding}>
							<option value="rating">nach Wertung</option>
							<option value="random">ausgelost</option>
						</select>
					</label>
					<label class="check">
						<input type="checkbox" bind:checked={cupRated} />
						<span>zählt für die Elo-Wertung</span>
					</label>
					<button class="btn" data-tone={game.tone} disabled={busy === 'cup'}>Turnier erstellen</button>
					{#if formError.cup}<p class="error" role="alert">{formError.cup}</p>{/if}
				</form>
				<form class="form code" onsubmit={(e) => joinCode(e, 'cup')}>
					<label>
						<span>Turniercode</span>
						<input class="input" bind:value={cupCode} maxlength="8" autocomplete="off" spellcheck="false" />
					</label>
					<button class="btn small" disabled={!cupCode.trim()}>Ansehen</button>
				</form>
			{:else if account.ready}
				<p class="soft small">Turniere gibt es mit <a href="/account/">Konto</a>, damit Ergebnisse und Plätze dir gehören.</p>
			{/if}
		</section>
	</div>
</GameShell>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">Rangliste</h2>
				<p class="soft">Elo aus gewerteten Partien. Gleichstand: mehr Partien zuerst.</p>
			</div>
		</div>
		<div class="box ranking" use:reveal={false}>
			{#if !board}
				<span class="skeleton line"></span>
			{:else if !board.length}
				<p class="soft">Noch hat niemand eine gewertete Partie beendet. Sei die erste Zeile!</p>
			{:else}
				<table>
					<thead>
						<tr><th scope="col">#</th><th scope="col">Name</th><th scope="col">Elo</th><th scope="col">Partien</th><th scope="col" class="wide-only">S / R / N</th><th scope="col" class="wide-only">Beste</th></tr>
					</thead>
					<tbody>
						{#each board as row, i (row.name)}
							<tr class:me={row.name === account.user?.name}>
								<td class="num rank" class:top={i === 0}>{i + 1}</td>
								<td><a href={profileHref(row.name)}>{row.name}</a></td>
								<td class="num">{row.rating}</td>
								<td class="num">{row.games}</td>
								<td class="num wide-only">{row.wins} / {row.draws} / {row.losses}</td>
								<td class="num wide-only">{row.peak}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			{/if}
		</div>
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={81} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">Deine Statistik</h2>
				<p class="soft">Wertung, Bilanz, Turnierplätze und deine letzten Partien</p>
			</div>
		</div>
		{#if me}
			<ChessProfile profile={me} />
		{:else if account.ready && !account.user}
			<div class="box flat" use:reveal>
				<p>Mit einem Konto bekommst du eine Elo-Wertung, eine Bilanz und deine Partien zum Nachspielen.</p>
				<a class="btn small" href="/account/">Zum Konto</a>
			</div>
		{:else}
			<span class="skeleton line"></span>
		{/if}
	</div>
</section>

<style>
	.modes {
		display: grid;
		gap: 16px;
		width: min(100%, 760px);
	}

	.running p {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 4px 12px;
		margin: 0;
	}

	.running .btn {
		margin-block: 0 8px;
	}

	.mode {
		display: grid;
		gap: 10px;
		margin-block: 2px 8px;
	}

	.mode p {
		margin: 0;
	}

	.mode-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}

	.h3 {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.strong {
		font-weight: 800;
	}

	.small {
		font-size: 0.85rem;
	}

	.mode > .btn {
		justify-self: start;
		margin-block: 0 8px;
	}

	.form {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 8px 14px;
	}

	.form label {
		display: grid;
		gap: 4px;
		font-size: 0.85rem;
		font-weight: 800;
	}

	.form .wide {
		flex-basis: 100%;
	}

	.form .wide .input {
		width: min(100%, 360px);
	}

	.form .input {
		margin: 2px;
	}

	.form .btn {
		margin-block: 0 8px;
	}

	.form .check {
		display: flex;
		align-items: center;
		gap: 8px;
		padding-bottom: 12px;
	}

	.check input {
		width: 18px;
		height: 18px;
		accent-color: var(--emerald);
	}

	.code {
		padding-top: 10px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.code .input {
		width: 170px;
		text-transform: uppercase;
	}

	.error {
		flex-basis: 100%;
		margin: 0;
		color: var(--redstone);
		font-weight: 700;
	}

	.notice {
		font-weight: 700;
	}

	.notice a {
		margin-left: 6px;
		text-decoration: underline 2px;
	}

	.search {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 16px;
	}

	.search > div {
		flex: 1;
		min-width: 200px;
	}

	.search .btn {
		margin-block: 0 8px;
	}

	/* a square that walks around a 3 × 3 ring, like a pixel loading indicator */
	.spinner {
		position: relative;
		width: 24px;
		height: 24px;
		background:
			linear-gradient(var(--emerald) 0 0) 0 0 / 8px 8px no-repeat,
			color-mix(in srgb, var(--emerald) 25%, transparent);
		animation: walk 1.2s steps(1) infinite;
	}

	@keyframes walk {
		0% { background-position: 0 0; }
		12.5% { background-position: 8px 0; }
		25% { background-position: 16px 0; }
		37.5% { background-position: 16px 8px; }
		50% { background-position: 16px 16px; }
		62.5% { background-position: 8px 16px; }
		75% { background-position: 0 16px; }
		87.5% { background-position: 0 8px; }
	}

	.found {
		display: grid;
		gap: 10px;
	}

	.countdown {
		height: 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.countdown span {
		display: block;
		height: 100%;
		background: var(--gold);
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 6px;
	}

	.actions .btn {
		margin-block: 0 8px;
	}

	.line {
		display: block;
		height: 44px;
	}

	/* not possible right now: clearly not clickable */
	.modes .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}


	.rules ul {
		display: grid;
		gap: 10px;
		margin: 0 0 12px;
		padding-left: 1.1em;
		font-weight: 600;
	}

	.rules p {
		margin: 0;
		font-weight: 600;
	}

	.ranking table {
		width: 100%;
		border-collapse: collapse;
	}

	.ranking th {
		padding: 6px 8px;
		font-size: 0.78rem;
		font-weight: 800;
		text-align: left;
		text-transform: uppercase;
		opacity: 0.75;
	}

	.ranking td {
		padding: 8px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		font-weight: 700;
	}

	.ranking td a {
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	.ranking tr.me td {
		background: color-mix(in srgb, var(--emerald) 22%, transparent);
	}

	.rank {
		width: 3ch;
	}

	.rank.top {
		color: var(--on-tone);
		background: var(--gold);
		text-align: center;
	}

	@media (max-width: 560px) {
		.wide-only {
			display: none;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.spinner {
			animation: none;
		}
	}
</style>
