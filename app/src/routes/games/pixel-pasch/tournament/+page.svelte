<script lang="ts">
	import { texts, tr } from '$lib/i18n';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import Bracket from '$lib/games/Bracket.svelte';
	import GameShell from '$lib/games/GameShell.svelte';
	import { playHref, tournamentHref } from '$lib/games/pasch/connection.svelte';
	import Die from '$lib/games/pasch/Die.svelte';
	import { OUT_TEXT } from '$lib/games/pasch/sheet';
	import { sounds } from '$lib/games/pasch/sounds';
	import Standings from '$lib/games/pasch/Standings.svelte';
	import type { PaschMatch, TournamentView } from '$lib/games/pasch/types';
	import Podium from '$lib/games/Podium.svelte';
	import { GameSocket } from '$lib/games/socket.svelte';
	import Stat from '$lib/games/Stat.svelte';

	const game = getGame('pixel-pasch')!;

	let id = $state<string | null>(null);
	let view = $state<TournamentView | null>(null);
	let socket = $state<GameSocket | null>(null);
	let problem = $state<string | null>(null);
	let busy = $state(false);
	let actionError = $state<string | null>(null);
	let copied = $state(false);
	/** the own game that was already known, so only a new one leads to the table */
	let knownGame: string | null | undefined = undefined;

	const you = $derived(view?.you ?? null);
	const joined = $derived(you?.entrant != null);
	const byId = $derived(new Map((view?.entrants ?? []).map((e) => [e.id, e])));
	const STATUS = texts({ lobby: ['Anmeldung offen', 'Sign-up open'], running: ['Läuft', 'Running'], finished: ['Beendet', 'Finished'] });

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
			problem = tr('Hier fehlt der Code des Turniers.', 'The tournament’s code is missing here.');
			return;
		}
		const s = new GameSocket(`/api/pasch/ws/tournament/${encodeURIComponent(tid)}`);
		s.onMessage = (msg) => {
			if (msg.type !== 'tournament') return;
			update(msg as unknown as TournamentView);
		};
		s.connect();
		socket = s;
		return () => s.disconnect();
	}

	function update(next: TournamentView) {
		const mine = next.you?.game ?? null;
		// a new game of mine while I'm here: straight to the table
		if (knownGame !== undefined && mine && mine !== knownGame && next.status === 'running') {
			sounds.yourTurn();
			goto(playHref(mine));
		}
		knownGame = mine;
		view = next;
	}

	async function act(path: string, body: object = {}) {
		if (!id) return;
		busy = true;
		actionError = null;
		try {
			const res = await api<TournamentView | { ok: boolean }>(`pasch/tournaments/${encodeURIComponent(id)}/${path}`, body);
			if ('type' in res) update(res);
			if (path === 'cancel') await goto('/games/pixel-pasch/');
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

	/** what a player has in a match: their points of its game */
	function score(m: PaschMatch, entrant: number | null): string | null {
		const g = m.games.at(-1);
		if (!g || entrant === null) return null;
		const i = g.seats.indexOf(entrant);
		return i < 0 ? null : String(g.totals[i]);
	}

	const name = (entrant: number) => byId.get(entrant)?.name ?? '?';
</script>

<svelte:head>
	<title>{view ? `${view.name} · ` : ''}{tr('Pixel-Pasch-Turnier', 'Pixel-Pasch tournament')} · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell {game} eyebrow={view ? `${tr('Turnier', 'Tournament')} ${view.id} · ${STATUS[view.status]}` : tr('Pixel-Pasch-Turnier', 'Pixel-Pasch tournament')} jumps={false}>
	{#snippet status()}
		{#if view}
			<Stat label={tr('Spieler', 'Players')} value="{view.entrants.length}/{view.max}" />
			<Stat label={tr('Modus', 'Mode')} value={tr('K.-o.', 'Knockout')} />
		{/if}
	{/snippet}

	<div class="cup">
		{#if problem || (socket?.closed && !view)}
			<div class="box flat note" role="alert">
				<p class="strong">{problem ?? socket?.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-pasch/">{tr('Zur Pixel-Pasch-Übersicht', 'To the Pixel-Pasch overview')}</a>
			</div>
		{:else if socket?.closed && view}
			<div class="box flat note" role="alert">
				<p class="strong">{socket.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-pasch/">{tr('Zur Pixel-Pasch-Übersicht', 'To the Pixel-Pasch overview')}</a>
			</div>
		{:else if !view}
			<div class="loading" aria-busy="true" aria-label={tr('Wird geladen', 'Loading')}><span class="skeleton"></span></div>
		{:else}
			<header class="box head">
				<div>
					<h2 class="title">{view.name}</h2>
					<p class="soft">Host: {view.host} · {tr('1 gegen 1 im K.-o.-System · Setzliste ausgelost', '1 against 1, knockout · seeds drawn by lot')}</p>
				</div>
				{#if view.status === 'lobby'}
					<div class="invite">
						<p class="code">Code <span class="num">{view.id}</span></p>
						<button class="btn small" data-tone={game.tone} onclick={copyInvite}>{copied ? tr('Link kopiert ✓', 'Link copied ✓') : tr('Einladungslink kopieren', 'Copy invite link')}</button>
					</div>
				{/if}
			</header>

			{#if you?.game && view.status === 'running'}
				<div class="box flat yours" data-tone="gold" role="status">
					<p class="strong">{tr('Dein Spiel läuft! Jeder Zug hat 2 Minuten.', 'Your game is on! Every turn has 2 minutes.')}</p>
					<a class="btn small" data-tone="grass" href={playHref(you.game)}>{tr('Zum Tisch', 'To the table')}</a>
				</div>
			{/if}

			{#if view.status === 'lobby'}
				<section class="box entrants" aria-labelledby="entrants-h">
					<h3 id="entrants-h" class="eyebrow">{tr('Teilnehmer', 'Players')} ({view.entrants.length} {tr('von', 'of')} {view.max})</h3>
					<ol>
						{#each view.entrants as e (e.id)}
							<li>
								<span class="dot" class:on={e.online} title={e.online ? tr('Gerade hier', 'Here now') : tr('Nicht auf der Seite', 'Not on the page')}></span>
								<strong>{e.name}</strong>
								{#if e.name === view.host}<span class="chip">Host</span>{/if}
								{#if you?.host && e.name !== view.host}
									<button class="link" disabled={busy} onclick={() => act('kick', { entrant: e.id })}>{tr('Entfernen', 'Remove')}</button>
								{/if}
							</li>
						{/each}
						{#each { length: view.max - view.entrants.length }, i (i)}
							<li class="free"><span class="dot"></span><span class="soft">{tr('frei', 'free')}</span></li>
						{/each}
					</ol>
					<p class="soft small">
						{view.entrants.length === 3
							? tr(
									'Drei Spieler: Wer in der Auslosung Setzplatz 1 bekommt, hat ein Freilos und steht direkt im Finale. Der Verlierer des Halbfinales wird Dritter.',
									'Three players: whoever draws seed 1 gets a bye and goes straight to the final. The loser of the semi-final comes third.'
								)
							: view.entrants.length === 4
								? tr('Vier Spieler: zwei Halbfinals, dann Finale und Spiel um Platz 3.', 'Four players: two semi-finals, then the final and a third-place match.')
								: view.entrants.length === 2
									? tr('Zwei Spieler: direkt das Finale.', 'Two players: straight to the final.')
									: tr('Es braucht mindestens zwei Spieler.', 'It takes at least two players.')}
						{tr(
							'Jedes Match ist ein ganzes Pixel-Pasch-Spiel. Bei Punktgleichstand entscheidet ein Stechen: beide würfeln einmal alle fünf Würfel, die höhere Augensumme gewinnt.',
							'Every match is a whole Pixel-Pasch game. A tie on points is decided by a tiebreak: both roll all five dice once, the higher sum wins.'
						)}
					</p>
					<div class="actions">
						{#if you?.host}
							<button class="btn" data-tone="grass" disabled={busy || view.entrants.length < 2} onclick={() => act('start')}>{tr('Turnier starten', 'Start tournament')}</button>
							<button class="btn small" disabled={busy} onclick={() => act('cancel')}>{tr('Absagen', 'Cancel')}</button>
						{:else if joined}
							<p class="soft">{tr('Du bist dabei. Der Host startet, wenn alle da sind.', 'You’re in. The host starts when everyone is here.')}</p>
							<button class="btn small" disabled={busy} onclick={() => act('leave')}>{tr('Abmelden', 'Withdraw')}</button>
						{:else if account.user}
							<button class="btn" data-tone="grass" disabled={busy || view.entrants.length >= view.max} onclick={() => act('join')}>
								{view.entrants.length >= view.max ? tr('Turnier ist voll', 'Tournament is full') : tr('Mitspielen', 'Join')}
							</button>
						{:else}
							<a class="btn" href="/account/">{tr('Zum Mitspielen anmelden', 'Sign in to join')}</a>
						{/if}
					</div>
					{#if actionError}<p class="error" role="alert">{actionError}</p>{/if}
				</section>
			{/if}

			{#if view.status === 'finished'}
				<section class="box podium-box" aria-labelledby="podium-h">
					<h3 id="podium-h" class="eyebrow">{tr('Siegerehrung', 'Awards')}</h3>
					<Podium entrants={view.entrants}>
						{#snippet trophy(place)}<Die value={({ 1: 6, 2: 5, 3: 4 } as Record<number, number>)[place]} held={place === 1} small={place !== 1} index={place} />{/snippet}
					</Podium>
				</section>
			{/if}

			{#if view.bracket}
				<section class="box table-box" aria-labelledby="table-h">
					<h3 id="table-h" class="eyebrow">{tr('Tabelle', 'Table')}</h3>
					<Standings rows={view.standings} me={you?.entrant ?? null} finished={view.status === 'finished'} />
				</section>

				<section class="tree" aria-labelledby="bracket-h">
					<h3 id="bracket-h" class="eyebrow">{tr('Turnierbaum', 'Bracket')}</h3>
					<Bracket bracket={view.bracket} entrants={view.entrants} me={you?.entrant ?? null} {score}>
						{#snippet details(m: PaschMatch)}
							{#if m.games.length || m.playing}
								<ul class="games">
									{#each m.games as g (g.id)}
										<li>
											<span>{name(g.seats[0])} {g.totals[0]} : {g.totals[1]} {name(g.seats[1])}</span>
											{#if g.tiebreak}
												<span class="soft">{tr('Stechen', 'Tiebreak')} {g.tiebreak.map((r) => r.join(':')).join(', ')}</span>
											{/if}
											{#each g.out as reason, i (i)}
												{#if reason}<span class="soft">{name(g.seats[i])} {OUT_TEXT[reason]}</span>{/if}
											{/each}
										</li>
									{/each}
									{#if m.playing}
										<li class="now">
											<span>{tr(`${name(m.playing.seats[0])} gegen ${name(m.playing.seats[1])} läuft`, `${name(m.playing.seats[0])} against ${name(m.playing.seats[1])} on now`)}</span>
											{#if you?.entrant != null}
												<a href={playHref(m.playing.id)}>{m.playing.seats.includes(you.entrant) ? tr('Zu deinem Spiel', 'To your game') : tr('Zuschauen', 'Watch')}</a>
											{/if}
										</li>
									{/if}
								</ul>
							{/if}
						{/snippet}
					</Bracket>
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

	.small:not(.btn) {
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

	.invite .btn,
	.yours .btn,
	.actions .btn {
		margin-block: 0 8px;
	}

	.yours {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}

	.entrants {
		display: grid;
		gap: 10px;
	}

	.entrants h3,
	.podium-box h3,
	.table-box h3 {
		margin: 0 0 4px;
	}

	.entrants ol {
		display: grid;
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

	.entrants p {
		margin: 0;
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

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0 8px;
	}

	.error {
		margin: 0;
		color: var(--redstone);
		font-weight: 700;
	}

	.note {
		width: min(100%, 520px);
	}

	.note p {
		margin: 0 0 8px;
	}

	.tree h3 {
		margin: 0 0 14px;
	}

	.games {
		display: grid;
		gap: 4px;
		margin: 4px 0 0;
		padding: 0;
		list-style: none;
		font-size: 0.85rem;
		font-weight: 600;
	}

	.games li {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 2px 10px;
	}

	.games .now {
		font-weight: 800;
	}

	.games a {
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	/* not possible right now: clearly not clickable */
	.cup .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}

	.loading .skeleton {
		display: block;
		height: 320px;
	}
</style>
