<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
	import { goto } from '$app/navigation';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import { playHref, slfSeats } from '$lib/games/slf/connection.svelte';
	import type { Overview, PublicLobby, Template } from '$lib/games/slf/types';
	import Stat from '$lib/games/Stat.svelte';
	import Switch from '$lib/games/Switch.svelte';

	const game = getGame('stadt-land-fluss')!;

	let overview = $state<Overview | null>(null);
	let lobbies = $state<PublicLobby[] | null>(null);
	let templates = $state<Template[]>([]);
	let listed = $state(false);
	let code = $state('');
	let busy = $state(false);
	let error = $state<string | null>(null);

	const room = $derived(overview?.me?.room ?? null);

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		api<Overview>('slf/me')
			.then((res) => (overview = res))
			.catch((err) => (error = errorText(err)));
	});

	$effect(() => {
		api<{ templates: Template[] }>('slf/templates')
			.then((res) => (templates = res.templates))
			.catch(() => (templates = []));
	});

	// public lobbies are asked for every few seconds while the tab is visible
	$effect(() => {
		let timer: ReturnType<typeof setTimeout>;
		let stopped = false;
		async function poll() {
			if (document.visibilityState === 'visible') {
				try {
					lobbies = (await api<{ lobbies: PublicLobby[] }>('slf/lobbies')).lobbies;
				} catch {
					lobbies ??= [];
				}
			}
			if (!stopped) timer = setTimeout(poll, 5000);
		}
		poll();
		return () => {
			stopped = true;
			clearTimeout(timer);
		};
	});

	async function createLobby(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		error = null;
		try {
			const lobby = await api<{ id: string; token: string }>('slf/lobbies', { public: listed, lang: i18n.lang });
			slfSeats.keep(lobby.id, lobby.token);
			await goto(playHref(lobby.id));
		} catch (err) {
			error = errorText(err);
		} finally {
			busy = false;
		}
	}

	function joinCode(event: SubmitEvent) {
		event.preventDefault();
		const value = code.trim().toUpperCase();
		if (value) goto(playHref(value));
	}
</script>

<svelte:head>
	<title>Stadt, Land, Fluss · Games · mrxmrq</title>
	<meta name="description" content={tr(
			'Stadt, Land, Fluss online: Lobby für 2 bis 8 Spieler, Gäste ohne Konto, eigene Kategorien oder Vorlagen. Über jede Antwort stimmt ihr gemeinsam ab.',
			'Stadt, Land, Fluss online: a lobby for 2 to 8 players, guests without an account, your own categories or templates. You vote together on every answer.'
		)} />
</svelte:head>

<GameShell {game} eyebrow={tr('Wörter mit Freunden', 'Words with friends')} jumps={false} start>
	{#snippet status()}
		<Stat label={tr('Spiele laufen', 'Games running')} value={overview?.playing ?? '–'} />
		<Stat label={tr('Offene Lobbys', 'Open lobbies')} value={lobbies?.length ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">{tr('So wird gespielt', 'How it’s played')}</h2>
			<ul>
				<li>{tr('Alle bekommen denselben Buchstaben und füllen die Kategorien aus, bis die Runde endet.', 'Everyone gets the same letter and fills in the categories until the round ends.')}</li>
				<li>{tr('Danach stimmt ihr über die Antworten der anderen ab, nie über die eigenen. Wie viele Stimmen eine Antwort braucht, legt der Host vorher fest.', 'Then you vote on the others’ answers, never on your own. How many votes an answer needs is set by the host beforehand.')}</li>
				<li>{tr('Gültig und einzigartig: 10 Punkte. Gültig, aber doppelt: 5. Alles andere: 0.', 'Valid and unique: 10 points. Valid but a duplicate: 5. Anything else: 0.')}</li>
			</ul>
			<h2 class="eyebrow">Fair Play</h2>
			<p class="soft">
				{tr(
					'Der Server lost den Buchstaben, sammelt die Stimmen und rechnet jeden Punkt. Nach der Abstimmungszeit geht es immer weiter, auch wenn jemand nicht abstimmt.',
					'The server draws the letter, collects the votes and counts every point. After the voting time the game always moves on, even if someone doesn’t vote.'
				)}
			</p>
		</section>
	{/snippet}

	<div class="modes">
		{#if room}
			<div class="box flat running" data-tone="gold">
				<p>
					<strong>{room.started ? tr('Dein Spiel läuft.', 'Your game is on.') : tr('Deine Lobby ist offen.', 'Your lobby is open.')}</strong>
					<a class="btn small" data-tone="grass" href={playHref(room.id)}>{room.started ? tr('Weiterspielen', 'Continue') : tr('Zur Lobby', 'To the lobby')}</a>
				</p>
			</div>
		{/if}

		<section class="box mode" aria-labelledby="friends-h">
			<div class="mode-head">
				<h2 id="friends-h" class="h3">{tr('Mit Freunden', 'With friends')}</h2>
				<span class="chip">{tr('2 bis 8 Spieler', '2 to 8 players')}</span>
			</div>
			<p class="soft">{tr('Lobby öffnen, Regeln wählen, Link schicken. Deine Mitspieler brauchen kein Konto.', 'Open a lobby, choose the rules, send the link. The others need no account.')}</p>
			{#if account.user}
				<form class="form" onsubmit={createLobby}>
					<Switch
						bind:checked={listed}
						label={tr('In der Liste offener Lobbys zeigen', 'Show in the list of open lobbies')}
						hint={tr('Dann sieht jeder deinen Namen und kann beitreten. Sonst nur mit Code oder Link.', 'Then everyone sees your name and can join. Otherwise only with the code or link.')}
						on={tr('Sichtbar', 'Visible')}
						off={tr('Privat', 'Private')}
					/>
					<button class="btn" data-tone={game.tone} disabled={busy}>{tr('Lobby erstellen', 'Create lobby')}</button>
					{#if error}<p class="error" role="alert">{error}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">
					{tr('Zum Erstellen brauchst du ein', 'To create one you need an')} <a href="/account/">{tr('Konto', 'account')}</a>{tr(', mitspielen geht auch so.', '; joining works without.')}
				</p>
			{/if}
			<form class="form code" onsubmit={joinCode}>
				<label>
					<span>{tr('Einladungscode', 'Invite code')}</span>
					<input class="input" bind:value={code} maxlength="8" placeholder={tr('z. B. K7QH2M', 'e.g. K7QH2M')} autocomplete="off" spellcheck="false" />
				</label>
				<button class="btn small" disabled={!code.trim()}>{tr('Beitreten', 'Join')}</button>
			</form>
		</section>

		<section class="box mode" aria-labelledby="open-h">
			<div class="mode-head">
				<h2 id="open-h" class="h3">{tr('Offene Lobbys', 'Open lobbies')}</h2>
				<span class="chip">{tr('öffentlich', 'public')}</span>
			</div>
			{#if !lobbies}
				<span class="skeleton line"></span>
			{:else if !lobbies.length}
				<p class="soft">
					{tr('Gerade wartet keine öffentliche Lobby.', 'No public lobby is waiting right now.')}
					{account.user ? tr('Mach doch eine auf.', 'Why not open one?') : ''}
				</p>
			{:else}
				<ul class="lobbies">
					{#each lobbies as l (l.id)}
						<li>
							<span class="lhost"><strong>{l.host}</strong> <span class="soft">{tr(`· ${l.categories} Kategorien`, `· ${l.categories} categories`)}</span></span>
							<span class="num count" title={tr('Spieler', 'Players')}>{l.count}/{l.max}</span>
							{#if slfSeats.get(l.id)}
								<a class="btn small" data-tone={game.tone} href={playHref(l.id)}>{tr('Zurück', 'Back')}</a>
							{:else if l.status === 'full'}
								<span class="chip">{tr('voll', 'full')}</span>
							{:else}
								<a class="btn small" data-tone={game.tone} href={playHref(l.id)}>{tr('Mitspielen', 'Join')}</a>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
		</section>

		<section class="box mode" aria-labelledby="templates-h">
			<div class="mode-head">
				<h2 id="templates-h" class="h3">{tr('Vorlagen', 'Templates')}</h2>
				<span class="chip">{tr('oder ganz eigene', 'or your very own')}</span>
			</div>
			{#if !templates.length}
				<span class="skeleton line"></span>
			{:else}
				<dl class="templates">
					{#each templates as t (t.id)}
						<div>
							<dt>{i18n.lang === 'en' ? t.nameEn : t.name}</dt>
							<dd class="soft">{(i18n.lang === 'en' ? t.categoriesEn : t.categories).join(' · ')}</dd>
						</div>
					{/each}
				</dl>
			{/if}
		</section>
	</div>
</GameShell>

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

	.small:not(.btn) {
		font-size: 0.85rem;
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

	.form .input {
		margin: 2px;
	}

	.form .btn {
		margin-block: 0 8px;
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

	.lobbies {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.lobbies li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto auto;
		align-items: center;
		gap: 12px;
		padding: 8px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
	}

	.lobbies li:first-child {
		border-top: 0;
	}

	.lobbies .btn {
		margin-block: 0 8px;
	}

	.lhost {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.count {
		font-size: var(--pix-2);
	}

	.line {
		display: block;
		height: 44px;
	}

	.templates {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
		gap: 10px 16px;
		margin: 0;
	}

	dt {
		font-weight: 800;
	}

	dd {
		margin: 0;
		font-size: 0.85rem;
		font-weight: 600;
	}

	.rules ul {
		display: grid;
		gap: 10px;
		margin: 0 0 16px;
		padding-left: 1.1em;
		font-weight: 600;
	}

	.rules p {
		margin: 0;
		font-weight: 600;
	}

	/* not possible right now: clearly not clickable */
	.modes .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}
</style>
