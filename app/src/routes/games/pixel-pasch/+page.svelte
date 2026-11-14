<script lang="ts">
	import { locale, tr } from '$lib/i18n';
	import { goto } from '$app/navigation';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import { paschSeats, playHref, tournamentHref } from '$lib/games/pasch/connection.svelte';
	import type { BestRow, Overview, PublicLobby } from '$lib/games/pasch/types';
	import Stat from '$lib/games/Stat.svelte';
	import Switch from '$lib/games/Switch.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('pixel-pasch')!;

	let overview = $state<Overview | null>(null);
	let loadError = $state<string | null>(null);
	let board = $state<BestRow[] | null>(null);
	let lobbies = $state<PublicLobby[] | null>(null);

	let listed = $state(false);
	let code = $state('');
	let cupName = $state('');
	let cupCode = $state('');
	let busy = $state<string | null>(null);
	let formError = $state<Record<string, string | null>>({});

	const me = $derived(overview?.me ?? null);

	async function load() {
		try {
			overview = await api<Overview>('pasch/me');
			loadError = null;
		} catch (err) {
			loadError = errorText(err);
		}
	}

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		load();
		api<{ players: BestRow[] }>('pasch/leaderboard')
			.then((res) => (board = res.players))
			.catch(() => (board = []));
	});

	// public lobbies are asked for every few seconds while the tab is visible
	$effect(() => {
		let timer: ReturnType<typeof setTimeout>;
		let stopped = false;
		async function poll() {
			if (document.visibilityState === 'visible') {
				try {
					lobbies = (await api<{ lobbies: PublicLobby[] }>('pasch/lobbies')).lobbies;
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
		busy = 'lobby';
		formError.lobby = null;
		try {
			const lobby = await api<{ id: string; token: string }>('pasch/lobbies', { public: listed });
			paschSeats.keep(lobby.id, lobby.token);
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
			const cup = await api<{ id: string }>('pasch/tournaments', { name: cupName });
			await goto(tournamentHref(cup.id));
		} catch (err) {
			formError.cup = errorText(err);
		} finally {
			busy = null;
		}
	}

	const date = (ms: number) => new Date(ms).toLocaleDateString(locale(), { day: 'numeric', month: 'short' });
	const MEDALS = $derived([
		['1', 'gold', tr('Turniersiege', 'Tournament wins')],
		['2', 'silver', tr('Zweite Plätze', 'Second places')],
		['3', 'lava', tr('Dritte Plätze', 'Third places')]
	] as const);
</script>

<svelte:head>
	<title>Pixel-Pasch · Games · mrxmrq</title>
	<meta name="description" content={tr(
			'Pixel-Pasch, Würfeln mit Freunden: Lobbys für bis zu vier Spieler, Gäste ohne Konto, K.-o.-Turniere mit Siegertreppchen. Der Server würfelt und rechnet.',
			'Pixel-Pasch, dice with friends: lobbies for up to four players, guests without an account, knockout tournaments with a podium. The server rolls and counts.'
		)} />
</svelte:head>

<GameShell {game} eyebrow={tr('Würfeln mit Freunden', 'Dice with friends')} jumps={false} start>
	{#snippet status()}
		{#if me?.best}<Stat label={tr('Dein Bestes', 'Your best')} value={me.best} tone={game.tone} />{/if}
		<Stat label={tr('Spiele laufen', 'Games running')} value={overview?.playing ?? '–'} />
		<Stat label={tr('Offene Lobbys', 'Open lobbies')} value={lobbies?.length ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">{tr('So wird gespielt', 'How it’s played')}</h2>
			<ul>
				<li>
					{tr(
						'Bis zu dreimal würfeln, dazwischen beliebige Würfel halten. Dann ein freies Feld eintragen, notfalls mit 0.',
						'Roll up to three times, holding any dice in between. Then fill in a free box, with 0 if need be.'
					)}
				</li>
				<li>{tr('Oben zählen die passenden Augen. Ab 63 Punkten oben gibt es 35 dazu.', 'The upper section counts the matching pips. From 63 points up there you get 35 extra.')}</li>
				<li>
					{tr(
						'Jeder weitere Pixel-Pasch bringt 50 extra und ist ein Joker: zuerst in sein Feld oben, sonst in ein freies Feld unten (volle Punkte).',
						'Every further Pixel-Pasch brings 50 extra and is a joker: first into its upper box, otherwise into a free lower box (full points).'
					)}
				</li>
				<li>{tr('Nach 13 Runden gewinnt die höchste Summe; Gleichstand teilt sich den Platz.', 'After 13 rounds the highest total wins; a tie shares the place.')}</li>
			</ul>
			<h2 class="eyebrow">Fair Play</h2>
			<p class="soft">
				{tr(
					'Der Server würfelt und rechnet jeden Punkt. Wer am Zug ist und 90 Sekunden nicht verbunden ist, scheidet aus. Jeder Zug hat 5 Minuten, im Turnier 2.',
					'The server rolls and counts every point. Whoever is on turn and disconnected for 90 seconds is out. Every turn has 5 minutes, 2 in a tournament.'
				)}
			</p>
		</section>
	{/snippet}

	<div class="modes">
		{#if me && (me.active.length || me.lobby || me.tournament)}
			<div class="box flat running" data-tone="gold">
				{#each me.active as running (running.id)}
					<p>
						<strong>
							{running.mode === 'tournament' ? tr('Dein Turnierspiel', 'Your tournament game') : tr('Dein Spiel', 'Your game')}
							{tr('mit', 'with')}
							{running.players.filter((n) => n !== me.name).join(', ') || tr('dir allein', 'just you')}
							{tr('läuft.', 'is on.')}
						</strong>
						<a class="btn small" data-tone="grass" href={playHref(running.id)}>{tr('Weiterspielen', 'Continue')}</a>
					</p>
				{/each}
				{#if me.lobby}
					<p><strong>{tr('Deine Lobby ist offen.', 'Your lobby is open.')}</strong> <a class="btn small" data-tone="grass" href={playHref(me.lobby)}>{tr('Zur Lobby', 'To the lobby')}</a></p>
				{/if}
				{#if me.tournament}
					<p><strong>{tr('Du bist in einem Turnier.', 'You’re in a tournament.')}</strong> <a class="btn small" data-tone="grass" href={tournamentHref(me.tournament)}>{tr('Zum Turnier', 'To the tournament')}</a></p>
				{/if}
			</div>
		{/if}
		{#if loadError}<p class="box flat" role="alert">{loadError}</p>{/if}

		<section class="box mode" aria-labelledby="friends-h">
			<div class="mode-head">
				<h2 id="friends-h" class="h3">{tr('Mit Freunden', 'With friends')}</h2>
				<span class="chip">{tr('1 bis 4 Spieler', '1 to 4 players')}</span>
			</div>
			<p class="soft">{tr('Lobby öffnen, Link schicken, losspielen. Deine Mitspieler brauchen kein Konto.', 'Open a lobby, send the link, start playing. The others need no account.')}</p>
			{#if account.user}
				<form class="form" onsubmit={createLobby}>
					<Switch
						bind:checked={listed}
						label={tr('In der Liste offener Lobbys zeigen', 'Show in the list of open lobbies')}
						hint={tr('Dann sieht jeder deinen Namen und kann beitreten. Sonst nur mit Code oder Link.', 'Then everyone sees your name and can join. Otherwise only with the code or link.')}
						on={tr('Sichtbar', 'Visible')}
						off={tr('Privat', 'Private')}
					/>
					<button class="btn" data-tone={game.tone} disabled={busy === 'lobby'}>{tr('Lobby erstellen', 'Create lobby')}</button>
					{#if formError.lobby}<p class="error" role="alert">{formError.lobby}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">
					{tr('Zum Erstellen brauchst du ein', 'To create one you need an')} <a href="/account/">{tr('Konto', 'account')}</a>{tr(', mitspielen geht auch so.', '; joining works without.')}
				</p>
			{/if}
			<form class="form code" onsubmit={(e) => joinCode(e, 'game')}>
				<label>
					<span>{tr('Einladungscode', 'Invite code')}</span>
					<input class="input" bind:value={code} maxlength="8" placeholder="z. B. K7QH2M" autocomplete="off" spellcheck="false" />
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
							<span class="lhost"><strong>{l.host}</strong> <span class="soft">{tr('lädt ein', 'invites')}</span>{#if l.stake}<span class="soft"> · {l.stake < 0 ? tr('eigener Pot', 'custom pot') : tr(`um ${l.stake} Coins`, `for ${l.stake} coins`)}</span>{/if}</span>
							<span class="num count" title={tr('Spieler', 'Players')}>{l.count}/{l.max}</span>
							{#if paschSeats.get(l.id)}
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

		<section class="box mode" aria-labelledby="cup-h">
			<div class="mode-head">
				<h2 id="cup-h" class="h3">{tr('Turnier', 'Tournament')}</h2>
				<span class="chip">{tr('2 bis 4 Spieler', '2 to 4 players')}</span>
			</div>
			<p class="soft">
				{tr(
					'1 gegen 1 im K.-o.-System: Halbfinale, Finale und Spiel um Platz 3. Bei drei Spielern hat der ausgeloste Erste ein Freilos. Mit Tabelle und Siegertreppchen.',
					'1 against 1, knockout: semi-finals, final and a third-place match. With three players the first one drawn gets a bye. With a table and a podium.'
				)}
			</p>
			{#if me?.tournament}
				<a class="btn" data-tone="grass" href={tournamentHref(me.tournament)}>{tr('Zu deinem Turnier', 'To your tournament')}</a>
			{:else if account.user}
				<form class="form" onsubmit={createCup}>
					<label class="wide">
						<span>{tr('Name', 'Name')}</span>
						<input class="input" bind:value={cupName} required minlength="2" maxlength="40" placeholder={tr('Würfelabend', 'Dice night')} />
					</label>
					<button class="btn" data-tone={game.tone} disabled={busy === 'cup'}>{tr('Turnier erstellen', 'Create tournament')}</button>
					{#if formError.cup}<p class="error" role="alert">{formError.cup}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">
					{tr('Turniere gibt es mit', 'Tournaments come with an')} <a href="/account/">{tr('Konto', 'account')}</a>{tr(
						', damit Ergebnisse und Plätze dir gehören.',
						', so results and places belong to you.'
					)}
				</p>
			{/if}
			<form class="form code" onsubmit={(e) => joinCode(e, 'cup')}>
				<label>
					<span>{tr('Turniercode', 'Tournament code')}</span>
					<input class="input" bind:value={cupCode} maxlength="8" autocomplete="off" spellcheck="false" />
				</label>
				<button class="btn small" disabled={!cupCode.trim()}>{tr('Ansehen', 'View')}</button>
			</form>
		</section>
	</div>
</GameShell>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">{tr('Bestenliste', 'Leaderboard')}</h2>
				<p class="soft">{tr('Das beste vollständige Spiel jedes Kontos. Gleichstand: wer es zuerst geschafft hat.', 'The best complete game of every account. Tie: whoever made it first.')}</p>
			</div>
		</div>
		<div class="box ranking" use:reveal={false}>
			{#if !board}
				<span class="skeleton line"></span>
			{:else if !board.length}
				<p class="soft">{tr('Noch hat niemand ein Spiel zu Ende gewürfelt. Sei die erste Zeile!', 'Nobody has rolled a game to the end yet. Be the first row!')}</p>
			{:else}
				<table>
					<thead>
						<tr><th scope="col">#</th><th scope="col">{tr('Name', 'Name')}</th><th scope="col">{tr('Punkte', 'Points')}</th><th scope="col" class="wide-only"
								>{tr('Pixel-Pasch', 'Pixel-Pasch')}</th
							><th scope="col" class="wide-only">{tr('Am', 'On')}</th></tr>
					</thead>
					<tbody>
						{#each board as row, i (row.name)}
							<tr class:me={row.name === account.user?.name}>
								<td class="num rank" class:top={i === 0}>{i + 1}</td>
								<td>{row.name}</td>
								<td class="num">{row.total}</td>
								<td class="num wide-only">{row.fiveKinds}</td>
								<td class="wide-only">{date(row.finished_ms)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			{/if}
		</div>
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={53} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">{tr('Deine Statistik', 'Your statistics')}</h2>
				<p class="soft">{tr('Spiele, Siege, Punkte und Turnierplätze', 'Games, wins, points and tournament places')}</p>
			</div>
		</div>
		{#if me}
			<div class="profile">
				<div class="tiles">
					<div class="box tile" data-tone="gold" use:reveal>
						<span class="label">{tr('Bestes Spiel', 'Best game')}</span>
						<span class="value num">{me.best ?? '–'}</span>
						<span class="hint">{tr('vollständige Zettel', 'complete sheets')}</span>
					</div>
					<div class="box tile" use:reveal style:--i="1">
						<span class="label">{tr('Schnitt', 'Average')}</span>
						<span class="value num">{me.average === null ? '–' : me.average.toLocaleString(locale())}</span>
						<span class="hint">{tr('Punkte pro Spiel', 'points per game')}</span>
					</div>
					<div class="box tile" use:reveal style:--i="2">
						<span class="label">{tr('Spiele', 'Games')}</span>
						<span class="value num">{me.games}</span>
						<span class="hint">{tr(`${me.wins} gewonnen`, `${me.wins} won`)}{me.forfeits ? tr(`, ${me.forfeits} verlassen`, `, ${me.forfeits} left`) : ''}</span>
					</div>
					<div class="box tile" use:reveal style:--i="3">
						<span class="label">{tr('Pixel-Pasch', 'Pixel-Pasch')}</span>
						<span class="value num">{me.fiveKinds}</span>
						<span class="hint">{tr('fünf gleiche gewürfelt', 'five the same rolled')}</span>
					</div>
				</div>
				<div class="row">
					<div class="box" use:reveal>
						<h3 class="eyebrow">{tr('Letzte Spiele', 'Last games')}</h3>
						{#if !me.recent.length}
							<p class="soft">{tr('Noch keine beendeten Spiele.', 'No finished games yet.')}</p>
						{:else}
							<ul class="recent">
								{#each me.recent as g (g.id)}
									{@const mine = g.players.find((p) => p.you)}
									<li>
										<span class="place num" data-place={mine?.place}>{mine?.place ?? '–'}</span>
										<span class="who">
											<strong>{mine?.total ?? '–'} {tr('Punkte', 'points')}</strong>
											<span class="soft small">
												{g.players.length === 1
													? tr('allein', 'alone')
													: `${tr('gegen', 'against')} ${g.players
															.filter((p) => !p.you)
															.map((p) => `${p.name} (${p.total})`)
															.join(', ')}`}{g.mode === 'tournament' ? tr(' · Turnier', ' · tournament') : ''}
											</span>
										</span>
										<span class="soft small">{date(g.finishedMs)}</span>
									</li>
								{/each}
							</ul>
						{/if}
					</div>
					<div class="box medals" use:reveal style:--i="1">
						<h3 class="eyebrow">{tr('Turnierplätze', 'Tournament places')}</h3>
						<ul>
							{#each MEDALS as [place, tone, label] (place)}
								<li>
									<span class="medal" class:silver={tone === 'silver'} data-tone={tone === 'silver' ? undefined : tone}>{place}</span>
									<span>{label}</span>
									<span class="num">{me.medals[place] ?? 0}</span>
								</li>
							{/each}
						</ul>
					</div>
				</div>
			</div>
		{:else if account.ready && !account.user}
			<div class="box flat" use:reveal>
				<p>
					{tr(
						'Mit einem Konto siehst du hier deine besten Spiele, deinen Schnitt, deine Pixel-Pasche und Turnierplätze.',
						'With an account you see your best games, your average, your fives of a kind and tournament places here.'
					)}
				</p>
				<a class="btn small" href="/account/">{tr('Zum Konto', 'To your account')}</a>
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

	.running {
		display: grid;
		gap: 6px;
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
		margin: 0 0 16px;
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

	.ranking tr.me td {
		background: color-mix(in srgb, var(--redstone) 20%, transparent);
	}

	.rank {
		width: 3ch;
	}

	.rank.top {
		color: var(--on-tone);
		background: var(--gold);
		text-align: center;
	}

	.profile {
		display: grid;
		gap: 20px;
	}

	.tiles {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
		gap: 16px;
	}

	.tile {
		display: grid;
		gap: 6px;
	}

	.label,
	.hint {
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.8;
	}

	.hint {
		font-size: 0.72rem;
		opacity: 0.65;
	}

	.value {
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
	}

	.row {
		display: grid;
		grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
		gap: 16px;
		align-items: start;
	}

	@media (max-width: 760px) {
		.row {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.row h3 {
		margin: 0 0 10px;
	}

	.recent,
	.medals ul {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.recent li {
		display: grid;
		grid-template-columns: 30px minmax(0, 1fr) auto;
		align-items: center;
		gap: 10px;
		padding: 8px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
	}

	.recent li:first-child,
	.medals li:first-child {
		border-top: 0;
	}

	.who {
		display: grid;
		min-width: 0;
	}

	.who .soft {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.place {
		display: grid;
		place-items: center;
		height: 28px;
		background: var(--paper-2);
	}

	.place[data-place='1'] {
		background: var(--gold);
		color: var(--on-tone);
	}

	.medals li {
		display: grid;
		grid-template-columns: 30px minmax(0, 1fr) auto;
		align-items: center;
		gap: 10px;
		padding: 8px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		font-weight: 700;
	}

	.medal {
		display: grid;
		place-items: center;
		height: 28px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel);
		font-family: var(--font-display);
		font-size: var(--pix-2);
	}

	.medal.silver {
		background: #c9ced6;
	}

	@media (max-width: 560px) {
		.wide-only {
			display: none;
		}
	}
</style>
