<script lang="ts">
	import { tr } from '$lib/i18n';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import { PaschConnection, paschSeats, playHref, tournamentHref } from '$lib/games/pasch/connection.svelte';
	import Celebration from '$lib/games/pasch/Celebration.svelte';
	import DiceTray, { rollDuration } from '$lib/games/pasch/DiceTray.svelte';
	import Die from '$lib/games/pasch/Die.svelte';
	import ScoreSheet from '$lib/games/pasch/ScoreSheet.svelte';
	import { BOX_COUNT, BOXES, compare, OUT_TEXT, OUT_TEXT_YOU } from '$lib/games/pasch/sheet';
	import { isMuted, setMuted, sounds } from '$lib/games/pasch/sounds';
	import type { Box, GameView, LobbyInfo, PlayerView } from '$lib/games/pasch/types';
	import Stat from '$lib/games/Stat.svelte';
	import Switch from '$lib/games/Switch.svelte';
	import StakePicker from '$lib/gamecenter/StakePicker.svelte';
	import { coins } from '$lib/gamecenter/texts';

	const game = getGame('pixel-pasch')!;
	const NAME_KEY = 'pasch:name';

	let id = $state<string | null>(null);
	let conn = $state<PaschConnection | null>(null);
	/** what an invitation shows to someone without a seat */
	let info = $state<LobbyInfo | null>(null);
	let problem = $state<string | null>(null);
	/** a finished game that is no longer live, from /api/pasch/games/<id> */
	let past = $state<GameView | null>(null);
	let name = $state('');
	let joining = $state(false);
	let joinError = $state<string | null>(null);
	let now = $state(0);
	let muted = $state(false);
	let copied = $state(false);
	let confirmLeave = $state(false);
	let confirmRemove = $state<number | null>(null);
	/** the dice thrown just now (a new key animates them) */
	let roll = $state<{ key: number; dice: number[] }>({ key: 0, dice: [] });
	/** the own choice of held dice while it is the own turn (sent along, the server echoes it) */
	let held = $state([false, false, false, false, false]);
	let heldKey = '';
	/** the Pixel-Pasch party: a new key starts it, after the dice have landed */
	let party = $state({ key: 0, text: '' });
	/** read out for screen readers */
	let cheer = $state<string | null>(null);
	let cheerTimer: ReturnType<typeof setTimeout> | undefined;
	let hurried = 0;
	/** a roll was sent and its result has not landed yet (answer plus the dice tumbling): no second one */
	let rollBusy = $state(false);
	let rollTimer: ReturnType<typeof setTimeout> | undefined;
	/** the dice stop one after the other, like the slot machine's reels (the player's choice, kept in this browser) */
	const ONE_BY_ONE = 'pasch:one-by-one';
	let oneByOne = $state(false);
	$effect(() => {
		try {
			oneByOne = localStorage.getItem(ONE_BY_ONE) === '1';
		} catch {
			// no storage: off
		}
	});
	function setOneByOne(on: boolean) {
		oneByOne = on;
		try {
			localStorage.setItem(ONE_BY_ONE, on ? '1' : '0');
		} catch {
			// kept for this page only
		}
	}

	const view = $derived(past ?? conn?.game ?? null);
	const lobby = $derived(past ? null : (conn?.lobby ?? null));
	const me = $derived(view?.you ?? null);
	const active = $derived(view?.status === 'active' && !past);
	const mover = $derived<PlayerView | null>(view && view.turn !== null ? view.players[view.turn] : null);
	const mine = $derived<PlayerView | null>(view && me !== null ? view.players[me] : null);
	const myTurn = $derived(active && me !== null && view?.turn === me && !mine?.out);
	const playPhase = $derived(view?.phase === 'play');
	const canHold = $derived(myTurn && playPhase && !!view && view.rolls >= 1 && view.rolls < 3);
	const canRoll = $derived(
		myTurn && playPhase && !rollBusy && !!view && view.rollsLeft > 0 && !(view.rolls > 0 && held.every(Boolean))
	);
	const since = $derived(now && conn ? Math.max(0, now - conn.at) : 0);
	const turnLeft = $derived(view?.turnLeft != null ? Math.max(0, view.turnLeft - since) : null);
	const grace = $derived(view?.grace != null ? Math.max(0, view.grace - since) : null);
	const ranking = $derived(view ? [...view.players].sort((a, b) => (a.place ?? 99) - (b.place ?? 99) || b.total - a.total) : []);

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
		// a new game (also the next round on this page): nothing of the last one may play again
		clearTimeout(cheerTimer);
		clearTimeout(rollTimer);
		party = { key: 0, text: '' };
		roll = { key: 0, dice: [] };
		cheer = null;
		rollBusy = false;
		if (!gid) {
			problem = tr('Hier fehlt der Code des Spiels.', 'The game’s code is missing here.');
			return;
		}
		try {
			name = localStorage.getItem(NAME_KEY) ?? '';
		} catch {
			name = '';
		}
		const token = paschSeats.get(gid);
		if (token || account.user) connect(gid, token);
		else loadInfo(gid);
		return () => conn?.disconnect();
	}

	function connect(gid: string, token: string | null) {
		const connection = new PaschConnection(gid, token);
		connection.onGame = onGame;
		connection.onRematch = (next) => {
			const seat = paschSeats.get(gid);
			if (seat) paschSeats.keep(next, seat);
			goto(playHref(next));
		};
		connection.connect();
		conn = connection;
	}

	async function loadInfo(gid: string) {
		try {
			info = await api<LobbyInfo>(`pasch/lobbies/${encodeURIComponent(gid)}`);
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
			const token = paschSeats.get(gid);
			api<{ game: GameView }>(`pasch/games/${encodeURIComponent(gid)}`, undefined, token ? { 'x-pasch-token': token } : {})
				.then((res) => (past = res.game))
				.catch((err) => (problem = errorText(err)));
		} else if (c.gone) {
			paschSeats.keep(gid, null); // closed for good: a reload or an old link doesn't bring it back
		} else if (!c.game && !c.lobby && !c.seated) {
			untrack(() => loadInfo(gid));
		}
	});

	// countdowns tick in the browser between two states of the server
	$effect(() => {
		if (!active) return;
		now = performance.now();
		const timer = setInterval(() => (now = performance.now()), 250);
		return () => clearInterval(timer);
	});

	// a short warning before the own turn time runs out (tournaments)
	$effect(() => {
		if (!myTurn || turnLeft === null) return;
		const mark = turnLeft <= 10_000 ? 2 : turnLeft <= 30_000 ? 1 : 0;
		if (mark > hurried) sounds.hurry();
		hurried = mark;
	});

	// the held dice follow the server, except for the own clicks within a roll
	$effect(() => {
		const v = view;
		if (!v) return;
		const key = `${v.id}:${v.version}:${v.turn}`;
		untrack(() => {
			if (key !== heldKey || !myTurn) {
				held = [...v.held];
				heldKey = key;
			}
		});
	});

	function onGame(next: GameView, previous: GameView | null) {
		const { thrown, changes } = compare(previous, next);
		if (thrown.length) roll = { key: roll.key + 1, dice: thrown };
		// how long these dice tumble (DiceTray), one by one or all at once
		const tumble = rollDuration(thrown.length, oneByOne);
		// the own roll has landed: the button comes back once the dice lie still
		if (rollBusy && next.version !== previous?.version) {
			clearTimeout(rollTimer);
			rollTimer = setTimeout(() => (rollBusy = false), changes.includes('roll') ? tumble : 0);
		}
		if (changes.includes('start')) sounds.start();
		if (changes.includes('roll') || changes.includes('tiebreak')) sounds.roll();
		if (changes.includes('fiveKind')) {
			// whoever threw them: the player to move, or the last thrower of a Stechen
			const seat = changes.includes('tiebreak') ? (next.last?.seat ?? null) : next.turn;
			const who = seat !== null ? next.players[seat]?.name : null;
			const text = seat === next.you ? tr('Pixel-Pasch!', 'Pixel-Pasch!') : tr(`Pixel-Pasch für ${who}!`, `Pixel-Pasch for ${who}!`);
			clearTimeout(cheerTimer);
			// after the roll animation, so the five faces are there
			cheerTimer = setTimeout(() => {
				sounds.fiveKind();
				party = { key: party.key + 1, text };
				// the own Pixel-Pasch paid coins: ask for the news now (the toast, the balance)
				if (seat === next.you) dispatchEvent(new CustomEvent('gc:refresh'));
				cheer = text;
				cheerTimer = setTimeout(() => (cheer = null), 2400);
			}, tumble + 30);
		}
		if (changes.includes('score')) sounds.score();
		if (changes.includes('out')) sounds.out();
		if (changes.includes('yourTurn')) {
			sounds.yourTurn();
			hurried = 0;
		}
		if (changes.includes('end')) {
			confirmLeave = false;
			const place = next.you !== null ? next.players[next.you].place : null;
			if (next.status !== 'finished') sounds.end();
			else if (place === 1) sounds.win();
			else if (place !== null && next.players.length > 1 && place === next.players.length) sounds.loss();
			else sounds.end();
		}
	}

	async function join(event: SubmitEvent) {
		event.preventDefault();
		if (!id) return;
		joining = true;
		joinError = null;
		try {
			const seat = await api<{ token: string }>(`pasch/lobbies/${encodeURIComponent(id)}/join`, { name: account.user ? null : name });
			paschSeats.keep(id, seat.token);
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

	function toggle(i: number) {
		if (!canHold) return;
		held[i] = !held[i];
		sounds.hold();
		send('hold', { held: [...held] });
	}

	function rollDice() {
		if (!canRoll || !conn) return;
		rollBusy = true;
		clearTimeout(rollTimer);
		// no answer (a dropped connection): the button comes back after a while
		rollTimer = setTimeout(() => (rollBusy = false), 3000);
		conn.roll([...held]);
	}

	// a refused roll (the server's answer is an error, no new state): free again at once
	$effect(() => {
		if (conn?.error && rollBusy) {
			clearTimeout(rollTimer);
			rollBusy = false;
		}
	});

	function enter(box: Box) {
		if (myTurn && playPhase) conn?.score(box);
	}

	async function leaveLobby() {
		send('leave');
		if (id) paschSeats.keep(id, null);
		await goto('/games/pixel-pasch/');
	}

	function leaveGame() {
		send('leave');
		confirmLeave = false;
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
		if (!myTurn || event.ctrlKey || event.metaKey || event.altKey) return;
		if ((event.target as HTMLElement).closest('input, select, textarea')) return;
		if (playPhase && /^[1-5]$/.test(event.key) && canHold) {
			event.preventDefault();
			toggle(Number(event.key) - 1);
		} else if (event.key === 'r' || event.key === 'R') {
			event.preventDefault();
			if (playPhase) rollDice();
			else conn?.tiebreak();
		}
	}

	const seconds = (ms: number) => {
		const s = Math.ceil(ms / 1000);
		return s >= 60 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}` : `${s} s`;
	};

	function headline(v: GameView): string {
		if (v.status === 'aborted') return tr('Spiel abgebrochen', 'Game aborted');
		if (v.players.length === 1) return tr(`${v.players[0].total} Punkte`, `${v.players[0].total} points`);
		const first = v.players.filter((p) => p.place === 1);
		if (first.length > 1) return tr(`Gleichstand: ${first.map((p) => p.name).join(' und ')}`, `Tie: ${first.map((p) => p.name).join(' and ')}`);
		if (first[0]?.seat === v.you) return tr('Du gewinnst!', 'You win!');
		return tr(`${first[0]?.name ?? '?'} gewinnt`, `${first[0]?.name ?? '?'} wins`);
	}

	const lastText = (v: GameView) => {
		const l = v.last;
		if (!l) return null;
		const you = l.seat === v.you;
		const who = you ? tr('Du', 'You') : v.players[l.seat]?.name;
		// the verb for "you" or for someone else
		const verb = (forYou: string, forThem: string) => (you ? forYou : forThem);
		if (l.out) return `${v.players[l.seat]?.name} ${OUT_TEXT[l.out]}.`;
		if (l.tiebreak !== undefined)
			return tr(`${who} ${verb('wirfst', 'wirft')} im Stechen ${l.tiebreak}.`, `${who} ${verb('roll', 'rolls')} ${l.tiebreak} in the tiebreak.`);
		if (l.box) {
			const box = BOXES[l.box].name;
			const bonus = l.bonus ? tr(' + 50 Pixel-Pasch-Bonus', ' + 50 Pixel-Pasch bonus') : '';
			return l.points
				? tr(`${who} ${verb('trägst', 'trägt')} ${box} ein: ${l.points}${bonus}.`, `${who} ${verb('score', 'scores')} ${box}: ${l.points}${bonus}.`)
				: tr(`${who} ${verb('streichst', 'streicht')} ${box}.`, `${who} ${verb('cross out', 'crosses out')} ${box}.`);
		}
		return null;
	};
</script>

<svelte:window {onkeydown} />

<svelte:head>
	<title>{myTurn ? tr('● Du bist dran · ', '● Your turn · ') : ''}Pixel-Pasch · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell
	{game}
	eyebrow={view
		? view.mode === 'tournament'
			? tr('Turnierspiel', 'Tournament game')
			: view.players.length === 1
				? tr('Allein', 'Alone')
				: tr(`${view.players.length} Spieler`, `${view.players.length} players`)
		: lobby
			? `Lobby ${lobby.id}`
			: tr('Würfeln mit Freunden', 'Dice with friends')}
	jumps={false}
>
	{#snippet status()}
		{#if view && active}
			<Stat label={tr('Runde', 'Round')} value="{view.round}/{BOX_COUNT}" />
			{#if view.stake}<Stat label="Pot" value={coins(view.pot ?? view.stake * view.players.length)} tone="gold" />{/if}
			{#if turnLeft !== null && (view?.mode === 'tournament' || turnLeft <= 60_000)}<Stat label={tr('Zugzeit', 'Turn time')} value={seconds(turnLeft)} tone={turnLeft <= 30_000 ? 'redstone' : undefined} />{/if}
		{/if}
		<MediaToggle kind="sound" on={!muted} onclick={toggleSound} />
	{/snippet}

	<div class="play">
		{#if problem}
			<div class="box flat note" role="alert">
				<p class="strong">{problem}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-pasch/">{tr('Zur Pixel-Pasch-Übersicht', 'To the Pixel-Pasch overview')}</a>
			</div>
		{:else if info && !view && !lobby}
			{@render invitation(info)}
		{:else if conn?.closed && !view && !lobby && !info}
			<div class="box flat note" role="alert">
				<p class="strong">{conn.closed}</p>
				<a class="btn small" data-tone={game.tone} href="/games/pixel-pasch/">{tr('Zur Pixel-Pasch-Übersicht', 'To the Pixel-Pasch overview')}</a>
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
	<section class="box panel">
		{#if invite.status === 'open'}
			<p class="eyebrow">{tr('Einladung', 'Invitation')}</p>
			<h2 class="title">{tr(`${invite.host} lädt dich zu Pixel-Pasch ein`, `${invite.host} invites you to Pixel-Pasch`)}</h2>
			<p class="soft">
				{tr('Am Tisch:', 'At the table:')}
				{invite.players?.join(', ')} · {invite.players?.length}
				{tr('von', 'of')}
				{invite.max}
			</p>
			{#if invite.stake}
				<p class="stake-note">
					{invite.stake < 0
						? tr('Hier wird um einen eigenen Pot gespielt: jeder gibt, was er will.', 'This one is played for a custom pot: everyone puts in what they like.')
						: tr(`Hier wird um ${coins(invite.stake)} Coins pro Spieler gespielt.`, `This table plays for ${coins(invite.stake)} coins per player.`)}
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
					{tr('Ohne Konto spielst du als Gast. Statistik und Turniere gibt es mit', 'Without an account you play as a guest. Statistics and tournaments come with an')}
					<a href="/account/">{tr('Konto', 'account')}</a>.
				</p>
			{/if}
		{:else if invite.status === 'full'}
			<h2 class="title">{tr('Der Tisch ist voll', 'The table is full')}</h2>
			<p class="soft">{tr(`Bei ${invite.host} sitzen schon ${invite.max} Spieler.`, `${invite.max} players already sit at ${invite.host}’s table.`)}</p>
		{:else}
			<h2 class="title">{tr('Das Spiel läuft schon', 'The game is already on')}</h2>
			<p class="soft">{tr('Nur wer am Tisch sitzt, kann es sehen. Frag nach der nächsten Runde.', 'Only those at the table can see it. Ask about the next round.')}</p>
		{/if}
		<a class="btn small" href="/games/pixel-pasch/">{tr('Zur Pixel-Pasch-Übersicht', 'To the Pixel-Pasch overview')}</a>
	</section>
{/snippet}

{#snippet waitingRoom(l: NonNullable<typeof lobby>)}
	{@const host = l.you === 0}
	{@const guests = l.players.filter((p) => !p.host)}
	<section class="box panel">
		<p class="eyebrow">{tr(`Lobby · bis zu ${l.max} Spieler`, `Lobby · up to ${l.max} players`)}</p>
		<h2 class="title">
			{#if host}{guests.length ? tr('Dein Tisch', 'Your table') : tr('Warte auf Mitspieler', 'Waiting for players')}{:else}{tr(
						`Am Tisch von ${l.players[0].name}`,
						`At ${l.players[0].name}’s table`
					)}{/if}
		</h2>

		<div class="invite">
			<p class="code">Code <span class="num">{l.id}</span></p>
			<button class="btn small" data-tone={game.tone} onclick={copyInvite}>{copied ? tr('Link kopiert ✓', 'Link copied ✓') : tr('Einladungslink kopieren', 'Copy invite link')}</button>
		</div>
		{#if host}
			<Switch
				checked={l.public}
				label={tr('In der Liste offener Lobbys zeigen', 'Show in the list of open lobbies')}
				hint={tr('Mit deinem Namen und der Zahl der Plätze, bis das Spiel startet.', 'With your name and the number of seats, until the game starts.')}
				on={tr('Sichtbar', 'Visible')}
				off={tr('Privat', 'Private')}
				onchange={(on) => send('public', { public: on })}
			/>
		{/if}
		{#if host || l.stake}
			<StakePicker
				stake={l.stake}
				stakes={l.stakes}
				seats={l.players.length}
				{host}
				hasGuest={l.players.some((p) => p.guest)}
				players={l.players.map((p, i) => ({ name: p.name, pledge: p.pledge ?? 0, you: i === l.you }))}
				onchange={(stake) => send('stake', { stake })}
				onpledge={(amount) => send('pledge', { amount })}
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
			{#each { length: l.max - l.players.length }, i (i)}
				<li class="free"><span class="dot"></span><span class="soft">{tr('Platz frei', 'Seat free')}</span></li>
			{/each}
		</ul>
		<p class="soft small">
					{tr('Die Reihenfolge wird beim Start ausgelost. Auch drei Spieler oder du allein: kein Problem.', 'The order is drawn at the start. Three players or just you: no problem.')}
				</p>

		<div class="actions">
			{#if host}
				<button class="btn" data-tone="grass" disabled={!l.startable} onclick={() => send('start')}>{guests.length ? tr('Spiel starten', 'Start game') : tr('Allein spielen', 'Play alone')}</button>
				<button class="btn small" onclick={() => send('close')}>{tr('Lobby schließen', 'Close lobby')}</button>
			{:else}
				<button class="btn" data-tone={l.players[l.you].ready ? 'gold' : 'grass'} onclick={() => send('ready', { ready: !l.players[l.you].ready })}>
					{l.players[l.you].ready ? tr('Doch nicht bereit', 'Not ready after all') : tr('Bereit', 'Ready')}
				</button>
				<button class="btn small" onclick={leaveLobby}>{tr('Lobby verlassen', 'Leave lobby')}</button>
			{/if}
		</div>
		<p class="message" role="status">
			{#if conn?.status === 'reconnecting'}{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}{:else if conn?.error}{conn.error}{:else if host && !l.startable}{tr(
					'Sobald alle bereit sind, kannst du starten.',
					'As soon as everyone is ready, you can start.'
				)}{:else if !host && l.players[l.you].ready}{tr(`Warte, bis ${l.players[0].name} startet …`, `Waiting for ${l.players[0].name} to start …`)}{/if}
		</p>
	</section>
{/snippet}

{#snippet arena(v: GameView)}
	<div class="arena">
		<div class="table-col">
			{#if v.status !== 'active'}
				{@render results(v)}
			{:else}
				<div class="status box flat" class:mine={myTurn} role="status" aria-live="polite">
					{#if conn?.status === 'reconnecting'}
						<p class="strong warn">{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}</p>
						<p class="soft">{tr('Dein Platz bleibt frei, solange du schnell zurück bist.', 'Your seat stays free as long as you’re back quickly.')}</p>
					{:else if mine?.out}
						<p class="strong">{tr('Du bist raus', 'You’re out')}</p>
						<p class="soft">{tr('Du', 'You')} {OUT_TEXT_YOU[mine.out]}. {tr('Die anderen spielen weiter.', 'The others play on.')}</p>
					{:else if v.phase === 'tiebreak'}
						<p class="strong">
							{tr('Stechen', 'Tiebreak')}{myTurn ? tr(': du würfelst', ': you roll') : tr(`: ${mover?.name} würfelt`, `: ${mover?.name} rolls`)}
						</p>
						<p class="soft">{tr('Gleichstand! Einmal alle fünf Würfel, die höhere Augensumme gewinnt.', 'A tie! One roll of all five dice, the higher sum wins.')}</p>
					{:else if me === null}
						<p class="strong">{tr('Du schaust zu', 'You’re watching')}</p>
						<p class="soft">{tr(`${mover?.name} ist am Zug.`, `${mover?.name}’s turn.`)}</p>
					{:else if myTurn}
						<p class="strong">
							{v.rolls === 0
								? tr('Du bist dran: würfeln!', 'Your turn: roll!')
								: v.rollsLeft
									? tr('Halten, nochmal würfeln oder eintragen', 'Hold, roll again or score')
									: tr('Trag die Würfel in ein Feld ein', 'Score the dice in a box')}
						</p>
						<p class="soft">
							{v.rolls === 0
								? tr('Der erste Wurf wirft alle fünf Würfel.', 'The first roll throws all five dice.')
								: tr(
										`Noch ${v.rollsLeft} ${v.rollsLeft === 1 ? 'Wurf' : 'Würfe'}. Tippe Würfel an, um sie zu halten.`,
										`${v.rollsLeft} ${v.rollsLeft === 1 ? 'roll' : 'rolls'} left. Tap dice to hold them.`
									)}
						</p>
					{:else}
						<p class="strong">{tr(`${mover?.name} ist am Zug`, `${mover?.name}’s turn`)}</p>
						<p class="soft">{v.rolls ? tr(`${v.rolls}. Wurf`, `roll ${v.rolls}`) : tr('würfelt gleich …', 'about to roll …')}</p>
					{/if}
					{#if grace !== null && mover && !myTurn}
						<p class="warn small">
							{tr(
								`${mover.name} ist nicht verbunden. Ohne Rückkehr scheidet ${mover.name} in ${seconds(grace)} aus.`,
								`${mover.name} is not connected. Without coming back, ${mover.name} is out in ${seconds(grace)}.`
							)}
						</p>
					{/if}
					{#if turnLeft !== null && myTurn && turnLeft <= 30_000}
						<p class="warn small">{view?.mode === 'tournament' ? tr(`Noch ${seconds(turnLeft)}, sonst ist das Spiel verloren.`, `${seconds(turnLeft)} left, or the game is lost.`) : tr(`Noch ${seconds(turnLeft)}, sonst bist du raus.`, `${seconds(turnLeft)} left, or you’re out.`)}</p>
					{/if}
					{#if conn?.error}<p class="error">{conn.error}</p>{/if}
				</div>
			{/if}

			{#if v.status === 'active'}
				<div class="tablecloth" class:mine={myTurn}>
					<Celebration key={party.key} text={party.text} />
					{#if cheer}<p class="visually-hidden" role="status">{cheer}</p>{/if}
					<DiceTray
						dice={v.dice}
						held={myTurn ? held : v.held}
						{roll}
						cheer={party.key}
						{oneByOne}
						onland={(k, last) => sounds.land(k, last)}
						ontoggle={canHold ? toggle : undefined}
					/>
					{#if active && v.phase === 'play'}
						<div class="roll-row">
							{#if myTurn}
								<button class="btn" data-tone="grass" disabled={!canRoll} onclick={rollDice}>{v.rolls === 0 ? tr('Würfeln', 'Roll') : tr('Nochmal würfeln', 'Roll again')}</button>
							{/if}
							<span class="rolls" aria-label={tr(`${v.rollsLeft} von 3 Würfen übrig`, `${v.rollsLeft} of 3 rolls left`)}>
								{#each { length: 3 }, i (i)}<span class="pip" class:used={i >= v.rollsLeft}></span>{/each}
							</span>
						</div>
						{#if myTurn}
							<p class="keys">
								{tr('Tasten:', 'Keys:')} <kbd>1</kbd>–<kbd>5</kbd> {tr('halten,', 'hold,')} <kbd>R</kbd> {tr('würfeln', 'roll')}
							</p>
						{/if}
					{:else if active && v.phase === 'tiebreak' && myTurn}
						<div class="roll-row">
							<button class="btn" data-tone="gold" onclick={() => conn?.tiebreak()}>{tr('Im Stechen würfeln', 'Roll in the tiebreak')}</button>
						</div>
					{/if}
					<div class="one-by-one">
						<Switch
							checked={oneByOne}
							label={tr('Würfel nacheinander fallen lassen', 'Let the dice fall one by one')}
							on={tr('An', 'On')}
							off={tr('Aus', 'Off')}
							onchange={setOneByOne}
						/>
					</div>
				</div>
			{/if}

			{#if v.tiebreak}
				<section class="box flat tiebreak" aria-labelledby="tb-h">
					<h3 id="tb-h" class="eyebrow">{tr('Stechen', 'Tiebreak')}</h3>
					<ol>
						{#each v.tiebreak as round, r (r)}
							<li>
								<span class="soft">{tr('Runde', 'Round')} {r + 1}</span>
								{#each round as dice, seat (seat)}
									{#if !v.players[seat].out}
										<span class="throw">
											<strong>{v.players[seat].name}</strong>
											{#if dice}
												<span class="minis">{#each dice as d, k (k)}<Die value={d} small index={k} />{/each}</span>
												<span class="num">{dice.reduce((a, b) => a + b, 0)}</span>
											{:else}<span class="soft">…</span>{/if}
										</span>
									{/if}
								{/each}
							</li>
						{/each}
					</ol>
				</section>
			{/if}

			{#if lastText(v)}<p class="last soft">{lastText(v)}</p>{/if}

			{#if active && me !== null && !mine?.out}
				<div class="controls">
					{#if confirmLeave}
						<div class="offer box flat" data-tone="redstone">
							<p class="strong">{tr('Wirklich aufhören?', 'Really stop?')}</p>
							<p class="small">
										{v.mode === 'tournament'
											? tr('Dann verlierst du dieses Turnierspiel.', 'Then you lose this tournament game.')
											: tr('Dein Zettel bleibt stehen, du landest hinter allen, die zu Ende spielen.', 'Your sheet stays, you end up behind everyone who plays to the end.')}
									</p>
							<div class="actions">
								<button class="btn small" data-tone="redstone" onclick={leaveGame}>{tr('Ja, aufhören', 'Yes, stop')}</button>
								<button class="btn small" onclick={() => (confirmLeave = false)}>{tr('Weiterspielen', 'Keep playing')}</button>
							</div>
						</div>
					{:else}
						<button class="btn small" onclick={() => (confirmLeave = true)}>{tr('Spiel verlassen', 'Leave game')}</button>
					{/if}
					{#if v.mode === 'casual' && v.host === me && v.players.length > 1}
						{@const removable = v.players.filter((p) => p.seat !== me && !p.out)}
						{#if removable.length}
							<details class="host-tools">
								<summary>{tr('Host: Spieler herausnehmen', 'Host: remove players')}</summary>
								<p class="soft small">
									{tr(
										'Für alle, die nicht mehr da sind. Wer nicht verbunden ist und am Zug wäre, scheidet nach 90 Sekunden ohnehin aus.',
										'For everyone who isn’t there anymore. Whoever is disconnected and on turn is out after 90 seconds anyway.'
									)}
								</p>
								<ul>
									{#each removable as p (p.seat)}
										<li>
											<span class="dot" class:on={p.connected}></span>
											{p.name}
											{#if confirmRemove === p.seat}
												<button class="link" onclick={() => { send('remove', { seat: p.seat }); confirmRemove = null; }}>{tr('Wirklich herausnehmen', 'Really remove')}</button>
											{:else}
												<button class="link" onclick={() => (confirmRemove = p.seat)}>{tr('Herausnehmen', 'Remove')}</button>
											{/if}
										</li>
									{/each}
								</ul>
							</details>
						{/if}
					{/if}
				</div>
			{/if}
		</div>

		<div class="sheet-col">
			<ScoreSheet
				players={v.players}
				turn={active ? v.turn : null}
				you={me}
				options={active && playPhase ? v.options : null}
				canScore={myTurn && playPhase && v.rolls > 0}
				last={v.last}
				onscore={enter}
			/>
			{#if v.mode === 'tournament' && v.tournament}<a class="btn small" href={tournamentHref(v.tournament)}>{tr('Zum Turnier', 'To the tournament')}</a>{/if}
		</div>
	</div>
{/snippet}

{#snippet results(v: GameView)}
	{@const won = v.you !== null && v.players[v.you].place === 1 && v.players.length > 1}
	<section class="box results" data-tone={won ? 'gold' : undefined} aria-labelledby="result-h">
		<p class="eyebrow">{v.status === 'aborted'
				? tr('Ohne Ergebnis', 'No result')
				: v.reason === 'forfeit'
					? tr('Vorzeitig beendet', 'Ended early')
					: tr('Endstand', 'Final score')}</p>
		<h2 id="result-h" class="title">{headline(v)}</h2>
		{#if v.status === 'finished'}
			<ol class="ranking">
				{#each ranking as p (p.seat)}
					<li class:me={p.seat === v.you}>
						<span class="medal num" data-place={p.place}>{p.place}</span>
						<span class="rname">{p.name}{p.out ? ` · ${OUT_TEXT[p.out]}` : ''}</span>
						<span class="num">{p.total}</span>
					</li>
				{/each}
			</ol>
		{/if}
		<!-- what comes next: the main way on first and large, the way back small beside it -->
		<div class="next">
			{#if v.mode === 'casual' && !past}
				{#if v.host === v.you}
					<button class="btn" data-tone="grass" onclick={() => send('rematch')}>{v.rematch ? tr('Zur neuen Runde', 'To the new round') : tr('Neue Runde', 'New round')}</button>
				{:else if v.rematch}
					<a class="btn" data-tone="grass" href={playHref(v.rematch)}>{tr('Zur neuen Runde', 'To the new round')}</a>
				{:else}
					<span class="chip waiting">
						{tr(
							`Neue Runde startet ${v.host !== null ? v.players[v.host].name : 'der Host'}`,
							`${v.host !== null ? v.players[v.host].name : 'The host'} starts the new round`
						)}
					</span>
				{/if}
			{/if}
			{#if v.tournament}<a class="btn" data-tone="grass" href={tournamentHref(v.tournament)}>{tr('Zum Turnier', 'To the tournament')}</a>{/if}
			<a class="btn small" href="/games/pixel-pasch/">{tr('Zur Übersicht', 'To the overview')}</a>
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

	/* the player's choice how the dice fall, small below the table */
	.one-by-one {
		display: flex;
		justify-content: center;
		margin-top: 10px;
		font-size: 0.85rem;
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

	/* ----- the game: dice on the left, the sheet on the right (below on phones) ----- */
	.arena {
		display: grid;
		gap: 14px;
		width: 100%;
		max-width: 1080px;
	}

	@media (min-width: 900px) {
		.arena {
			grid-template-columns: minmax(0, 420px) minmax(0, 1fr);
			align-items: start;
			gap: 14px 28px;
		}
	}

	.table-col,
	.sheet-col {
		display: grid;
		gap: 12px;
		align-content: start;
		min-width: 0;
	}

	/* phones and tablets: one column, and the dice stay pinned below the site header while the
	   sheet scrolls under them, so rolling and entering need no scrolling back and forth */
	@media (max-width: 899px) {
		.table-col,
		.sheet-col {
			display: contents;
		}

		.sheet-col > :global(*) {
			order: 1;
		}

		.last,
		.controls {
			order: 2;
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

	/* the table the dice lie on: light paper by day, the night screen in the dark theme (like Snake) */
	.tablecloth {
		--table-bg: color-mix(in srgb, var(--paper-2) 75%, var(--white));
		--table-grid: rgb(0 0 0 / 0.045);
		--table-fg: var(--ink);
		--table-faint: rgb(22 18 15 / 0.3);
		--die-slot: rgb(22 18 15 / 0.22);
		position: relative;
		display: grid;
		justify-items: center;
		background:
			linear-gradient(90deg, var(--table-grid) 2px, transparent 0) 0 0 / 12px 12px,
			linear-gradient(var(--table-grid) 2px, transparent 0) 0 0 / 12px 12px,
			var(--table-bg);
		color: var(--table-fg);
		box-shadow: var(--outline), var(--drop);
		margin: 4px 12px 12px 4px;
		padding-bottom: 12px;
	}

	@media (prefers-color-scheme: dark) {
		:global(:root:not([data-theme='light'])) .tablecloth {
			--table-bg: var(--night);
			--table-grid: rgb(255 255 255 / 0.04);
			--table-fg: var(--night-fg);
			--table-faint: rgb(255 246 224 / 0.35);
			--die-slot: rgb(255 246 224 / 0.28);
		}
	}

	:global(:root[data-theme='dark']) .tablecloth {
		--table-bg: var(--night);
		--table-grid: rgb(255 255 255 / 0.04);
		--table-fg: var(--night-fg);
		--table-faint: rgb(255 246 224 / 0.35);
		--die-slot: rgb(255 246 224 / 0.28);
	}

	/* (after the rule above, so sticky wins over relative) */
	@media (max-width: 899px) {
		.tablecloth {
			position: sticky;
			top: calc(var(--header-h) + 6px);
			z-index: 5;
			padding-bottom: 4px;
		}

		.tablecloth :global(.tray) {
			padding-block: 18px 10px;
		}
	}

	.tablecloth.mine {
		box-shadow:
			var(--outline),
			var(--drop),
			inset 0 0 0 3px var(--grass);
	}

	.roll-row {
		display: flex;
		align-items: center;
		gap: 14px;
	}

	.roll-row .btn {
		margin-block: 0 12px;
	}

	.rolls {
		display: flex;
		gap: 6px;
		margin-bottom: 8px;
	}

	.rolls .pip {
		width: 12px;
		height: 12px;
		background: var(--gold);
		box-shadow: 0 0 0 2px #16120f;
	}

	.rolls .pip.used {
		background: transparent;
		box-shadow: inset 0 0 0 2px var(--table-faint);
	}

	.keys {
		margin: 0;
		font-size: 0.78rem;
		font-weight: 700;
		opacity: 0.75;
	}

	@media (hover: none) {
		.keys {
			display: none;
		}
	}

	kbd {
		padding: 1px 5px;
		background: color-mix(in srgb, var(--table-fg) 12%, transparent);
		font-family: var(--font-body);
		font-weight: 800;
	}

	.tiebreak ol {
		display: grid;
		gap: 8px;
		margin: 6px 0 0;
		padding: 0;
		list-style: none;
	}

	.tiebreak li {
		display: grid;
		gap: 4px;
		font-weight: 700;
	}

	.tiebreak h3 {
		margin: 0;
	}

	.throw {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 10px;
	}

	.minis {
		display: inline-flex;
		gap: 2px;
	}

	.last {
		margin: 0 4px;
		font-weight: 700;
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

	.host-tools {
		font-weight: 600;
	}

	.host-tools summary {
		font-weight: 800;
		cursor: pointer;
	}

	.host-tools p {
		margin: 6px 0;
	}

	.host-tools ul {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.host-tools li {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.results {
		display: grid;
		gap: 10px;
		margin: 2px 12px 8px 2px;
	}

	.results[data-tone] {
		color: var(--on-tone);
	}

	.results p {
		margin: 0;
	}

	.ranking {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.ranking li {
		display: grid;
		grid-template-columns: 32px minmax(0, 1fr) auto;
		align-items: center;
		gap: 10px;
		padding: 6px 8px;
		background: color-mix(in srgb, var(--white) 70%, transparent);
		color: var(--ink);
		font-weight: 700;
	}

	.ranking li.me {
		box-shadow: inset 4px 0 0 var(--grass);
	}

	.medal {
		display: grid;
		place-items: center;
		height: 28px;
		background: var(--paper-2);
	}

	.medal[data-place='1'] {
		background: var(--gold);
		color: var(--on-tone);
	}

	.medal[data-place='2'] {
		background: #c9ced6;
		color: var(--on-tone);
	}

	.medal[data-place='3'] {
		background: var(--lava);
		color: var(--on-tone);
	}

	.rname {
		overflow: hidden;
		text-overflow: ellipsis;
	}

	/* the ways on after the end: set off from the ranking, room between the buttons and their shadows */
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
