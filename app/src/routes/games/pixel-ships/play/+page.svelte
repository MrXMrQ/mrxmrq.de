<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import Commander from '$lib/games/ships/Commander.svelte';
	import { playHref, ShipsConnection, shipsSeats } from '$lib/games/ships/connection.svelte';
	import Energy from '$lib/games/ships/Energy.svelte';
	import { again, compare, describe, OUT_TEXT } from '$lib/games/ships/events';
	import Placement from '$lib/games/ships/Placement.svelte';
	import {
		ABILITIES, CHARACTER_IDS, COMMANDERS, complete, coverage, ENERGY, FLEET, label, MODES, TIERS, validLayout,
		type Ability, type AbilityId, type CharacterId, type Dir, type Layout, type Placed, type Target
	} from '$lib/games/ships/rules';
	import Sea from '$lib/games/ships/Sea.svelte';
	import { isMuted, setMuted, sounds } from '$lib/games/ships/sounds';
	import type { GameView, LobbyInfo, LobbyView, PlayerView } from '$lib/games/ships/types';
	import Stat from '$lib/games/Stat.svelte';
	import Switch from '$lib/games/Switch.svelte';
	import StakePicker from '$lib/gamecenter/StakePicker.svelte';
	import { coins } from '$lib/gamecenter/texts';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	const game = getGame('pixel-ships')!;
	const NAME_KEY = 'ships:name';
	const SETUP_KEY = 'ships:setup';

	let id = $state<string | null>(null);
	let conn = $state<ShipsConnection | null>(null);
	/** what an invitation shows to someone without a seat */
	let info = $state<LobbyInfo | null>(null);
	let problem = $state<string | null>(null);
	/** a finished game that is no longer live, from /api/ships/games/<id> */
	let past = $state<GameView | null>(null);
	let name = $state('');
	let joining = $state(false);
	let joinError = $state<string | null>(null);
	let now = $state(0);
	let muted = $state(false);
	let copied = $state(false);
	let confirmLeave = $state(false);

	// ----- the lobby: own fleet and commander (sent with "Bereit" or "Start") -----
	let layout = $state<Layout>(FLEET.map(() => null));
	let character = $state<CharacterId | null>(null);
	/** the fleet and commander of the last game in this browser */
	let lastSetup = $state<{ fleet: Placed[]; character: CharacterId | null } | null>(null);
	let setupFor = '';
	/** Pixel-Ships mode sets up in two steps: the commander first, then ("Weiter") the fleet */
	let stage = $state<'commander' | 'fleet'>('commander');
	let setupEl = $state<HTMLElement>();

	// ----- the game: aiming -----
	let ability = $state<AbilityId | null>(null);
	let dir = $state<Dir>('h');
	let hover = $state<number | null>(null);
	let cursor = $state<number | null>(null);
	/** the first cell of a Doppelschuss */
	let first = $state<number | null>(null);
	/** the chosen target, waiting for "Bestätigen" */
	let target = $state<Target | null>(null);
	/** an action was sent and its state hasn't arrived: no second one */
	let sent = $state(false);
	let sentTimer: ReturnType<typeof setTimeout> | undefined;
	/** cells that just changed (they animate once) and the last energy gain */
	let fresh = $state<{ sea: number[]; own: number[] }>({ sea: [], own: [] });
	let freshTimer: ReturnType<typeof setTimeout> | undefined;
	let gain = $state({ key: 0, value: 0 });

	const view = $derived(past ?? conn?.game ?? null);
	const lobby = $derived(past ? null : (conn?.lobby ?? null));
	const active = $derived(view?.status === 'active' && !past);
	const mine = $derived<PlayerView | null>(view ? view.players[view.you] : null);
	const them = $derived<PlayerView | null>(view ? view.players[1 - view.you] : null);
	const myTurn = $derived(active && !!view && view.turn === view.you);
	const tactics = $derived(view?.mode === 'tactics');
	const commander = $derived(mine?.character ? COMMANDERS[mine.character] : null);
	const selected = $derived(ability ? ABILITIES[ability] : null);
	const since = $derived(now && conn ? Math.max(0, now - conn.at) : 0);
	const grace = $derived(view?.grace != null ? Math.max(0, view.grace - since) : null);
	const turnLeft = $derived(view?.turnLeft != null ? Math.max(0, view.turnLeft - since) : null);

	// phones show one sea at a time: the one where something happens now, until someone chooses
	let shownSea = $state<'theirs' | 'mine'>('theirs');
	$effect(() => {
		shownSea = myTurn ? 'theirs' : 'mine';
	});

	/** cells of the opponent's sea already shot, and those whose state is known */
	const shot = $derived(new Set(view ? [...view.sea.hits, ...view.sea.misses] : []));
	const known = $derived(new Set(view ? [...shot, ...view.sea.seenShips, ...view.sea.seenWater] : []));

	/** what the chosen ability would cover where the pointer is (or the chosen target) */
	const aimed = $derived.by<Target | null>(() => {
		if (!selected) return null;
		if (target) return target;
		if (selected.target === 'none') return {};
		const at = hover ?? cursor;
		if (selected.target === 'pair') return { cells: [first, at].filter((c): c is number => c !== null) };
		if (at === null) return null;
		return selected.target === 'line' ? { cell: at, dir } : { cell: at };
	});
	const covered = $derived(selected && aimed ? coverage(selected, aimed) : []);
	/** why the aimed target would be refused (the server checks the same), null if it's fine */
	const refusal = $derived.by(() => {
		if (!selected || !covered.length) return null;
		if (selected.attack) {
			if (selected.target === 'pair' && covered.some((c) => shot.has(c))) return tr('Auf dieses Feld hast du schon geschossen.', 'You already shot at this cell.');
			if (covered.every((c) => shot.has(c))) return tr('Hier hast du schon überall geschossen.', 'You already shot everywhere here.');
		} else if (selected.target !== 'none' && covered.every((c) => known.has(c))) {
			return tr('Über diese Felder weißt du schon alles.', 'You already know everything about these cells.');
		}
		return null;
	});
	const preview = $derived.by(() => {
		if (selected && covered.length) return { cells: covered, tone: refusal ? ('bad' as const) : selected.attack ? ('attack' as const) : ('scan' as const) };
		if (!selected && myTurn && hover !== null && !shot.has(hover)) return { cells: [hover], tone: 'attack' as const };
		return null;
	});

	// the game comes from ?game= (only known in the browser: the page is prerendered); the next
	// round changes it without leaving the page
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
		confirmLeave = false;
		setupFor = '';
		cancelAim();
		clearTimeout(freshTimer);
		clearTimeout(sentTimer);
		sent = false;
		fresh = { sea: [], own: [] };
		gain = { key: 0, value: 0 };
		try {
			name = localStorage.getItem(NAME_KEY) ?? '';
			const saved = JSON.parse(localStorage.getItem(SETUP_KEY) ?? 'null');
			const fleet = validLayout(saved?.fleet);
			lastSetup = fleet ? { fleet, character: CHARACTER_IDS.includes(saved.character) ? saved.character : null } : null;
		} catch {
			name = '';
			lastSetup = null;
		}
		if (!gid) {
			problem = tr('Hier fehlt der Code des Spiels.', 'The game’s code is missing here.');
			return;
		}
		const token = shipsSeats.get(gid);
		if (token || account.user) connect(gid, token);
		else loadInfo(gid);
		return () => conn?.disconnect();
	}

	function connect(gid: string, token: string | null) {
		const connection = new ShipsConnection(gid, token);
		connection.onGame = onGame;
		connection.onRematch = (next) => {
			const seat = shipsSeats.get(gid);
			if (seat) shipsSeats.keep(next, seat);
			goto(playHref(next));
		};
		connection.connect();
		conn = connection;
	}

	async function loadInfo(gid: string) {
		try {
			info = await api<LobbyInfo>(`ships/lobbies/${encodeURIComponent(gid)}`);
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
			const token = shipsSeats.get(gid);
			api<{ game: GameView }>(`ships/games/${encodeURIComponent(gid)}`, undefined, token ? { 'x-ships-token': token } : {})
				.then((res) => (past = res.game))
				.catch((err) => (problem = errorText(err)));
		} else if (!c.game && !c.lobby) {
			untrack(() => loadInfo(gid));
		}
	});

	// the lobby's own setup: what the server has (after a reload), else the last game's fleet
	$effect(() => {
		const l = lobby;
		if (!l) return;
		untrack(() => {
			if (setupFor === l.id) return;
			setupFor = l.id;
			// a setup the server already has (ready before a reload) goes straight to the fleet
			stage = l.setup ? 'fleet' : 'commander';
			if (l.setup) {
				layout = l.setup.fleet.map((p) => ({ ...p }));
				character = l.setup.character;
			} else {
				layout = FLEET.map(() => null);
				character = lastSetup?.character ?? null;
			}
		});
	});

	// the reconnect countdown ticks in the browser between two states of the server
	$effect(() => {
		if (!active) return;
		now = performance.now();
		const timer = setInterval(() => (now = performance.now()), 250);
		return () => clearInterval(timer);
	});

	// a refused action (the server's answer is an error, no new state): free again at once
	$effect(() => {
		if (conn?.error && sent) {
			clearTimeout(sentTimer);
			sent = false;
		}
	});

	function onGame(next: GameView, previous: GameView | null) {
		const changes = compare(previous, next);
		if (next.version !== previous?.version) {
			clearTimeout(sentTimer);
			sent = false;
		}
		if (!myTurnIn(next)) cancelAim();
		if (changes.sea.length || changes.own.length) {
			fresh = { sea: changes.sea, own: changes.own };
			clearTimeout(freshTimer);
			freshTimer = setTimeout(() => (fresh = { sea: [], own: [] }), 900);
		}
		if (changes.energy) gain = { key: gain.key + 1, value: changes.energy };
		if (changes.start) sounds.start();
		const play = { fire: sounds.fire, hit: sounds.hit, miss: sounds.miss, sunk: sounds.sunk, scan: sounds.scan, energy: sounds.energy };
		for (const s of new Set(changes.sounds)) play[s]();
		if (changes.yourTurn && !changes.start) sounds.yourTurn();
		if (changes.end) {
			confirmLeave = false;
			const place = next.players[next.you].place;
			if (next.status !== 'finished') sounds.end();
			else if (place === 1) sounds.win();
			else sounds.loss();
		}
	}

	const myTurnIn = (v: GameView) => v.status === 'active' && v.turn === v.you;

	async function join(event: SubmitEvent) {
		event.preventDefault();
		if (!id) return;
		joining = true;
		joinError = null;
		try {
			const seat = await api<{ token: string }>(`ships/lobbies/${encodeURIComponent(id)}/join`, { name: account.user ? null : name });
			shipsSeats.keep(id, seat.token);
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

	function rememberSetup(fleet: Placed[], picked: CharacterId | null) {
		try {
			localStorage.setItem(SETUP_KEY, JSON.stringify({ fleet, character: picked }));
		} catch {
			// only a convenience for the next game
		}
	}

	/** on to the fleet; the top of the setup comes into view if it was scrolled away (phones) */
	function toFleet() {
		if (!character) return;
		stage = 'fleet';
		if (setupEl && setupEl.getBoundingClientRect().top < 0) setupEl.scrollIntoView({ block: 'start' });
	}

	function setupReady(l: LobbyView): boolean {
		return complete(layout) && (l.mode === 'classic' || character !== null);
	}

	function ready(l: LobbyView, on: boolean) {
		if (on && complete(layout)) {
			conn?.ready(true, layout, l.mode === 'tactics' ? character : null);
			rememberSetup(layout, character);
		} else {
			conn?.ready(false, null, null);
		}
	}

	function start(l: LobbyView) {
		if (!complete(layout)) return;
		conn?.start(layout, l.mode === 'tactics' ? character : null);
		rememberSetup(layout, character);
	}

	// ----- aiming and acting -----

	function cancelAim() {
		ability = null;
		first = null;
		target = null;
	}

	function choose(a: AbilityId) {
		shownSea = 'theirs';
		if (!myTurn || sent) return;
		if (ability === a) {
			cancelAim();
			return;
		}
		cancelAim();
		ability = a;
		if (ABILITIES[a].target === 'none') target = {};
	}

	function canAfford(a: AbilityId): boolean {
		const ab = ABILITIES[a];
		return (mine?.energy ?? 0) >= ab.cost && !(ab.once && view?.used[a]);
	}

	function pick(cell: number) {
		if (!myTurn || sent) return;
		if (!selected) {
			if (shot.has(cell)) return;
			sent = true;
			sentTimer = setTimeout(() => (sent = false), 3000);
			conn?.fire(cell);
			return;
		}
		if (selected.target === 'pair') {
			if (shot.has(cell)) return;
			if (first === null || first === cell) {
				first = first === cell ? null : cell;
				target = null;
			} else {
				target = { cells: [first, cell] };
			}
		} else if (selected.target !== 'none') {
			target = selected.target === 'line' ? { cell, dir } : { cell };
		}
	}

	function confirm() {
		if (!selected || !target || refusal || !myTurn || sent) return;
		sent = true;
		sentTimer = setTimeout(() => (sent = false), 3000);
		conn?.ability(selected.id, target);
		cancelAim();
	}

	function rotate() {
		dir = dir === 'h' ? 'v' : 'h';
		if (target && selected?.target === 'line') target = { ...target, dir };
	}

	function blockedCell(cell: number): boolean {
		if (!selected) return shot.has(cell);
		return selected.target === 'pair' ? shot.has(cell) : false;
	}

	async function leaveLobby() {
		send('leave');
		if (id) shipsSeats.keep(id, null);
		await goto('/games/pixel-ships/');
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
		if (!view || !active || event.ctrlKey || event.metaKey || event.altKey) return;
		if ((event.target as HTMLElement).closest('input, select, textarea')) return;
		if (event.key === 'Escape' && ability) {
			event.preventDefault();
			cancelAim();
		} else if ((event.key === 'r' || event.key === 'R') && selected?.target === 'line') {
			event.preventDefault();
			rotate();
		} else if (tactics && commander && myTurn && /^[1-3]$/.test(event.key)) {
			const a = commander.abilities[Number(event.key) - 1];
			if (canAfford(a.id)) {
				event.preventDefault();
				choose(a.id);
			}
		}
	}

	const seconds = (ms: number) => {
		const s = Math.ceil(ms / 1000);
		return s >= 60 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : `${s} s`;
	};

	/** "Salve bei C4: 4 Felder beschießen." */
	function aimText(a: Ability, t: Target, cells: number[]): string {
		const where =
			a.target === 'pair'
				? tr(`auf ${cells.map(label).join(' und ')}`, `at ${cells.map(label).join(' and ')}`)
				: tr(`bei ${label(t.cell ?? 0)}`, `at ${label(t.cell ?? 0)}`);
		const n = cells.length;
		const de = `${n} ${n === 1 ? 'Feld' : 'Felder'} ${a.attack ? 'beschießen' : 'aufklären, kein Schuss'}`;
		const en = `${a.attack ? 'fire at' : 'scout'} ${n} ${n === 1 ? 'cell' : 'cells'}${a.attack ? '' : ', no shot'}`;
		return `${a.name} ${where}: ${tr(de, en)}.`;
	}

	function headline(v: GameView): string {
		if (v.status === 'aborted') return tr('Spiel abgebrochen', 'Game aborted');
		return v.players[v.you].place === 1 ? tr('Du gewinnst!', 'You win!') : tr(`${v.players[1 - v.you].name} gewinnt`, `${v.players[1 - v.you].name} wins`);
	}

	const accuracy = (p: PlayerView) => (p.shots ? `${Math.round((100 * p.hits) / p.shots)} %` : '–');
	const afloat = (p: PlayerView) => p.fleet.filter((s) => !s.sunk).length;
</script>

<svelte:window {onkeydown} />

<svelte:head>
	<title>{myTurn ? tr('● Du bist dran · ', '● Your turn · ') : ''}Pixel-Ships · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell
	{game}
	eyebrow={view
		? tr(`Modus ${MODES[view.mode].name}`, `${MODES[view.mode].name} mode`)
		: lobby
			? `Lobby ${lobby.id}`
			: tr('Seeschlacht zu zweit', 'Naval battle for two')}
	jumps={false}
>
	{#snippet status()}
		{#if view && active}
			<Stat label={tr('Zug', 'Turn')} value={view.turns + 1} />
			{#if view.stake}<Stat label="Pot" value={coins(view.pot ?? view.stake * 2)} tone="gold" />{/if}
			{#if turnLeft !== null && turnLeft <= 60_000}<Stat label={tr('Zugzeit', 'Turn time')} value={seconds(turnLeft)} tone={turnLeft <= 30_000 ? 'redstone' : undefined} />{/if}
			{#if them}<Stat label={tr('Gegner schwimmt', 'Enemy afloat')} value="{afloat(them)}/{FLEET.length}" tone={afloat(them) === 1 ? 'redstone' : undefined} />{/if}
		{/if}
		<MediaToggle kind="sound" on={!muted} onclick={toggleSound} />
	{/snippet}

	<div class="play">
		{#if problem}
			<div class="box flat note" role="alert">
				<p class="strong">{problem}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-ships/">{tr('Zur Pixel-Ships-Übersicht', 'To the Pixel-Ships overview')}</a>
			</div>
		{:else if info && !view && !lobby}
			{@render invitation(info)}
		{:else if conn?.closed && !view && !lobby && !info}
			<div class="box flat note" role="alert">
				<p class="strong">{conn.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-ships/">{tr('Zur Pixel-Ships-Übersicht', 'To the Pixel-Ships overview')}</a>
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
			<p class="eyebrow">Einladung · {invite.mode ? MODES[invite.mode].name : ''}</p>
			<h2 class="title">{tr(`${invite.host} fordert dich heraus`, `${invite.host} challenges you`)}</h2>
			<p class="soft">
				{invite.mode ? MODES[invite.mode].short : ''}. {tr('Du stellst deine Flotte gleich in der Lobby auf.', 'You place your fleet in the lobby next.')}
			</p>
			{#if invite.stake}
				<p class="stake-note">
					{invite.stake < 0
						? tr('Hier wird um einen eigenen Pot gespielt: jeder gibt, was er will.', 'This one is played for a custom pot: everyone puts in what they like.')
						: tr(`Hier wird um ${coins(invite.stake)} Coins pro Spieler gespielt.`, `This game is played for ${coins(invite.stake)} coins per player.`)}
					{#if !account.user}<a href="/account/">{tr('Dafür brauchst du ein Konto →', 'You need an account for that →')}</a>{/if}
				</p>
			{/if}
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
			{#if !account.user}
				<p class="soft small">
					{tr('Ohne Konto spielst du als Gast. Statistik gibt es mit', 'Without an account you play as a guest. Statistics come with an')}
					<a href="/account/">{tr('Konto', 'account')}</a>.
				</p>
			{/if}
		{:else if invite.status === 'full'}
			<h2 class="title">{tr('Die Lobby ist voll', 'The lobby is full')}</h2>
			<p class="soft">{tr(`${invite.host} hat schon einen Gegner.`, `${invite.host} already has an opponent.`)}</p>
		{:else}
			<h2 class="title">{tr('Das Spiel läuft schon', 'The game is already on')}</h2>
			<p class="soft">{tr('Nur die beiden Spieler sehen es. Frag nach der nächsten Runde.', 'Only the two players see it. Ask about the next round.')}</p>
		{/if}
		<a class="btn small" href="/games/pixel-ships/">{tr('Zur Pixel-Ships-Übersicht', 'To the Pixel-Ships overview')}</a>
	</section>
{/snippet}

{#snippet waitingRoom(l: LobbyView)}
	{@const host = l.you === 0}
	{@const guest = l.players[1] ?? null}
	{@const meReady = !host && l.players[l.you].ready}
	{@const onFleet = l.mode === 'classic' || (stage === 'fleet' && character !== null)}
	<section class="box panel lobby">
		<div class="lobby-head">
			<div>
				<p class="eyebrow">Lobby · {MODES[l.mode].name}</p>
				<h2 class="title">{host
						? guest
							? tr(`Gegen ${guest.name}`, `Against ${guest.name}`)
							: tr('Warte auf deinen Gegner', 'Waiting for your opponent')
						: tr(`Gegen ${l.players[0].name}`, `Against ${l.players[0].name}`)}</h2>
			</div>
			<div class="invite">
				<p class="code">Code <span class="num">{l.id}</span></p>
				<button class="btn small" data-tone={game.tone} onclick={copyInvite}>{copied ? tr('Link kopiert ✓', 'Link copied ✓') : tr('Einladungslink kopieren', 'Copy invite link')}</button>
			</div>
		</div>

		<div class="lobby-grid">
			<div class="seats-col">
				<ul class="seats">
					{#each l.players as p, i (p.name)}
						<li>
							<span class="dot" class:on={p.connected} title={p.connected ? tr('Verbunden', 'Connected') : tr('Nicht verbunden', 'Not connected')}></span>
							<strong>{p.name}</strong>
							{#if p.host}<span class="soft">Host</span>{:else if p.guest}<span class="soft">{tr('Gast', 'Guest')}</span>{/if}
							{#if i === l.you}<span class="soft">{tr('(du)', '(you)')}</span>{/if}
							{#if !p.host}<span class="chip" class:ready={p.ready}>{p.ready ? tr('Bereit', 'Ready') : tr('Stellt auf …', 'Setting up …')}</span>{/if}
							{#if host && !p.host}<button class="link" onclick={() => send('kick')}>{tr('Entfernen', 'Remove')}</button>{/if}
						</li>
					{/each}
					{#if !guest}<li class="free"><span class="dot"></span><span class="soft">{tr('Platz frei: schick den Link', 'Seat free: send the link')}</span></li>{/if}
				</ul>
				{#if host}
					<div class="mode-switch" role="radiogroup" aria-label={tr('Modus', 'Mode')}>
						{#each Object.entries(MODES) as [mid, m] (mid)}
							<button
								type="button"
								class="mode-opt"
								class:on={l.mode === mid}
								role="radio"
								aria-checked={l.mode === mid}
								onclick={() => l.mode !== mid && send('mode', { mode: mid })}
							>
								<span class="oname">{m.name}</span>
								<span class="small soft">{m.short}</span>
							</button>
						{/each}
					</div>
					<Switch
						checked={l.public}
						label={tr('In der Liste offener Lobbys zeigen', 'Show in the list of open lobbies')}
						hint={tr('Mit deinem Namen und dem Modus, bis das Spiel startet.', 'With your name and the mode, until the game starts.')}
						on={tr('Sichtbar', 'Visible')}
						off={tr('Privat', 'Private')}
						onchange={(on) => send('public', { public: on })}
					/>
				{/if}
				{#if host || l.stake}
					<StakePicker
						stake={l.stake}
						stakes={l.stakes}
						seats={2}
						{host}
						hasGuest={l.players.some((p) => p.guest)}
						players={l.players.map((p, i) => ({ name: p.name, pledge: p.pledge ?? 0, you: i === l.you }))}
						onchange={(stake) => send('stake', { stake })}
						onpledge={(amount) => send('pledge', { amount })}
					/>
				{/if}
				{#if !host}
					<p class="soft small">
						{tr(
							`Den Modus wählt ${l.players[0].name}. Ändert er sich, bestätigst du neu.`,
							`${l.players[0].name} picks the mode. If it changes, you confirm again.`
						)}
					</p>
				{/if}
			</div>

			<div class="setup" bind:this={setupEl}>
				{#if l.mode === 'tactics'}
					<ol class="steps" aria-label={tr('Aufstellung', 'Setup')}>
						<li>
							<button type="button" class="step" class:on={!onFleet} aria-current={!onFleet ? 'step' : undefined} onclick={() => (stage = 'commander')}>
								<span class="n">1</span>
								<span>{tr('Kommandant', 'Commander')}{#if character && onFleet}<span class="chosen">: {COMMANDERS[character].name}</span>{/if}</span>
							</button>
						</li>
						<li>
							<button type="button" class="step" class:on={onFleet} aria-current={onFleet ? 'step' : undefined} disabled={!character} onclick={toFleet}>
								<span class="n">2</span> {tr('Flotte', 'Fleet')}
							</button>
						</li>
					</ol>
				{/if}
				{#if !onFleet}
					<div class="explain">
						<h3 class="eyebrow">{tr('So funktionieren Kommandanten', 'How commanders work')}</h3>
						<ul>
							{#if i18n.lang === 'en'}
								<li>Every turn is a shot <strong>or</strong> an ability of your commander. If it hits, you go again.</li>
							{:else}
								<li>Jeder Zug ist ein Schuss <strong>oder</strong> eine Fähigkeit deines Kommandanten. Trifft er, bist du nochmal dran.</li>
							{/if}
							<li>
								{tr(
									`Jede Aktion bringt +${ENERGY.action} Energie, höchstens ${ENERGY.max}. Fähigkeiten kosten ${TIERS.light.cost} (leicht), ${TIERS.mid.cost} (mittel) oder ${TIERS.ultimate.cost} (ultimativ).`,
									`Every action brings +${ENERGY.action} energy, at most ${ENERGY.max}. Abilities cost ${TIERS.light.cost} (light), ${TIERS.mid.cost} (medium) or ${TIERS.ultimate.cost} (ultimate).`
								)}
							</li>
							<li>{tr('Dein Gegner sieht deine Wahl erst beim Start.', 'Your opponent only sees your choice at the start.')}</li>
						</ul>
					</div>
					<div class="cards" role="radiogroup" aria-label={tr('Kommandant', 'Commander')}>
						{#each CHARACTER_IDS as cid (cid)}
							<Commander commander={COMMANDERS[cid]} compact selected={character === cid} disabled={meReady} onselect={() => (character = cid)} />
						{/each}
					</div>
				{:else}
					<Placement bind:layout locked={meReady} last={lastSetup?.fleet ?? null} />
				{/if}
			</div>
		</div>

		<div class="actions">
			{#if !onFleet}
				<button class="btn" data-tone="grass" disabled={!character} onclick={toFleet}>{tr('Weiter: Flotte aufstellen →', 'Next: place your fleet →')}</button>
				{#if host}
					<button class="btn small" onclick={() => send('close')}>{tr('Lobby schließen', 'Close lobby')}</button>
				{:else}
					<button class="btn small" onclick={leaveLobby}>{tr('Lobby verlassen', 'Leave lobby')}</button>
				{/if}
			{:else if host}
				<button class="btn" data-tone="grass" disabled={!l.startable || !setupReady(l)} onclick={() => start(l)}>{tr('Spiel starten', 'Start game')}</button>
				<button class="btn small" onclick={() => send('close')}>{tr('Lobby schließen', 'Close lobby')}</button>
			{:else if meReady}
				<button class="btn" data-tone="gold" onclick={() => ready(l, false)}>{tr('Doch nicht bereit', 'Not ready after all')}</button>
				<button class="btn small" onclick={leaveLobby}>{tr('Lobby verlassen', 'Leave lobby')}</button>
			{:else}
				<button class="btn" data-tone="grass" disabled={!setupReady(l)} onclick={() => ready(l, true)}>{tr('Bereit', 'Ready')}</button>
				<button class="btn small" onclick={leaveLobby}>{tr('Lobby verlassen', 'Leave lobby')}</button>
			{/if}
		</div>
		<p class="message" role="status">
			{#if conn?.status === 'reconnecting'}{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}
			{:else if conn?.error}{conn.error}
			{:else if !onFleet}{character
					? tr(`${COMMANDERS[character].name} ist gewählt. Weiter zur Flotte.`, `${COMMANDERS[character].name} is chosen. On to the fleet.`)
					: tr('Wähle einen Kommandanten, dann stellst du deine Flotte auf.', 'Pick a commander, then you place your fleet.')}
			{:else if !setupReady(l)}{l.mode === 'tactics' && !character
					? tr('Wähle einen Kommandanten und stell alle fünf Schiffe auf.', 'Pick a commander and place all five ships.')
					: tr('Stell alle fünf Schiffe auf.', 'Place all five ships.')}
			{:else if host && !guest}{tr('Sobald dein Gegner da und bereit ist, kannst du starten.', 'As soon as your opponent is here and ready, you can start.')}
			{:else if host && !l.startable}{tr(`${guest?.name} stellt noch auf …`, `${guest?.name} is still setting up …`)}
			{:else if host}{tr('Alles bereit: Spiel starten!', 'All ready: start the game!')}
			{:else if meReady}{tr(`Warte, bis ${l.players[0].name} startet …`, `Waiting for ${l.players[0].name} to start …`)}
			{:else}{tr('Alles steht? Dann „Bereit“.', 'All set? Then “Ready”.')}{/if}
		</p>
	</section>
{/snippet}

{#snippet fleetList(p: PlayerView, label_: string)}
	<ul class="fleet" aria-label={label_}>
		{#each p.fleet as s (s.id)}
			<li class:sunk={s.sunk} title={s.sunk ? tr('versenkt', 'sunk') : tr('schwimmt', 'afloat')}>
				<span class="hull" aria-hidden="true">{#each { length: s.size }, k (k)}<span></span>{/each}</span>
				<span class="sname">{FLEET.find((f) => f.id === s.id)?.name}</span>
			</li>
		{/each}
	</ul>
{/snippet}

{#snippet arena(v: GameView)}
	{@const opponent = v.players[1 - v.you]}
	{@const me_ = v.players[v.you]}
	<div class="arena" class:one-sea={v.status === 'active'} data-sea={shownSea}>
		<div class="main-col">
			{#if v.status !== 'active'}
				{@render results(v)}
			{:else}
				<div class="status box flat" class:mine={myTurn} role="status" aria-live="polite">
					{#if conn?.status === 'reconnecting'}
						<p class="strong warn">{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}</p>
						<p class="soft">{tr('Dein Platz bleibt, solange du schnell zurück bist.', 'Your seat stays as long as you’re back quickly.')}</p>
					{:else if myTurn}
						<p class="strong">
							{selected
								? `${selected.name}: ${
										selected.target === 'none'
											? tr('bestätigen', 'confirm')
											: selected.target === 'pair' && first === null
												? tr('erstes Feld wählen', 'pick the first cell')
												: selected.target === 'pair' && !target
													? tr('zweites Feld wählen', 'pick the second cell')
													: target
														? tr('bestätigen', 'confirm')
														: tr('Ziel wählen', 'pick a target')
									}`
								: again(v)
									? tr('Treffer! Du bist nochmal dran', 'Hit! You go again')
									: tr('Du bist dran: schieß auf ein Feld', 'Your turn: fire at a cell')}
						</p>
						<p class="soft">
							{selected
								? selected.rule
								: tactics
									? tr('Oder setz statt des Schusses eine Fähigkeit ein.', 'Or use an ability instead of the shot.')
									: tr(`Das Meer von ${opponent.name}, Feld für Feld.`, `${opponent.name}’s sea, cell by cell.`)}
						</p>
					{:else}
						<p class="strong">{tr(`${opponent.name} ist am Zug`, `${opponent.name}’s turn`)}</p>
						<p class="soft">
							{v.log.at(-1)?.again
								? tr(`Treffer, ${opponent.name} ist nochmal dran …`, `Hit, ${opponent.name} goes again …`)
								: tactics
									? tr('Ein Schuss oder eine Fähigkeit …', 'A shot or an ability …')
									: tr('zielt …', 'aiming …')}
						</p>
					{/if}
					{#if turnLeft !== null && myTurn && turnLeft <= 30_000}
						<p class="warn small">{tr(`Noch ${seconds(turnLeft)}, sonst hast du verloren.`, `${seconds(turnLeft)} left, or you lose.`)}</p>
					{/if}
					{#if grace !== null && !myTurn}
						<p class="warn small">
							{tr(
								`${opponent.name} ist nicht verbunden. Ohne Rückkehr verliert ${opponent.name} in ${seconds(grace)}.`,
								`${opponent.name} is not connected. Without coming back, ${opponent.name} loses in ${seconds(grace)}.`
							)}
						</p>
					{/if}
					{#if conn?.error}<p class="error">{conn.error}</p>{/if}
				</div>
			{/if}

			{#if v.status === 'active'}
				<div class="sea-switch" role="group" aria-label={tr('Meer wählen', 'Choose sea')}>
					<button type="button" class="btn small" aria-pressed={shownSea === 'theirs'} onclick={() => (shownSea = 'theirs')}>{tr('Gegner', 'Opponent')}</button>
					<button type="button" class="btn small" aria-pressed={shownSea === 'mine'} onclick={() => (shownSea = 'mine')}>{tr('Mein Meer', 'My sea')}</button>
				</div>
			{/if}
			<section class="sea-box target" class:aiming={myTurn} aria-labelledby="sea-them">
				<div class="sea-head">
					<h3 id="sea-them" class="eyebrow">{tr(`Meer von ${opponent.name}`, `${opponent.name}’s sea`)}</h3>
					{#if v.sea.chart}<span class="chip">{tr('Lagekarte', 'Sea chart')}</span>{/if}
				</div>
				<Sea
					name="Meer von {opponent.name}"
					ships={v.sea.ships ?? []}
					hits={v.sea.hits}
					misses={v.sea.misses}
					wrecks={v.sea.sunk}
					seenShips={v.sea.seenShips}
					seenWater={v.sea.seenWater}
					chart={v.sea.chart}
					preview={active ? preview : null}
					selected={first !== null ? [first] : []}
					fresh={fresh.sea}
					interactive={myTurn && !sent}
					bind:cursor
					blocked={blockedCell}
					onpick={pick}
					onhover={(c) => (hover = c)}
				/>
				<div class="legend soft small" aria-hidden="true">
					<span><i class="lg hit"></i>{tr('Treffer', 'hit')}</span><span><i class="lg miss"></i>{tr('Wasser', 'water')}</span><span
						><i class="lg wreck"></i>{tr('versenkt', 'sunk')}</span
					>
					{#if tactics}<span><i class="lg seen"></i>{tr('gesichtet', 'sighted')}</span><span><i class="lg clear"></i>{tr('kein Schiff', 'no ship')}</span>{/if}
				</div>
			</section>

		</div>

		<div class="side-col">
			{#if tactics && commander && me_.energy !== null && active}
				<section class="box command" data-tone={commander.tone} aria-labelledby="cmd-h">
					<div class="cmd-head">
						<span class="portrait"><PixelIcon name={commander.icon} size={24} /></span>
						<div class="cmd-name">
							<h3 id="cmd-h" class="cname">{commander.name}</h3>
							<span class="role">{commander.role}</span>
						</div>
						<Energy energy={me_.energy} gain={gain.value} key={gain.key} label={tr('Deine Energie', 'Your energy')} />
					</div>
					<div class="abilities" role="group" aria-label={tr('Fähigkeiten', 'Abilities')}>
						{#each commander.abilities as a, i (a.id)}
							{@const used = !!(a.once && v.used[a.id])}
							{@const affordable = canAfford(a.id)}
							<button
								type="button"
								class="ab"
								class:on={ability === a.id}
								class:attack={a.attack}
								aria-pressed={ability === a.id}
								disabled={!myTurn || sent || !affordable}
								onclick={() => choose(a.id)}
								title={a.rule}
							>
								<span class="ab-top">
									<span class="tier" data-tier={a.tier}>{TIERS[a.tier].name}</span>
									<span class="cost num">{a.cost}</span>
								</span>
								<span class="ab-name">{a.name}</span>
								<span class="kind">{a.attack ? tr('Angriff', 'Attack') : tr('Aufklärung', 'Scouting')}</span>
								<span class="ab-short">{used
										? tr('schon eingesetzt', 'already used')
										: affordable
											? a.short
											: tr(`noch ${a.cost - (me_.energy ?? 0)} Energie`, `${a.cost - (me_.energy ?? 0)} more energy`)}</span>
								<kbd class="key" aria-hidden="true">{i + 1}</kbd>
							</button>
						{/each}
					</div>
					{#if selected}
						<div class="aim" role="status">
							<p class="small strong">
								{#if refusal}{refusal}
								{:else if target && selected.target === 'none'}{selected.name}: {tr('das ganze Meer, kein Schuss.', 'the whole sea, no shot.')}
								{:else if target}{aimText(selected, target, covered)}
								{:else}{selected.short}. {selected.target === 'line' ? tr('Drehen mit R oder dem Knopf.', 'Turn with R or the button.') : ''}{/if}
							</p>
							<div class="aim-actions">
								{#if selected.target === 'line'}<button type="button" class="btn small" onclick={rotate}>{dir === 'h' ? tr('Waagrecht', 'Across') : tr('Senkrecht', 'Down')} ↻</button>{/if}
								<button type="button" class="btn small" data-tone={selected.attack ? 'redstone' : 'gold'} disabled={!target || !!refusal || sent} onclick={confirm}>{tr('Bestätigen', 'Confirm')}</button>
								<button type="button" class="btn small" onclick={cancelAim}>{tr('Abbrechen', 'Cancel')}</button>
							</div>
						</div>
					{/if}
				</section>
			{/if}

			<section class="sea-box own" aria-labelledby="sea-me">
				<div class="sea-head">
					<h3 id="sea-me" class="eyebrow">{tr('Dein Meer', 'Your sea')}</h3>
					{#if v.own.charted}
						<span class="chip" title={tr('Dein Gegner kennt die Zahl deiner Schiffsteile je Zeile und Spalte', 'Your opponent knows the number of your ship parts per row and column')}
							>{tr('kartiert', 'charted')}</span
						>
					{/if}
				</div>
				<Sea
					name="Dein Meer"
					ships={v.own.ships}
					hits={v.own.hits}
					misses={v.own.misses}
					scanned={v.own.scanned}
					fresh={fresh.own}
				/>
				{#if v.own.scanned.length}<p class="soft small scan-note"><i class="lg scanned"></i>{tr('Ecke: hier hat dein Gegner aufgeklärt', 'Corner: your opponent scouted here')}</p>{/if}
			</section>

			<section class="box flat players" aria-label={tr('Flotten', 'Fleets')}>
				{#each [opponent, me_] as p (p.seat)}
					<div class="pl">
						<div class="pl-head">
							{#if p.character}
								<span class="mini" data-tone={COMMANDERS[p.character].tone} title={COMMANDERS[p.character].name}><PixelIcon name={COMMANDERS[p.character].icon} size={16} /></span>
							{/if}
							<strong>{p.seat === v.you ? 'Du' : p.name}</strong>
							{#if p.character}<span class="soft small">{COMMANDERS[p.character].name}</span>{/if}
							<span class="dot" class:on={p.connected} title={p.connected ? tr('Verbunden', 'Connected') : tr('Nicht verbunden', 'Not connected')}></span>
							{#if p.seat !== v.you && p.energy !== null}<span class="small num their-energy" title={tr('Energie', 'Energy')}>⚡{p.energy}</span>{/if}
						</div>
						{@render fleetList(p, p.seat === v.you ? tr('Deine Flotte', 'Your fleet') : tr(`Flotte von ${p.name}`, `${p.name}’s fleet`))}
					</div>
				{/each}
			</section>

			{#if v.log.length}
				<section class="box flat log" aria-labelledby="log-h">
					<h3 id="log-h" class="eyebrow">{tr('Logbuch', 'Log')}</h3>
					<ol>
						{#each [...v.log].reverse().slice(0, 6) as e (`${e.turn}:${e.kind}:${e.seat}`)}
							<li class:mine={e.seat === v.you}>{describe(e, v)}</li>
						{/each}
					</ol>
				</section>
			{/if}

			{#if active}
				<div class="controls">
					{#if confirmLeave}
						<div class="offer box flat" data-tone="redstone">
							<p class="strong">{tr('Wirklich aufgeben?', 'Really give up?')}</p>
							<p class="small">{tr(`Dann gewinnt ${opponent.name}.`, `Then ${opponent.name} wins.`)}</p>
							<div class="actions">
								<button class="btn small" data-tone="redstone" onclick={() => { send('leave'); confirmLeave = false; }}>{tr('Ja, aufgeben', 'Yes, give up')}</button>
								<button class="btn small" onclick={() => (confirmLeave = false)}>{tr('Weiterspielen', 'Keep playing')}</button>
							</div>
						</div>
					{:else}
						<button class="btn small" onclick={() => (confirmLeave = true)}>{tr('Aufgeben', 'Give up')}</button>
					{/if}
				</div>
			{/if}
		</div>
	</div>
{/snippet}

{#snippet results(v: GameView)}
	{@const won = v.players[v.you].place === 1}
	<section class="box results" class:won data-tone={won ? 'gold' : undefined} aria-labelledby="result-h">
		<p class="eyebrow">{v.status === 'aborted'
				? tr('Ohne Ergebnis', 'No result')
				: v.reason === 'forfeit'
					? tr('Vorzeitig beendet', 'Ended early')
					: tr('Flotte versenkt', 'Fleet sunk')}</p>
		<h2 id="result-h" class="title">{headline(v)}</h2>
		{#if v.status === 'finished'}
			{@const loser = v.players.find((p) => p.place === 2)}
			{#if v.reason === 'forfeit' && loser?.out}<p class="small">{loser.seat === v.you ? tr('Du', 'You') : loser.name}
					{loser.seat === v.you
						? loser.out === 'left'
							? tr('hast aufgegeben', 'gave up')
							: tr('warst zu lange nicht verbunden', 'were disconnected for too long')
						: OUT_TEXT[loser.out]}.</p>{/if}
			<table class="duel">
				<thead><tr><th></th>{#each v.players as p (p.seat)}<th scope="col">{p.seat === v.you ? tr('Du', 'You') : p.name}</th>{/each}</tr></thead>
				<tbody>
					<tr><th scope="row">{tr('Schüsse', 'Shots')}</th>{#each v.players as p (p.seat)}<td class="num">{p.shots}</td>{/each}</tr>
					<tr><th scope="row">{tr('Treffer', 'Hits')}</th>{#each v.players as p (p.seat)}<td class="num">{p.hits} ({accuracy(p)})</td>{/each}</tr>
					<tr><th scope="row">{tr('Versenkt', 'Sunk')}</th>{#each v.players as p (p.seat)}<td class="num">{v.players[1 - p.seat].fleet.filter((s) => s.sunk).length}</td>{/each}</tr>
					{#if v.mode === 'tactics'}
						<tr><th scope="row">{tr('Fähigkeiten', 'Abilities')}</th>{#each v.players as p (p.seat)}<td class="num">{p.abilities}</td>{/each}</tr>
					{/if}
				</tbody>
			</table>
			<p class="small">
				{tr(
					`Oben siehst du jetzt die ganze Flotte von ${v.players[1 - v.you].name}.`,
					`Above you now see all of ${v.players[1 - v.you].name}’s fleet.`
				)}
			</p>
		{/if}
		<!-- what comes next: the main way on first and large, the way back small beside it -->
		<div class="next">
			{#if !past}
				{#if v.host === v.you}
					<button class="btn" data-tone="grass" onclick={() => send('rematch')}>{v.rematch ? tr('Zur neuen Runde', 'To the new round') : tr('Neue Runde', 'New round')}</button>
				{:else if v.rematch}
					<a class="btn" data-tone="grass" href={playHref(v.rematch)}>{tr('Zur neuen Runde', 'To the new round')}</a>
				{:else}
					<span class="chip waiting">{tr(`Neue Runde startet ${v.players[v.host].name}`, `${v.players[v.host].name} starts the new round`)}</span>
				{/if}
			{/if}
			<a class="btn small" href="/games/pixel-ships/">{tr('Zur Übersicht', 'To the overview')}</a>
		</div>
	</section>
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
		width: min(100%, 1040px);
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

	.stake-note {
		margin: 0 0 12px;
		font-weight: 800;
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

	/* ----- lobby ----- */
	.lobby-head {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 10px 20px;
	}

	.lobby-head :global(.eyebrow) {
		margin-bottom: 8px;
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

	.lobby-grid {
		display: grid;
		grid-template-columns: minmax(220px, 280px) minmax(0, 1fr);
		gap: 16px 24px;
		align-items: start;
	}

	@media (max-width: 860px) {
		.lobby-grid {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.seats-col {
		display: grid;
		gap: 12px;
	}

	.seats {
		display: grid;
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

	.mode-switch {
		display: grid;
		gap: 6px;
	}

	.mode-opt {
		display: grid;
		gap: 2px;
		padding: 8px 10px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		font: inherit;
		text-align: left;
		cursor: pointer;
		margin: 2px;
	}

	.mode-opt.on {
		background: color-mix(in srgb, var(--lapis) 18%, var(--white));
		box-shadow: var(--outline-thin), inset 4px 0 0 var(--lapis);
	}

	.oname {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-transform: uppercase;
	}

	.setup {
		display: grid;
		gap: 8px;
		min-width: 0;
	}

	/* the two steps of the Pixel-Ships setup: commander, then fleet */
	.steps {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin: 0 0 6px;
		padding: 0 0 10px;
		list-style: none;
		box-shadow: inset 0 -2px 0 color-mix(in srgb, var(--line) 18%, transparent);
	}

	.step {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 6px 12px 6px 6px;
		border: 0;
		background: transparent;
		color: var(--ink-soft);
		font: inherit;
		font-size: 1rem;
		font-weight: 800;
		text-transform: uppercase;
		cursor: pointer;
		margin: 2px;
	}

	.step.on {
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.step:disabled {
		cursor: default;
		opacity: 0.55;
	}

	.step .n {
		display: grid;
		place-items: center;
		width: 28px;
		height: 28px;
		background: color-mix(in srgb, var(--lapis) 45%, var(--paper-2));
		color: #fff6e0;
		box-shadow: var(--bevel);
		font-family: var(--font-display);
		font-size: var(--pix-2);
	}

	.step.on .n {
		background: var(--lapis);
	}

	.chosen {
		text-transform: none;
	}

	.explain {
		padding: 10px 14px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin), inset 4px 0 0 var(--lapis);
		margin: 2px;
	}

	.explain .eyebrow {
		margin: 0 0 6px;
	}

	.explain ul {
		display: grid;
		gap: 4px;
		margin: 0;
		padding-left: 18px;
	}

	.cards {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
		gap: 4px;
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

	/* ----- the game: the opponent's sea on the left; commands, own sea and fleets on the right
	   (one column on phones: the opponent's sea, then the commands, then the own sea) ----- */
	.arena {
		display: grid;
		gap: 14px;
		width: 100%;
		max-width: 1120px;
	}

	@media (min-width: 960px) {
		.arena {
			grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
			align-items: start;
			gap: 14px 28px;
		}
	}

	.main-col,
	.side-col {
		display: grid;
		gap: 12px;
		align-content: start;
		min-width: 0;
	}

	.sea-switch {
		display: none;
	}

	/* up to here the seas stand below each other: one at a time keeps the game on the screen */
	@media (max-width: 959px) {
		.sea-switch {
			display: grid;
			grid-template-columns: repeat(2, minmax(0, 1fr));
			gap: 6px;
		}

		.sea-switch .btn {
			margin-block: 0;
		}

		.sea-switch .btn[aria-pressed='true'] {
			background: var(--gold);
			color: var(--on-tone);
		}

		.one-sea[data-sea='mine'] .target,
		.one-sea[data-sea='theirs'] .own {
			display: none;
		}
	}

	.status {
		display: grid;
		gap: 2px;
		margin: 2px;
	}

	.status p {
		margin: 0;
	}

	.status.mine {
		box-shadow:
			var(--outline-thin),
			inset 4px 0 0 var(--grass);
	}

	.warn {
		margin: 4px 0 0;
		color: var(--redstone);
		font-weight: 800;
	}

	.sea-box {
		display: grid;
		gap: 4px;
		min-width: 0;
	}

	/* the opponent's sea as large as the screen allows next to the header (GameShell's --room) */
	.sea-box.target {
		--sea-max: clamp(340px, calc(var(--room) + 40px), 540px);
	}

	.sea-box.own {
		--sea-max: 400px;
	}

	.sea-head {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.sea-head h3 {
		margin: 0;
	}

	.legend {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 12px;
		font-weight: 700;
	}

	.legend span,
	.scan-note {
		display: inline-flex;
		align-items: center;
		gap: 5px;
	}

	.scan-note {
		margin: 0;
		font-weight: 700;
	}

	.lg {
		display: inline-block;
		width: 12px;
		height: 12px;
		background: #3f78cf;
		box-shadow: 0 0 0 1px #16120f;
	}

	.lg.hit {
		background: var(--lava);
		box-shadow: inset 0 0 0 2px var(--redstone), 0 0 0 1px #16120f;
	}

	.lg.miss {
		background: radial-gradient(circle, rgb(255 255 255 / 0.9) 30%, #3f78cf 32%);
	}

	.lg.wreck {
		background: #3a2f2b;
	}

	.lg.seen {
		background: var(--gold);
		clip-path: polygon(50% 0, 100% 50%, 50% 100%, 0 50%);
	}

	.lg.clear {
		background: #79a5e6;
	}

	.lg.scanned {
		background: var(--amethyst);
		clip-path: polygon(0 0, 100% 0, 0 100%);
	}

	/* ----- the commander: energy and the three abilities ----- */
	.command {
		display: grid;
		gap: 10px;
		margin: 2px 12px 8px 2px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop), inset 0 4px 0 var(--tone);
	}

	.cmd-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 14px;
	}

	.portrait {
		display: grid;
		place-items: center;
		width: 40px;
		height: 40px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.cmd-name {
		display: grid;
		margin-right: auto;
	}

	.cname {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-transform: uppercase;
	}

	.role {
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.abilities {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 8px;
	}

	/* phones: one line per ability; a chosen one explains itself below them (.aim) */
	@media (max-width: 520px) {
		.abilities {
			grid-template-columns: minmax(0, 1fr);
			gap: 4px;
		}

		.ab {
			display: flex;
			align-items: center;
			justify-content: space-between;
			gap: 10px;
			padding-block: 6px;
		}

		.ab .kind,
		.ab .ab-short,
		.ab .key {
			display: none;
		}

		.ab .ab-name {
			order: -1;
		}
	}

	.ab {
		position: relative;
		min-width: 0;
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 3px;
		align-content: start;
		padding: 8px 10px;
		border: 0;
		background: var(--paper);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		font: inherit;
		text-align: left;
		cursor: pointer;
		margin: 2px;
		transition: transform var(--fast) var(--ease);
	}

	.ab:hover:not(:disabled) {
		transform: translateY(-2px);
	}

	.ab.on {
		background: color-mix(in srgb, var(--gold) 35%, var(--white));
		box-shadow: var(--outline-thin), inset 0 0 0 3px var(--gold);
	}

	.ab.on.attack {
		background: color-mix(in srgb, var(--redstone) 25%, var(--white));
		box-shadow: var(--outline-thin), inset 0 0 0 3px var(--redstone);
	}

	.ab:disabled {
		cursor: default;
		opacity: 0.55;
		filter: grayscale(0.7);
	}

	.ab-top {
		display: flex;
		align-items: center;
		gap: 6px;
	}

	.tier {
		padding: 1px 6px;
		font-size: 0.64rem;
		font-weight: 800;
		text-transform: uppercase;
		background: var(--paper-2);
	}

	.tier[data-tier='mid'] {
		background: color-mix(in srgb, var(--tone) 35%, var(--paper-2));
	}

	.tier[data-tier='ultimate'] {
		background: var(--tone);
		color: var(--tone-fg);
	}

	.kind {
		font-size: 0.64rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.cost {
		display: grid;
		place-items: center;
		min-width: 22px;
		height: 22px;
		margin-left: auto;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
		font-family: var(--font-display);
		font-size: var(--pix-2);
	}

	.ab-name {
		font-size: 0.88rem;
		font-weight: 800;
		overflow-wrap: anywhere;
	}

	.ab-short {
		font-size: 0.78rem;
		font-weight: 600;
		color: var(--ink-soft);
	}

	.key {
		position: absolute;
		right: 6px;
		bottom: 4px;
		padding: 0 4px;
		font-family: var(--font-body);
		font-size: 0.66rem;
		font-weight: 800;
		background: color-mix(in srgb, var(--ink) 8%, transparent);
	}

	@media (hover: none) {
		.key {
			display: none;
		}
	}

	.aim {
		display: grid;
		gap: 6px;
		padding-top: 8px;
		border-top: 2px dashed color-mix(in srgb, var(--ink) 20%, transparent);
	}

	.aim p {
		margin: 0;
	}

	.aim-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 0 6px;
	}

	.aim-actions .btn {
		margin-block: 0 8px;
	}

	/* ----- fleets, log, controls ----- */
	.players {
		display: grid;
		gap: 10px;
	}

	.pl {
		display: grid;
		gap: 6px;
	}

	.pl-head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 8px;
	}

	.mini {
		display: grid;
		place-items: center;
		width: 22px;
		height: 22px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel);
	}

	.their-energy {
		margin-left: auto;
		padding: 1px 6px;
		background: color-mix(in srgb, var(--gold) 40%, transparent);
		font-weight: 800;
	}

	.fleet {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.fleet li {
		display: grid;
		gap: 2px;
		font-size: 0.72rem;
		font-weight: 800;
	}

	.fleet .hull {
		display: flex;
		gap: 1px;
	}

	.fleet .hull span {
		width: 9px;
		height: 8px;
		background: #9aa6b2;
		box-shadow: inset 0 -2px 0 #5f6b77;
	}

	.fleet li.sunk .hull span {
		background: var(--redstone);
		box-shadow: inset 0 -2px 0 #7a1f12;
	}

	.fleet li.sunk .sname {
		text-decoration: line-through 2px;
		opacity: 0.6;
	}

	.log h3 {
		margin: 0 0 6px;
	}

	.log ol {
		display: grid;
		gap: 4px;
		margin: 0;
		padding: 0;
		list-style: none;
		font-size: 0.85rem;
		font-weight: 600;
	}

	.log li.mine {
		font-weight: 800;
	}

	.controls {
		display: grid;
		gap: 8px;
		justify-items: start;
	}

	.controls > .btn {
		margin-block: 0 8px;
	}

	.offer {
		display: grid;
		gap: 6px;
		width: 100%;
	}

	.offer p {
		margin: 0;
	}

	/* ----- the end ----- */
	.results {
		display: grid;
		gap: 10px;
		margin: 2px 12px 8px 2px;
		animation: arrive 420ms steps(4, end);
	}

	.results[data-tone] {
		color: var(--on-tone);
	}

	.results p {
		margin: 0;
	}

	.duel {
		width: 100%;
		border-collapse: collapse;
		background: color-mix(in srgb, var(--white) 70%, transparent);
		color: var(--ink);
	}

	.duel th,
	.duel td {
		padding: 6px 8px;
		text-align: left;
		font-weight: 700;
	}

	.duel thead th {
		font-size: 0.78rem;
		text-transform: uppercase;
	}

	.duel tbody th {
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.8;
	}

	.duel tr + tr td,
	.duel tr + tr th {
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
	}

	@keyframes arrive {
		0% {
			transform: translateY(12px);
			opacity: 0;
		}
		100% {
			transform: none;
			opacity: 1;
		}
	}

	.next {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 14px 18px;
		margin-top: 8px;
		padding-top: 16px;
		border-top: 2px dashed color-mix(in srgb, currentColor 30%, transparent);
	}

	.next .btn {
		margin-block: 0;
	}

	.next .waiting {
		padding: 6px 12px;
		font-weight: 700;
	}

	@media (max-width: 480px) {
		.next {
			flex-direction: column;
			align-items: stretch;
		}

		.next .btn,
		.next .waiting {
			justify-content: center;
			text-align: center;
		}
	}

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

	@media (prefers-reduced-motion: reduce) {
		.results {
			animation: none;
		}
	}
</style>
