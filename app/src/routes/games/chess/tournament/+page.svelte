<script lang="ts">
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import { timeLabel } from '$lib/games/chess/board';
	import BracketView from '$lib/games/chess/BracketView.svelte';
	import { playHref, tournamentHref } from '$lib/games/chess/connection.svelte';
	import Piece from '$lib/games/chess/Piece.svelte';
	import { sounds } from '$lib/games/chess/sounds';
	import type { TournamentView } from '$lib/games/chess/types';
	import GameShell from '$lib/games/GameShell.svelte';
	import Podium from '$lib/games/Podium.svelte';
	import { GameSocket } from '$lib/games/socket.svelte';
	import Stat from '$lib/games/Stat.svelte';

	const game = getGame('chess')!;

	let id = $state<string | null>(null);
	let view = $state<TournamentView | null>(null);
	let socket = $state<GameSocket | null>(null);
	let problem = $state<string | null>(null);
	let busy = $state(false);
	let actionError = $state<string | null>(null);
	let copied = $state(false);
	/** the own game that was already known, so only a new one leads to the board */
	let knownGame: string | null | undefined = undefined;

	const you = $derived(view?.you ?? null);
	const joined = $derived(you?.entrant != null);
	const STATUS = { lobby: 'Anmeldung offen', running: 'Läuft', finished: 'Beendet' };

	$effect(() => {
		if (!account.ready) return;
		void account.user;
		const tid = page.url.searchParams.get('t')?.trim().toUpperCase() ?? '';
		return untrack(() => open(tid));
	});

	function open(tid: string) {
		id = tid || null;
		view = null;
		problem = null;
		knownGame = undefined;
		if (!tid) {
			problem = 'Hier fehlt der Code des Turniers.';
			return;
		}
		const s = new GameSocket(`/api/chess/ws/tournament/${encodeURIComponent(tid)}`);
		s.onMessage = (msg) => {
			if (msg.type !== 'tournament') return;
			update(msg as unknown as TournamentView);
		};
		s.connect();
		socket = s;
		return () => s.disconnect();
	}

	function update(next: TournamentView) {
		const game = next.you?.game ?? null;
		// a new game of mine while I'm here: straight to the board
		if (knownGame !== undefined && game && game !== knownGame && next.status === 'running') {
			sounds.found();
			goto(playHref(game));
		}
		knownGame = game;
		view = next;
	}

	async function act(path: string, body: object = {}) {
		if (!id) return;
		busy = true;
		actionError = null;
		try {
			const res = await api<TournamentView | { ok: boolean }>(`chess/tournaments/${encodeURIComponent(id)}/${path}`, body);
			if ('type' in res) update(res);
			if (path === 'cancel') await goto('/games/chess/');
		} catch (err) {
			actionError = errorText(err);
		} finally {
			busy = false;
		}
	}

	async function copyInvite() {
		if (!id) return;
		try {
			await navigator.clipboard.writeText(`${location.origin}${tournamentHref(id)}`);
			copied = true;
			setTimeout(() => (copied = false), 2000);
		} catch {
			copied = false;
		}
	}
</script>

<svelte:head>
	<title>{view ? `${view.name} · ` : ''}Schachturnier · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell {game} eyebrow={view ? `Turnier ${view.id} · ${STATUS[view.status]}` : 'Schachturnier'} jumps={false}>
	{#snippet status()}
		{#if view}
			<Stat label="Bedenkzeit" value={view.time} />
			<Stat label="Spieler" value="{view.entrants.length}/{view.max}" />
			{#if view.rated}<Stat label="Elo" value="zählt" tone="gold" />{/if}
		{/if}
	{/snippet}

	<div class="cup">
		{#if problem || (socket?.closed && !view)}
			<div class="box flat note" role="alert">
				<p class="strong">{problem ?? socket?.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/chess/">Zur Schach-Übersicht</a>
			</div>
		{:else if socket?.closed && view}
			<div class="box flat note" role="alert">
				<p class="strong">{socket.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/chess/">Zur Schach-Übersicht</a>
			</div>
		{:else if !view}
			<div class="loading" aria-busy="true" aria-label="Wird geladen"><span class="skeleton"></span></div>
		{:else}
			<header class="box head">
				<div>
					<h2 class="title">{view.name}</h2>
					<p class="soft">
						Host: {view.host} · {timeLabel(view.time)} · Setzliste {view.seeding === 'rating' ? 'nach Wertung' : 'ausgelost'} ·
						{view.rated ? 'zählt für die Elo-Wertung' : 'ohne Elo-Wertung'}
					</p>
				</div>
				{#if view.status === 'lobby'}
					<div class="invite">
						<p class="code">Code <span class="num">{view.id}</span></p>
						<button class="btn small" data-tone={game.tone} onclick={copyInvite}>{copied ? 'Link kopiert ✓' : 'Einladungslink kopieren'}</button>
					</div>
				{/if}
			</header>

			{#if you?.game && view.status === 'running'}
				<div class="box flat yours" data-tone="gold" role="status">
					<p class="strong">Deine Partie läuft!</p>
					<a class="btn small" data-tone="grass" href={playHref(you.game)}>Zur Partie</a>
				</div>
			{/if}

			{#if view.status === 'lobby'}
				<section class="box entrants" aria-labelledby="entrants-h">
					<h3 id="entrants-h" class="eyebrow">Teilnehmer ({view.entrants.length} von {view.max})</h3>
					<ol>
						{#each view.entrants as e (e.id)}
							<li>
								<span class="dot" class:on={e.online} title={e.online ? 'Gerade hier' : 'Nicht auf der Seite'}></span>
								<strong>{e.name}</strong>
								<span class="soft num">{e.rating}</span>
								{#if e.name === view.host}<span class="chip">Host</span>{/if}
								{#if you?.host && e.name !== view.host}
									<button class="link" disabled={busy} onclick={() => act('kick', { entrant: e.id })}>Entfernen</button>
								{/if}
							</li>
						{/each}
						{#each { length: view.max - view.entrants.length }, i (i)}
							<li class="free"><span class="dot"></span><span class="soft">frei</span></li>
						{/each}
					</ol>
					<p class="soft small">
						{view.entrants.length === 3
							? 'Bei drei Spielern hat der Erste der Setzliste ein Freilos und steht direkt im Finale.'
							: view.entrants.length === 4
								? 'Vier Spieler: zwei Halbfinals, dann Finale und Spiel um Platz 3.'
								: view.entrants.length === 2
									? 'Zwei Spieler: direkt das Finale.'
									: 'Es braucht mindestens zwei Spieler.'}
						Endet eine Partie remis, entscheidet eine Armageddon-Partie.
					</p>
					<div class="actions">
						{#if you?.host}
							<button class="btn" data-tone="grass" disabled={busy || view.entrants.length < 2} onclick={() => act('start')}>Turnier starten</button>
							<button class="btn small" disabled={busy} onclick={() => act('cancel')}>Absagen</button>
						{:else if joined}
							<p class="soft">Du bist dabei. Der Host startet, wenn alle da sind.</p>
							<button class="btn small" disabled={busy} onclick={() => act('leave')}>Abmelden</button>
						{:else if account.user}
							<button class="btn" data-tone="grass" disabled={busy || view.entrants.length >= view.max} onclick={() => act('join')}>
								{view.entrants.length >= view.max ? 'Turnier ist voll' : 'Mitspielen'}
							</button>
						{:else}
							<a class="btn" href="/account/">Zum Mitspielen anmelden</a>
						{/if}
					</div>
					{#if actionError}<p class="error" role="alert">{actionError}</p>{/if}
				</section>
			{/if}

			{#if view.status === 'finished'}
				<section class="box podium-box" aria-labelledby="podium-h">
					<h3 id="podium-h" class="eyebrow">Siegerehrung</h3>
					<Podium entrants={view.entrants}>
						{#snippet trophy(place)}<Piece piece={({ 1: 'K', 2: 'Q', 3: 'R' } as Record<number, string>)[place]} />{/snippet}
					</Podium>
				</section>
			{/if}

			{#if view.bracket}
				<section class="tree" aria-labelledby="bracket-h">
					<h3 id="bracket-h" class="eyebrow">Turnierbaum</h3>
					<BracketView bracket={view.bracket} entrants={view.entrants} me={you?.entrant ?? null} />
				</section>
			{/if}
		{/if}
	</div>
</GameShell>

<style>
	.cup {
		display: grid;
		gap: 16px;
		width: min(100%, 900px);
	}

	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 12px 20px;
	}

	.head p {
		margin: 4px 0 0;
		font-weight: 600;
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

	.invite {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 14px;
	}

	.code {
		margin: 0;
		font-weight: 800;
		text-transform: uppercase;
	}

	.code .num {
		margin-left: 6px;
		padding: 6px 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
	}

	.invite .btn {
		margin-block: 0 8px;
	}

	.yours {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}

	.yours .btn {
		margin-block: 0 8px;
	}

	.entrants {
		display: grid;
		gap: 10px;
	}

	.entrants h3,
	.podium-box h3 {
		margin: 0 0 4px;
	}

	.entrants ol {
		display: grid;
		gap: 0;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.entrants li {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px;
		padding: 8px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		font-weight: 600;
	}

	.entrants li:first-child {
		border-top: 0;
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

	.entrants p {
		margin: 0;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 8px;
	}

	.actions .btn {
		margin-block: 0 8px;
	}

	.error {
		margin: 0;
		color: var(--redstone);
		font-weight: 700;
	}

	.note {
		width: min(100%, 520px);
	}

	.tree h3 {
		margin: 0 0 14px;
	}

	/* not possible right now: clearly not clickable */
	.cup .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}


	.note p {
		margin: 0 0 8px;
	}

	.loading .skeleton {
		display: block;
		height: 320px;
	}
</style>
