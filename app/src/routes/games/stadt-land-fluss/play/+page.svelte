<script lang="ts">
	import { tr } from '$lib/i18n';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import ConfirmButton from '$lib/games/quiz/ConfirmButton.svelte';
	import Results from '$lib/games/quiz/Results.svelte';
	import CategoryEditor from '$lib/games/slf/CategoryEditor.svelte';
	import { playHref, slfSeats, SlfConnection } from '$lib/games/slf/connection.svelte';
	import PlayerStrip from '$lib/games/slf/PlayerStrip.svelte';
	import RoundPlay from '$lib/games/slf/RoundPlay.svelte';
	import RoundResults from '$lib/games/slf/RoundResults.svelte';
	import { clock, leftEarly, OUT_LABELS, phaseLine, placedResults } from '$lib/games/slf/rules';
	import RulesEditor from '$lib/games/slf/RulesEditor.svelte';
	import RulesSummary from '$lib/games/slf/RulesSummary.svelte';
	import { isMuted, setMuted, sounds } from '$lib/games/slf/sounds';
	import type { GameView, LobbyInfo, LobbyView, Settings, Template } from '$lib/games/slf/types';
	import Voting from '$lib/games/slf/Voting.svelte';
	import Stat from '$lib/games/Stat.svelte';
	import Switch from '$lib/games/Switch.svelte';

	const game = getGame('stadt-land-fluss')!;
	const OVERVIEW = '/games/stadt-land-fluss/';
	const NAME_KEY = 'slf:name';

	let id = $state<string | null>(null);
	let conn = $state<SlfConnection | null>(null);
	/** what an invitation shows to someone without a seat */
	let info = $state<LobbyInfo | null>(null);
	let problem = $state<string | null>(null);
	let name = $state('');
	let joining = $state(false);
	let joinError = $state<string | null>(null);
	let now = $state(0);
	let muted = $state(false);
	let copied = $state(false);
	let templates = $state<Template[]>([]);
	/** which half of the host's setup is open */
	let tab = $state<'categories' | 'rules'>('categories');
	let ticked = 0;

	const view = $derived(conn?.game ?? null);
	const lobby = $derived(conn?.lobby ?? null);
	const since = $derived(now && conn ? Math.max(0, now - conn.at) : 0);
	const left = $derived(view?.left != null ? Math.max(0, view.left - since) : 0);
	const live = $derived(conn?.status === 'open');
	const mine = $derived(view ? view.players[view.you] : null);
	const inGame = $derived(!!view && view.phase !== 'end' && !mine?.out);

	$effect(() => {
		if (!account.ready) return;
		const gid = page.url.searchParams.get('game')?.trim().toUpperCase() ?? '';
		return untrack(() => open(gid));
	});

	$effect(() => {
		api<{ templates: Template[] }>('slf/templates')
			.then((res) => (templates = res.templates))
			.catch(() => (templates = []));
	});

	function open(gid: string) {
		muted = isMuted();
		id = gid || null;
		conn = null;
		info = null;
		problem = null;
		if (!gid) {
			problem = tr('Hier fehlt der Code des Spiels.', 'The game’s code is missing here.');
			return;
		}
		try {
			name = localStorage.getItem(NAME_KEY) ?? '';
		} catch {
			name = '';
		}
		const token = slfSeats.get(gid);
		if (token || account.user) connect(gid, token);
		else loadInfo(gid);
		return () => conn?.disconnect();
	}

	function connect(gid: string, token: string | null) {
		const connection = new SlfConnection(gid, token);
		connection.onGame = onGame;
		connection.connect();
		conn = connection;
	}

	async function loadInfo(gid: string) {
		try {
			info = await api<LobbyInfo>(`slf/lobbies/${encodeURIComponent(gid)}`);
		} catch (err) {
			problem = errorText(err);
		}
	}

	// not seated here: maybe an open invitation; closed for good: the seat is void
	$effect(() => {
		const c = conn;
		if (!c?.closed || !id) return;
		if (c.gone) slfSeats.keep(id, null);
		else if (!c.game && !c.lobby && !c.seated) {
			const gid = id;
			untrack(() => loadInfo(gid));
		}
	});

	// the clocks tick in the browser between two states of the server
	$effect(() => {
		if (!view || view.phase === 'end') return;
		now = performance.now();
		const timer = setInterval(() => (now = performance.now()), 250);
		return () => clearInterval(timer);
	});

	// the last ten seconds of a round are heard
	$effect(() => {
		if (view?.phase !== 'play') return;
		const s = Math.ceil(left / 1000);
		if (s > 0 && s <= 10 && s !== ticked) {
			ticked = s;
			sounds.tick();
		}
	});

	function onGame(next: GameView, previous: GameView | null) {
		if (!previous) return;
		if (next.phase === 'play' && (previous.phase !== 'play' || previous.round !== next.round)) sounds.letter();
		if (next.stoppedBy !== null && previous.stoppedBy === null && next.phase === 'play') sounds.stop();
		if (next.phase === 'voting' && previous.phase !== 'voting') sounds.voting();
		if (next.phase === 'results' && previous.phase !== 'results') sounds.results();
		if (next.phase === 'end' && previous.phase !== 'end') {
			if (next.results?.find((r) => r.seat === next.you)?.place === 1) sounds.win();
			else sounds.end();
		}
	}

	async function join(event: SubmitEvent) {
		event.preventDefault();
		if (!id) return;
		joining = true;
		joinError = null;
		try {
			const seat = await api<{ token: string }>(`slf/lobbies/${encodeURIComponent(id)}/join`, { name: account.user ? null : name });
			slfSeats.keep(id, seat.token);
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

	const change = (settings: Partial<Settings>) => send('settings', { settings });

	async function leave() {
		send('leave');
		if (id) slfSeats.keep(id, null);
		await goto(OVERVIEW);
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

	function headline(v: GameView): string {
		if (v.reason === 'alone') return tr('Alle anderen sind weg, das Spiel endet hier.', 'Everyone else is gone, the game ends here.');
		return tr(`Nach ${v.played} Runden`, `After ${v.played} rounds`);
	}
</script>

<svelte:head>
	<title>{view?.phase === 'play' ? `${view.letter} · ` : ''}Stadt, Land, Fluss · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell {game} eyebrow={view ? phaseLine(view) : lobby ? `Lobby ${lobby.id}` : tr('Wörter mit Freunden', 'Words with friends')} jumps={false}>
	{#snippet status()}
		<!-- while a round runs, letter and time stand next to the fields -->
		{#if view && view.phase !== 'end' && view.phase !== 'play'}
			<Stat label={tr('Runde', 'Round')} value="{view.round}/{view.rounds}" />
			<Stat label={tr('Buchstabe', 'Letter')} value={view.letter} tone="gold" />
			<Stat label={tr('Zeit', 'Time')} value={clock(left)} />
		{/if}
		<MediaToggle kind="sound" on={!muted} onclick={toggleSound} />
	{/snippet}

	<div class="play">
		{#if problem}
			<div class="box flat note" role="alert">
				<p class="strong">{problem}</p>
				<a class="btn small" data-tone={game.tone} href={OVERVIEW}>{tr('Zur Übersicht', 'To the overview')}</a>
			</div>
		{:else if info && !view && !lobby}
			{@render invitation(info)}
		{:else if conn?.closed && !info}
			<div class="box flat note" role="alert">
				<p class="strong">{conn.closed}</p>
				<a class="btn small" data-tone={game.tone} href={OVERVIEW}>{tr('Zur Übersicht', 'To the overview')}</a>
			</div>
		{:else if lobby}
			{@render waitingRoom(lobby)}
		{:else if view}
			{@render arena(view)}
		{:else}
			<div class="loading" aria-busy="true" aria-label={tr('Verbinde', 'Connecting')}><span class="skeleton"></span><span class="skeleton"></span></div>
		{/if}
	</div>
</GameShell>

{#snippet invitation(invite: LobbyInfo)}
	<section class="box panel narrow">
		{#if invite.status === 'open'}
			<p class="eyebrow">{tr('Einladung', 'Invitation')}</p>
			<h2 class="title">{tr(`${invite.host} lädt dich ein`, `${invite.host} invites you`)}</h2>
			<p class="soft">{tr('Dabei:', 'In the lobby:')} {invite.players?.join(', ')} · {invite.players?.length} {tr('von', 'of')} {invite.max}</p>
			<p class="soft">{tr('Kategorien:', 'Categories:')} {invite.categories?.join(' · ')}</p>
			<form class="join" onsubmit={join}>
				{#if account.user}
					<p class="soft small">{tr('Du spielst als', 'You play as')} <strong>{account.user.name}</strong>.</p>
				{:else}
					<label>
						<span>{tr('Dein Name', 'Your name')}</span>
						<input class="input" bind:value={name} required minlength="2" maxlength="16" autocomplete="nickname" />
					</label>
				{/if}
				<button class="btn" data-tone="grass" disabled={joining}>{tr('Mitspielen', 'Join')}</button>
				{#if joinError}<p class="error" role="alert">{joinError}</p>{/if}
			</form>
		{:else if invite.status === 'full'}
			<h2 class="title">{tr('Die Lobby ist voll', 'The lobby is full')}</h2>
			<p class="soft">{tr(`Bei ${invite.host} sind schon ${invite.max} Spieler.`, `${invite.host}’s lobby already has ${invite.max} players.`)}</p>
		{:else}
			<h2 class="title">{tr('Das Spiel läuft schon', 'The game is already on')}</h2>
			<p class="soft">{tr('Mitspielen geht ab der nächsten Lobby. Frag nach der nächsten Runde.', 'You can join from the next lobby. Ask about the next round.')}</p>
		{/if}
		<a class="btn small" href={OVERVIEW}>{tr('Zur Übersicht', 'To the overview')}</a>
	</section>
{/snippet}

{#snippet waitingRoom(l: LobbyView)}
	{@const host = l.players[l.you]?.host ?? false}
	{@const me = l.players[l.you]}
	<div class="lobby">
		<section class="box panel">
			<p class="eyebrow">{tr(`Lobby · ${l.min} bis ${l.max} Spieler`, `Lobby · ${l.min} to ${l.max} players`)}</p>
			<h2 class="title">{host ? tr('Deine Runde', 'Your game') : tr(`Bei ${l.players.find((p) => p.host)?.name}`, `At ${l.players.find((p) => p.host)?.name}’s`)}</h2>
			<div class="invite">
				<p class="code">Code <span class="num">{l.id}</span></p>
				<button class="btn small" data-tone={game.tone} onclick={copyInvite}>{copied ? tr('Link kopiert ✓', 'Link copied ✓') : tr('Einladungslink kopieren', 'Copy invite link')}</button>
			</div>
			{#if host}
				<Switch
					checked={l.public}
					label={tr('In der Liste offener Lobbys zeigen', 'Show in the list of open lobbies')}
					on={tr('Sichtbar', 'Visible')}
					off={tr('Privat', 'Private')}
					onchange={(on) => send('public', { public: on })}
				/>
			{/if}
			<ul class="seats">
				{#each l.players as p, i (p.name)}
					<li>
						<span class="dot" class:on={p.connected} title={p.connected ? tr('Verbunden', 'Connected') : tr('Nicht verbunden', 'Not connected')}></span>
						<strong>{p.name}</strong>
						{#if p.host}<span class="soft">Host</span>{:else if p.guest}<span class="soft">{tr('Gast', 'Guest')}</span>{/if}
						{#if i === l.you}<span class="soft">{tr('(du)', '(you)')}</span>{/if}
						{#if !p.host}<span class="chip" class:ready={p.ready}>{p.ready ? tr('Bereit', 'Ready') : tr('Noch nicht bereit', 'Not ready yet')}</span>{/if}
						{#if host && !p.host}<button class="link" onclick={() => send('kick', { name: p.name })}>{tr('Entfernen', 'Remove')}</button>{/if}
					</li>
				{/each}
				{#if l.players.length < l.min}
					<li class="free"><span class="dot"></span><span class="soft">{tr('Es fehlt noch mindestens ein Spieler.', 'At least one more player is missing.')}</span></li>
				{/if}
			</ul>
			<div class="actions">
				{#if host}
					<button class="btn" data-tone="grass" disabled={!l.startable} onclick={() => send('start')}>{tr('Spiel starten', 'Start game')}</button>
					<ConfirmButton label={tr('Lobby schließen', 'Close lobby')} confirm={tr('Wirklich schließen?', 'Really close?')} onconfirm={() => send('close')} />
				{:else}
					<button class="btn" data-tone={me.ready ? 'gold' : 'grass'} onclick={() => send('ready', { ready: !me.ready })}>{me.ready ? tr('Doch nicht bereit', 'Not ready after all') : tr('Bereit', 'Ready')}</button>
					<button class="btn small" onclick={leave}>{tr('Lobby verlassen', 'Leave lobby')}</button>
				{/if}
			</div>
			<p class="message" role="status">
				{#if conn?.status === 'reconnecting'}{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}{:else if conn?.error}{conn.error}{:else if host && l.players.length >= l.min && !l.startable}{tr(
						'Sobald alle bereit sind, kannst du starten.',
						'As soon as everyone is ready, you can start.'
					)}{:else if !host && me.ready}{tr('Warte auf den Start …', 'Waiting for the start …')}{:else if !host}{tr('Schau dir die Regeln an und sag Bescheid, wenn du bereit bist.', 'Check the rules and say when you’re ready.')}{/if}
			</p>
		</section>

		<section class="box panel setup" aria-label={tr('Regeln des Spiels', 'Rules of the game')}>
			<RulesSummary settings={l.settings} players={l.players.length} />
			{#if host}
				<div class="tabs" role="tablist" aria-label={tr('Einstellungen', 'Settings')}>
					<button type="button" role="tab" class="tab" aria-selected={tab === 'categories'} onclick={() => (tab = 'categories')}>{tr('Kategorien', 'Categories')} <span class="num">{l.settings.categories.length}</span></button>
					<button type="button" role="tab" class="tab" aria-selected={tab === 'rules'} onclick={() => (tab = 'rules')}>{tr('Regeln', 'Rules')}</button>
				</div>
				{#if tab === 'categories'}
					<CategoryEditor settings={l.settings} {templates} onchange={(categories, template) => change({ categories, template })} />
				{:else}
					<RulesEditor settings={l.settings} players={l.players.length} onchange={change} />
				{/if}
			{:else}
				<div>
					<h3 class="eyebrow">{tr(`${l.settings.categories.length} Kategorien`, `${l.settings.categories.length} categories`)}</h3>
					<ol class="categories">
						{#each l.settings.categories as category, i (i)}<li>{category}</li>{/each}
					</ol>
				</div>
			{/if}
		</section>
	</div>
{/snippet}

{#snippet arena(v: GameView)}
	<div class="arena">
		{#if conn?.status === 'reconnecting'}<p class="box flat warn" role="status">{tr('Verbindung weg, verbinde neu … Dein Platz und deine Antworten bleiben.', 'Connection lost, reconnecting … Your seat and your answers stay.')}</p>{/if}
		{#if conn?.error}<p class="box flat warn" role="alert">{conn.error}</p>{/if}

		{#if v.phase === 'end'}
			{@render ending(v)}
		{:else}
			{#if mine?.out}
				<p class="box flat warn">{tr(`Du bist nicht mehr im Spiel (${OUT_LABELS[mine.out]}).`, `You’re no longer in the game (${OUT_LABELS[mine.out]}).`)}</p>
			{/if}
			<PlayerStrip view={v} />
			{#if v.phase === 'play'}
				{#key v.round}
					{#if inGame}<RoundPlay view={v} {left} connected={live} {send} />{/if}
				{/key}
			{:else if v.phase === 'voting'}
				<Voting view={v} {send} />
			{:else if v.last}
				<RoundResults view={v} last={v.last} {left} onnext={inGame ? () => send('continue', { round: v.round }) : undefined} />
			{/if}
			{#if inGame}{@render controls(v)}{/if}
		{/if}
	</div>
{/snippet}

{#snippet controls(v: GameView)}
	{@const others = v.players.filter((p) => p.seat !== v.you && p.out !== 'left' && p.out !== 'removed')}
	<div class="controls">
		<ConfirmButton label={tr('Spiel verlassen', 'Leave game')} confirm={tr('Wirklich verlassen?', 'Really leave?')} onconfirm={leave} />
		{#if v.host === v.you && others.length}
			<details class="host-tools">
				<summary>{tr('Host: Spieler herausnehmen', 'Host: remove players')}</summary>
				<ul>
					{#each others as p (p.seat)}
						<li>
							<span class="dot" class:on={p.connected}></span>
							{p.name}
							<ConfirmButton label={tr('Herausnehmen', 'Remove')} confirm={tr('Wirklich?', 'Really?')} onconfirm={() => send('remove', { seat: p.seat })} />
						</li>
					{/each}
				</ul>
			</details>
		{/if}
	</div>
{/snippet}

{#snippet ending(v: GameView)}
	{@const rows = v.results ?? []}
	{@const gone = leftEarly(rows)}
	<div class="ending">
		<p class="soft headline">{headline(v)}</p>
		{#if v.played}
			<Results results={placedResults(rows)} you={String(v.you)} labels={v.letters.slice(0, v.played)}>
				{#snippet actions()}{@render ways(v)}{/snippet}
			</Results>
		{:else}
			<section class="box panel narrow">
				<h2 class="title">{tr('Keine Runde gewertet', 'No round scored')}</h2>
				<p class="soft">{tr('Das Spiel endete, bevor eine Runde fertig war. Niemand gewinnt.', 'The game ended before a round was finished. Nobody wins.')}</p>
				<div class="actions">{@render ways(v)}</div>
			</section>
		{/if}
		{#if gone.length}
			<p class="soft small">
				{tr('Nicht bis zum Ende dabei:', 'Not there until the end:')}
				{gone.map((r) => `${r.name} (${r.score})`).join(', ')}
			</p>
		{/if}
	</div>
{/snippet}

{#snippet ways(v: GameView)}
	{#if v.host === v.you}
		<button class="btn" data-tone="grass" onclick={() => send('rematch')}>{tr('Nochmal spielen', 'Play again')}</button>
	{:else}
		<span class="chip waiting">{tr(`Nochmal spielen startet ${v.players[v.host]?.name}`, `${v.players[v.host]?.name} starts the next game`)}</span>
	{/if}
	<a class="btn small" href={OVERVIEW}>{tr('Zur Übersicht', 'To the overview')}</a>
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
		align-content: start;
		gap: 12px;
		min-width: 0;
	}

	.panel.narrow {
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

	.join label {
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

	/* the lobby: seats on the left, the rules on the right (below on phones) */
	.lobby {
		display: grid;
		gap: 16px 24px;
		width: 100%;
	}

	@media (min-width: 900px) {
		.lobby {
			grid-template-columns: minmax(0, 420px) minmax(0, 1fr);
			align-items: start;
		}
	}

	.invite {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 16px;
	}

	.invite .btn {
		margin-block: 0 8px;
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
	}

	.seats {
		display: grid;
		gap: 0;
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
		flex: none;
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

	.tabs {
		display: flex;
		gap: 0;
		border-bottom: 3px solid var(--line);
	}

	.tab {
		display: inline-flex;
		align-items: center;
		gap: 8px;
		padding: 8px 14px;
		border: 0;
		background: none;
		color: var(--ink-soft);
		font: inherit;
		font-weight: 800;
		cursor: pointer;
	}

	.tab[aria-selected='true'] {
		background: var(--gold);
		color: var(--on-tone);
	}

	.tab:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.categories {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
		gap: 2px 18px;
		margin: 6px 0 0;
		padding-left: 1.6em;
		font-weight: 700;
	}

	.setup h3 {
		margin: 0;
	}

	/* ----- the game: full width for scanning, one column on phones ----- */
	.arena {
		display: grid;
		gap: 16px;
		width: 100%;
		min-width: 0;
	}

	.warn {
		margin: 2px;
		color: var(--redstone);
		font-weight: 800;
	}

	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		gap: 8px 18px;
	}

	.controls :global(.btn) {
		margin-block: 0 8px;
	}

	.host-tools {
		font-weight: 600;
	}

	.host-tools summary {
		padding-block: 6px;
		font-weight: 800;
		cursor: pointer;
	}

	.host-tools ul {
		display: grid;
		gap: 6px;
		margin: 6px 0 0;
		padding: 0;
		list-style: none;
	}

	.host-tools li {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.ending {
		display: grid;
		justify-items: center;
		gap: 10px;
	}

	.ending > p {
		margin: 0;
	}

	.headline {
		font-weight: 700;
	}

	.waiting {
		padding: 6px 12px;
		font-weight: 700;
	}

	/* not possible right now: clearly not clickable */
	.play .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}

	.loading {
		display: grid;
		gap: 12px;
		width: min(100%, 900px);
	}

	.loading .skeleton {
		display: block;
		height: 160px;
	}
</style>
