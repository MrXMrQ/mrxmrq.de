<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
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
	import LetterEditor from '$lib/games/slf/LetterEditor.svelte';
	import PlayerStrip from '$lib/games/slf/PlayerStrip.svelte';
	import RoundPlay from '$lib/games/slf/RoundPlay.svelte';
	import RoundResults from '$lib/games/slf/RoundResults.svelte';
	import { categoriesMissing, categoryNames, clock, leftEarly, OUT_LABELS, phaseLine, placedResults } from '$lib/games/slf/rules';
	import RulesEditor from '$lib/games/slf/RulesEditor.svelte';
	import RulesSummary from '$lib/games/slf/RulesSummary.svelte';
	import { isMuted, setMuted, sounds } from '$lib/games/slf/sounds';
	import type { GameView, LobbyInfo, LobbyView, Settings, Template } from '$lib/games/slf/types';
	import Voting from '$lib/games/slf/Voting.svelte';
	import Stat from '$lib/games/Stat.svelte';
	import Switch from '$lib/games/Switch.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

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
	/** which part of the host's setup is open */
	let tab = $state<'categories' | 'rules' | 'letters'>('categories');
	let ticked = 0;

	/** names from the templates in this reader's language; the rest as the host wrote it */
	const local = (names: string[]) => categoryNames(names, templates, i18n.lang);
	const view = $derived.by(() => {
		const game = conn?.game;
		return game ? { ...game, categories: local(game.categories) } : null;
	});
	const lobby = $derived.by(() => {
		const room = conn?.lobby;
		return room ? { ...room, settings: { ...room.settings, categories: local(room.settings.categories) } } : null;
	});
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
		{#if view && view.phase !== 'end' && view.phase !== 'play' && view.phase !== 'roll'}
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
			{#if invite.categories?.length}<p class="soft">{tr('Kategorien:', 'Categories:')} {local(invite.categories).join(' · ')}</p>{/if}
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
		<section class="box panel room">
			<div>
				<p class="eyebrow">Lobby</p>
				<h2 class="title">{host ? tr('Deine Runde', 'Your game') : tr(`Bei ${l.players.find((p) => p.host)?.name}`, `At ${l.players.find((p) => p.host)?.name}’s`)}</h2>
			</div>

			<div class="invite">
				<span class="code"><span class="label">Code</span> <span class="num">{l.id}</span></span>
				<button class="btn small" data-tone={game.tone} onclick={copyInvite}>{copied ? tr('Kopiert ✓', 'Copied ✓') : tr('Link kopieren', 'Copy link')}</button>
			</div>

			<div class="seats-head">
				<h3 class="label">{tr('Spieler', 'Players')}</h3>
				<span class="label">{tr(`${l.players.length} von ${l.max}`, `${l.players.length} of ${l.max}`)}</span>
			</div>
			<ul class="seats">
				{#each l.players as p, i (p.name)}
					<li>
						<span class="dot" class:on={p.connected} title={p.connected ? tr('Verbunden', 'Connected') : tr('Nicht verbunden', 'Not connected')}></span>
						<span class="who">
							<strong>{p.name}</strong>
							<span class="soft small">{[p.host ? 'Host' : p.guest ? tr('Gast', 'Guest') : null, i === l.you ? tr('du', 'you') : null].filter(Boolean).join(' · ')}</span>
						</span>
						{#if !p.host}<span class="chip" class:ready={p.ready}>{p.ready ? tr('Bereit', 'Ready') : tr('Wartet', 'Waiting')}</span>{/if}
						{#if host && !p.host}<button class="remove" aria-label={tr(`${p.name} entfernen`, `Remove ${p.name}`)} title={tr('Entfernen', 'Remove')} onclick={() => send('kick', { name: p.name })}><PixelIcon name="cross" size={16} /></button>{/if}
					</li>
				{/each}
				{#if l.players.length < l.min}
					<li class="free"><span class="dot"></span><span class="soft">{tr('Es fehlt noch mindestens ein Spieler.', 'At least one more player is missing.')}</span></li>
				{/if}
			</ul>

			{#if host}
				<Switch
					checked={l.public}
					label={tr('In der Liste offener Lobbys zeigen', 'Show in the list of open lobbies')}
					on={tr('Sichtbar', 'Visible')}
					off={tr('Privat', 'Private')}
					onchange={(on) => send('public', { public: on })}
				/>
			{/if}

			{#snippet note()}
				{@const missing = categoriesMissing(l.settings.categories)}
				{#if conn?.status === 'reconnecting'}{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}{:else if conn?.error}{conn.error}{:else if host && missing}{tr(
						`Noch ${missing} ${missing === 1 ? 'Kategorie' : 'Kategorien'} bis zum Start.`,
						`${missing} more ${missing === 1 ? 'category' : 'categories'} until you can start.`
					)}{:else if host && l.players.length >= l.min && !l.startable}{tr(
						'Sobald alle bereit sind, kannst du starten.',
						'As soon as everyone is ready, you can start.'
					)}{:else if !host && me.ready}{tr('Warte auf den Start …', 'Waiting for the start …')}{:else if !host}{tr('Schau dir die Regeln an und sag Bescheid, wenn du bereit bist.', 'Check the rules and say when you’re ready.')}{/if}
			{/snippet}
			<p class="message" role="status">{@render note()}</p>

			<div class="actions">
				{#if host}
					<button class="btn main" data-tone="grass" disabled={!l.startable} onclick={() => send('start')}>{tr('Spiel starten', 'Start game')}</button>
					<ConfirmButton label={tr('Lobby schließen', 'Close lobby')} confirm={tr('Wirklich schließen?', 'Really close?')} onconfirm={() => send('close')} />
				{:else}
					<button class="btn main" data-tone={me.ready ? 'gold' : 'grass'} onclick={() => send('ready', { ready: !me.ready })}>{me.ready ? tr('Doch nicht bereit', 'Not ready after all') : tr('Bereit', 'Ready')}</button>
					<button class="btn small" onclick={leave}>{tr('Lobby verlassen', 'Leave lobby')}</button>
				{/if}
			</div>
		</section>

		<section class="box panel setup" aria-label={tr('Regeln des Spiels', 'Rules of the game')}>
			<RulesSummary settings={l.settings} players={l.players.length} facts={!host} />
			{#if host}
				<div class="tabs" role="tablist" aria-label={tr('Einstellungen', 'Settings')}>
					<button type="button" role="tab" class="tab" aria-selected={tab === 'categories'} onclick={() => (tab = 'categories')}>{tr('Kategorien', 'Categories')}</button>
					<button type="button" role="tab" class="tab" aria-selected={tab === 'rules'} onclick={() => (tab = 'rules')}>{tr('Regeln', 'Rules')}</button>
					<button type="button" role="tab" class="tab" aria-selected={tab === 'letters'} onclick={() => (tab = 'letters')}>{tr('Buchstaben', 'Letters')}</button>
				</div>
				{#if tab === 'categories'}
					<CategoryEditor settings={l.settings} {templates} onchange={(categories, template) => change({ categories, template })} />
				{:else if tab === 'rules'}
					<RulesEditor settings={l.settings} players={l.players.length} onchange={change} />
				{:else}
					<LetterEditor settings={l.settings} onchange={change} />
				{/if}
			{:else}
				<div>
					<h3 class="label">{tr(`${l.settings.categories.length} Kategorien`, `${l.settings.categories.length} categories`)}</h3>
					{#if l.settings.categories.length}
						<ol class="categories">
							{#each l.settings.categories as category, i (i)}<li>{category}</li>{/each}
						</ol>
					{:else}
						<p class="soft">{tr('Der Host stellt die Kategorien gerade zusammen.', 'The host is putting the categories together.')}</p>
					{/if}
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
			{#if v.phase === 'roll' || v.phase === 'play'}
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

	.small:not(.btn) {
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

	/* the room stays beside a long list of categories */
	@media (min-width: 900px) {
		.room {
			position: sticky;
			top: calc(var(--header-h) + 12px);
		}
	}

	.room .eyebrow {
		margin-bottom: 8px;
		opacity: 0.75;
	}

	.label {
		margin: 0;
		color: var(--ink-soft);
		font-family: var(--font-body);
		font-size: 0.75rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
	}

	.invite {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px 12px;
		padding: 8px 8px 8px 12px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.invite .btn {
		margin-block: 0 8px;
	}

	.code {
		display: inline-flex;
		align-items: baseline;
		gap: 10px;
	}

	.code .label {
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.code .num {
		font-size: var(--pix-3);
		line-height: 28px;
	}

	.seats-head {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		margin-bottom: -8px;
	}

	.seats {
		display: grid;
		gap: 0;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.seats li {
		display: grid;
		grid-template-columns: auto minmax(0, 1fr) auto auto;
		align-items: center;
		gap: 10px;
		min-height: 44px;
		padding: 4px 0;
		border-bottom: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
		font-weight: 600;
	}

	.who {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0 8px;
		min-width: 0;
		overflow-wrap: anywhere;
	}

	.seats .free {
		grid-template-columns: auto minmax(0, 1fr);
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

	.remove {
		display: grid;
		place-items: center;
		width: 30px;
		height: 30px;
		padding: 0;
		border: 0;
		background: none;
		color: var(--redstone);
		cursor: pointer;
		transition: translate var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.remove:hover {
			translate: 0 -2px;
		}
	}

	.remove:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 8px;
	}

	.room .actions :global(.btn) {
		margin-block: 0 8px;
	}

	.actions .main {
		flex: 1 1 200px;
	}

	.message {
		font-size: 0.9rem;
		font-weight: 700;
	}

	.message:empty {
		display: none;
	}

	.tabs {
		display: flex;
		margin-top: 4px;
		border-bottom: 3px solid var(--line);
	}

	.tab {
		flex: 1 1 auto;
		padding: 8px 10px;
		border: 0;
		background: none;
		color: var(--ink-soft);
		font: inherit;
		font-weight: 800;
		cursor: pointer;
		transition: background var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.tab:not([aria-selected='true']):hover {
			background: var(--paper-2);
		}
	}

	.tab[aria-selected='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: inset 0 3px 0 rgb(255 255 255 / 0.35);
	}

	.tab:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: -3px;
	}

	.categories {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
		gap: 2px 18px;
		margin: 6px 0 0;
		padding-left: 1.6em;
		font-weight: 700;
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
