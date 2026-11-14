<script lang="ts">
	import { tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { untrack } from 'svelte';
	import { account, api, ApiError, errorText } from '$lib/account.svelte';
	import GameShell from '$lib/games/GameShell.svelte';
	import Chat from '$lib/games/kino/Chat.svelte';
	import { KINO_HREF, KinoConnection, kinoSeats, roomHref } from '$lib/games/kino/connection.svelte';
	import Controls from '$lib/games/kino/Controls.svelte';
	import People from '$lib/games/kino/People.svelte';
	import Player from '$lib/games/kino/Player.svelte';
	import type { RoomInfo } from '$lib/games/kino/types';
	import Stat from '$lib/games/Stat.svelte';
	import CopyButton from '$lib/links/CopyButton.svelte';
	import { SECTIONS } from '$lib/nav';

	// its own tab: name, tone and icon of the section, the stage of the games without their row
	const section = SECTIONS.find((s) => s.id === 'pixel-kino')!;
	const game = { id: section.id, name: section.label, tone: section.tone ?? 'lava', icon: section.icon ?? 'screen' };
	const NAME_KEY = 'kino:name';

	let id = $state<string | null>(null);
	let conn = $state<KinoConnection | null>(null);
	/** what an invitation shows to someone without a seat */
	let info = $state<RoomInfo | null>(null);
	let problem = $state<string | null>(null);
	let name = $state('');
	let joining = $state(false);
	let joinError = $state<{ text: string; field?: string } | null>(null);
	let confirmClose = $state(false);

	const room = $derived(conn?.room ?? null);
	const host = $derived(conn?.isHost ?? false);
	const watching = $derived(room?.people.filter((p) => p.connected).length ?? 0);
	const invite = $derived(id ? `${page.url.origin}${roomHref(id)}` : '');
	const statusText = $derived(
		!room ? '–' : room.room.status === 'waiting' ? tr('Wartet', 'Waiting') : conn?.playback?.playing ? tr('Läuft', 'Playing') : tr('Pause', 'Paused')
	);

	// the room comes from ?r= (only known in the browser: the page is prerendered)
	$effect(() => {
		if (!account.ready) return;
		const rid = page.url.searchParams.get('r')?.trim().toUpperCase() ?? '';
		return untrack(() => open(rid));
	});

	function open(rid: string) {
		id = rid || null;
		conn = null;
		info = null;
		problem = null;
		if (!rid) {
			problem = tr('Hier fehlt der Code des Raums.', 'The room’s code is missing here.');
			return;
		}
		try {
			name = localStorage.getItem(NAME_KEY) ?? '';
		} catch {
			name = '';
		}
		const token = kinoSeats.get(rid);
		if (token || account.user) connect(rid, token);
		else loadInfo(rid);
		return () => conn?.disconnect();
	}

	function connect(rid: string, token: string | null) {
		const connection = new KinoConnection(rid, token);
		connection.connect();
		conn = connection;
	}

	async function loadInfo(rid: string) {
		try {
			info = await api<RoomInfo>(`kino/rooms/${encodeURIComponent(rid)}`);
		} catch (err) {
			problem = errorText(err);
		}
	}

	// no seat here (yet): the invitation; the room is gone: its reason, and the token goes
	$effect(() => {
		const c = conn;
		if (!c?.closed || !id) return;
		const rid = id;
		untrack(() => {
			kinoSeats.keep(rid, null);
			if (c.noSeat) {
				conn = null;
				loadInfo(rid);
			}
		});
	});

	async function join(event: SubmitEvent) {
		event.preventDefault();
		if (!id) return;
		joining = true;
		joinError = null;
		try {
			const body = account.user ? {} : { name: name.trim() };
			const res = await api<{ token: string }>(`kino/rooms/${encodeURIComponent(id)}/join`, body);
			if (!account.user) {
				try {
					localStorage.setItem(NAME_KEY, name.trim());
				} catch {
					// no storage: the name is asked again next time
				}
			}
			kinoSeats.keep(id, res.token);
			info = null;
			connect(id, res.token);
		} catch (err) {
			joinError = { text: errorText(err), field: err instanceof ApiError ? err.field : undefined };
		} finally {
			joining = false;
		}
	}

	async function leave() {
		conn?.send({ type: 'leave' });
		conn?.disconnect();
		if (id) kinoSeats.keep(id, null);
		await goto(KINO_HREF);
	}

	function closeRoom() {
		conn?.send({ type: 'close' });
		confirmClose = false;
	}
</script>

<svelte:head>
	<title>{room ? `${st(room.room.name)} · ` : ''}Pixel-Kino · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell {game} nav={false} eyebrow={room ? `${tr('Raum', 'Room')} ${room.room.id} · ${st(room.room.name)}` : 'Watch Together'} jumps={false}>
	{#snippet status()}
		{#if room}
			<Stat label={tr('Raum', 'Room')} value={room.room.id} />
			<Stat label={tr('Schauen', 'Watching')} value={watching} />
			<Stat label="Status" value={statusText} tone={conn?.playback?.playing ? 'grass' : undefined} />
		{/if}
	{/snippet}

	{#snippet aside()}
		{#if conn && room}
			<div class="side">
				<div class="connection" class:bad={conn.status !== 'open'} role="status">
					<span class="dot"></span>
					{conn.status === 'open'
						? tr('Verbunden', 'Connected')
						: conn.status === 'reconnecting'
							? tr('Verbindung weg, versuche es neu …', 'Connection lost, retrying …')
							: tr('Verbinde …', 'Connecting …')}
				</div>
				<div class="invite">
					<p class="eyebrow">{tr('Einladen', 'Invite')}</p>
					<p class="soft small">{tr(`Schick den Link an alle, die mitschauen sollen (bis ${room.room.max}).`, `Send the link to everyone who should watch along (up to ${room.room.max}).`)}</p>
					<CopyButton text={invite} label={tr('Link kopieren', 'Copy link')} />
				</div>
				<People {conn} />
				<Chat {conn} />
				<div class="exit">
					{#if host}
						{#if confirmClose}
							<p class="small">{tr('Raum für alle schließen?', 'Close the room for everyone?')}</p>
							<button class="btn small" data-tone="redstone" type="button" onclick={closeRoom}>{tr('Ja, schließen', 'Yes, close')}</button>
							<button class="btn small" type="button" onclick={() => (confirmClose = false)}>{tr('Nein', 'No')}</button>
						{:else}
							<button class="btn small" type="button" onclick={() => (confirmClose = true)}>{tr('Raum schließen', 'Close room')}</button>
						{/if}
					{/if}
					<button class="btn small" type="button" onclick={leave}>{tr('Raum verlassen', 'Leave room')}</button>
					{#if host}<p class="soft small hint">{tr('Verlässt du den Raum, wird jemand anderes Host.', 'If you leave the room, someone else becomes host.')}</p>{/if}
				</div>
			</div>
		{/if}
	{/snippet}

	<div class="watch">
		{#if problem}
			<div class="box flat note" role="alert">
				<p>{problem}</p>
				<a class="btn small" href={KINO_HREF}>{tr('Zum Pixel-Kino', 'To Pixel-Kino')}</a>
			</div>
		{:else if conn?.closed && !conn.noSeat}
			<div class="box flat note" role="status">
				<p><strong>{conn.closed}</strong></p>
				<a class="btn small" data-tone={game.tone} href={KINO_HREF}>{tr('Zum Pixel-Kino', 'To Pixel-Kino')}</a>
			</div>
		{:else if info}
			{@render invitation(info)}
		{:else if conn && room && conn.playback}
			<Player {conn} />
			<Controls {conn} />
			{#if conn.error}<p class="toast" role="alert">{conn.error}</p>{/if}
		{:else}
			<div class="skeleton screen-skel" aria-busy="true"></div>
		{/if}
	</div>
</GameShell>

{#snippet invitation(invite: RoomInfo)}
	<section class="box invitation" aria-labelledby="invite-h">
		<p class="eyebrow">{tr('Einladung ins Pixel-Kino', 'Invitation to Pixel-Kino')}</p>
		<h2 id="invite-h" class="h3">{invite.name}</h2>
		<p class="soft">
			{invite.host ? tr(`${invite.host} ist Host`, `${invite.host} is host`) : tr('Gerade ohne Host', 'No host right now')} · {tr(
				`${invite.count} von ${invite.max} im Raum`,
				`${invite.count} of ${invite.max} in the room`
			)}
		</p>
		{#if invite.count >= invite.max}
			<p class="error">{tr('Der Raum ist voll.', 'The room is full.')}</p>
		{:else}
			<form class="form" onsubmit={join}>
				{#if account.user}
					<p>{tr('Du schaust als', 'You watch as')} <strong>{account.user.name}</strong>{tr(' mit', '')}.</p>
				{:else}
					<label class="field">
						<span>{tr('Dein Name', 'Your name')}</span>
						<input class="input" bind:value={name} minlength="2" maxlength="16" autocomplete="nickname" required aria-invalid={joinError?.field === 'name'} />
					</label>
					<p class="soft small">
					{tr('Ohne Konto: dein Name gilt nur für diesen Raum.', 'Without an account your name only counts for this room.')}
					<a href="/account/">{tr('Anmelden', 'Sign in')}</a>
				</p>
				{/if}
				{#if joinError}<p class="error" role="alert">{joinError.text}</p>{/if}
				<button class="btn" data-tone={game.tone} disabled={joining || (!account.user && name.trim().length < 2)}>{tr('Beitreten', 'Join')}</button>
			</form>
		{/if}
	</section>
{/snippet}

<style>
	.watch {
		display: grid;
		gap: 14px;
		width: 100%;
		min-width: 0;
	}

	.screen-skel {
		width: min(100%, calc(var(--room, 70vh) * 16 / 9));
		aspect-ratio: 16 / 9;
		margin-inline: auto;
	}

	.side {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 18px;
	}

	.connection {
		display: flex;
		align-items: center;
		gap: 8px;
		font-size: 0.85rem;
		font-weight: 750;
	}

	.dot {
		width: 10px;
		height: 10px;
		background: var(--grass);
		box-shadow: 0 0 0 2px var(--line);
	}

	.bad .dot {
		background: var(--gold);
		animation: pulse 1.2s var(--ease) infinite;
	}

	.invite {
		display: grid;
		gap: 6px;
		justify-items: start;
	}

	.invite p {
		margin: 0;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
	}

	.exit {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 6px;
	}

	.exit .hint {
		font-weight: 500;
	}

	.exit p {
		flex-basis: 100%;
		margin: 0;
		font-weight: 700;
	}

	.exit .btn {
		margin-block: 0;
	}

	.note {
		display: grid;
		gap: 12px;
		justify-items: start;
		max-width: 560px;
		margin-inline: auto;
		background: var(--white);
		color: var(--ink);
	}

	.note p {
		margin: 0;
	}

	.invitation {
		display: grid;
		gap: 12px;
		width: min(100%, 520px);
		margin-inline: auto;
	}

	.invitation h2,
	.invitation p {
		margin: 0;
	}

	.form {
		display: grid;
		gap: 12px;
	}

	.field {
		display: grid;
		gap: 6px;
		font-weight: 700;
	}

	.field .input {
		width: calc(100% - var(--px) * 2);
	}

	.btn {
		justify-self: start;
	}

	.btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.input[aria-invalid='true'] {
		box-shadow: var(--outline), 0 0 0 calc(var(--px) + 3px) var(--redstone);
	}

	.error,
	.toast {
		margin: 0;
		padding: 10px 12px;
		font-weight: 700;
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		color: var(--ink);
		box-shadow: inset 4px 0 0 var(--redstone);
	}

	.toast {
		width: min(100%, calc(var(--room, 70vh) * 16 / 9));
		margin-inline: auto;
	}
</style>
