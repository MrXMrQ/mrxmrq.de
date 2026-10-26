<script lang="ts">
	import { goto } from '$app/navigation';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import { paschSeats, playHref, tournamentHref } from '$lib/games/pasch/connection.svelte';
	import type { BestRow, Overview, PublicLobby } from '$lib/games/pasch/types';
	import Stat from '$lib/games/Stat.svelte';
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

	const date = (ms: number) => new Date(ms).toLocaleDateString('de-DE', { day: 'numeric', month: 'short' });
	const MEDALS = [
		['1', 'gold', 'Turniersiege'],
		['2', 'silver', 'Zweite Plätze'],
		['3', 'lava', 'Dritte Plätze']
	] as const;
</script>

<svelte:head>
	<title>Pixel-Pasch · Games · mrxmrq</title>
	<meta name="description" content="Pixel-Pasch, Würfeln mit Freunden: Lobbys für bis zu vier Spieler, Gäste ohne Konto, K.-o.-Turniere mit Siegertreppchen. Der Server würfelt und rechnet." />
</svelte:head>

<GameShell {game} eyebrow="Würfeln mit Freunden" jumps={false}>
	{#snippet status()}
		{#if me?.best}<Stat label="Dein Bestes" value={me.best} tone={game.tone} />{/if}
		<Stat label="Spiele laufen" value={overview?.playing ?? '–'} />
		<Stat label="Offene Lobbys" value={lobbies?.length ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">So wird gespielt</h2>
			<ul>
				<li>Bis zu dreimal würfeln, dazwischen beliebige Würfel halten. Dann ein freies Feld eintragen, notfalls mit 0.</li>
				<li>Oben zählen die passenden Augen. Ab 63 Punkten oben gibt es 35 dazu.</li>
				<li>Jeder weitere Fünferpasch bringt 50 extra und ist ein Joker: zuerst in sein Feld oben, sonst in ein freies Feld unten (volle Punkte).</li>
				<li>Nach 13 Runden gewinnt die höchste Summe; Gleichstand teilt sich den Platz.</li>
			</ul>
			<h2 class="eyebrow">Fair Play</h2>
			<p class="soft">
				Der Server würfelt und rechnet jeden Punkt. Wer am Zug ist und 90 Sekunden nicht verbunden ist, scheidet aus. Im Turnier hat jeder Zug 2 Minuten.
			</p>
		</section>
	{/snippet}

	<div class="modes">
		{#if me && (me.active.length || me.lobby || me.tournament)}
			<div class="box flat running" data-tone="gold">
				{#each me.active as running (running.id)}
					<p>
						<strong>{running.mode === 'tournament' ? 'Dein Turnierspiel' : 'Dein Spiel'} mit {running.players.filter((n) => n !== me.name).join(', ') || 'dir allein'} läuft.</strong>
						<a class="btn small" data-tone="grass" href={playHref(running.id)}>Weiterspielen</a>
					</p>
				{/each}
				{#if me.lobby}
					<p><strong>Deine Lobby ist offen.</strong> <a class="btn small" data-tone="grass" href={playHref(me.lobby)}>Zur Lobby</a></p>
				{/if}
				{#if me.tournament}
					<p><strong>Du bist in einem Turnier.</strong> <a class="btn small" data-tone="grass" href={tournamentHref(me.tournament)}>Zum Turnier</a></p>
				{/if}
			</div>
		{/if}
		{#if loadError}<p class="box flat" role="alert">{loadError}</p>{/if}

		<section class="box mode" aria-labelledby="friends-h">
			<div class="mode-head">
				<h2 id="friends-h" class="h3">Mit Freunden</h2>
				<span class="chip">1 bis 4 Spieler</span>
			</div>
			<p class="soft">Lobby öffnen, Link schicken, losspielen. Deine Mitspieler brauchen kein Konto.</p>
			{#if account.user}
				<form class="form" onsubmit={createLobby}>
					<label class="check">
						<input type="checkbox" bind:checked={listed} />
						<span>in der Liste offener Lobbys zeigen</span>
					</label>
					<button class="btn" data-tone={game.tone} disabled={busy === 'lobby'}>Lobby erstellen</button>
					{#if formError.lobby}<p class="error" role="alert">{formError.lobby}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">Zum Erstellen brauchst du ein <a href="/account/">Konto</a>, mitspielen geht auch so.</p>
			{/if}
			<form class="form code" onsubmit={(e) => joinCode(e, 'game')}>
				<label>
					<span>Einladungscode</span>
					<input class="input" bind:value={code} maxlength="8" placeholder="z. B. K7QH2M" autocomplete="off" spellcheck="false" />
				</label>
				<button class="btn small" disabled={!code.trim()}>Beitreten</button>
			</form>
		</section>

		<section class="box mode" aria-labelledby="open-h">
			<div class="mode-head">
				<h2 id="open-h" class="h3">Offene Lobbys</h2>
				<span class="chip">öffentlich</span>
			</div>
			{#if !lobbies}
				<span class="skeleton line"></span>
			{:else if !lobbies.length}
				<p class="soft">Gerade wartet keine öffentliche Lobby. {account.user ? 'Mach doch eine auf.' : ''}</p>
			{:else}
				<ul class="lobbies">
					{#each lobbies as l (l.id)}
						<li>
							<span class="lhost"><strong>{l.host}</strong> <span class="soft">lädt ein</span></span>
							<span class="num count" title="Spieler">{l.count}/{l.max}</span>
							{#if paschSeats.get(l.id)}
								<a class="btn small" data-tone={game.tone} href={playHref(l.id)}>Zurück</a>
							{:else if l.status === 'full'}
								<span class="chip">voll</span>
							{:else}
								<a class="btn small" data-tone={game.tone} href={playHref(l.id)}>Mitspielen</a>
							{/if}
						</li>
					{/each}
				</ul>
			{/if}
		</section>

		<section class="box mode" aria-labelledby="cup-h">
			<div class="mode-head">
				<h2 id="cup-h" class="h3">Turnier</h2>
				<span class="chip">2 bis 4 Spieler</span>
			</div>
			<p class="soft">
				1 gegen 1 im K.-o.-System: Halbfinale, Finale und Spiel um Platz 3. Bei drei Spielern hat der ausgeloste Erste ein Freilos. Mit Tabelle und Siegertreppchen.
			</p>
			{#if me?.tournament}
				<a class="btn" data-tone="grass" href={tournamentHref(me.tournament)}>Zu deinem Turnier</a>
			{:else if account.user}
				<form class="form" onsubmit={createCup}>
					<label class="wide">
						<span>Name</span>
						<input class="input" bind:value={cupName} required minlength="2" maxlength="40" placeholder="Würfelabend" />
					</label>
					<button class="btn" data-tone={game.tone} disabled={busy === 'cup'}>Turnier erstellen</button>
					{#if formError.cup}<p class="error" role="alert">{formError.cup}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">Turniere gibt es mit <a href="/account/">Konto</a>, damit Ergebnisse und Plätze dir gehören.</p>
			{/if}
			<form class="form code" onsubmit={(e) => joinCode(e, 'cup')}>
				<label>
					<span>Turniercode</span>
					<input class="input" bind:value={cupCode} maxlength="8" autocomplete="off" spellcheck="false" />
				</label>
				<button class="btn small" disabled={!cupCode.trim()}>Ansehen</button>
			</form>
		</section>
	</div>
</GameShell>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">Bestenliste</h2>
				<p class="soft">Das beste vollständige Spiel jedes Kontos. Gleichstand: wer es zuerst geschafft hat.</p>
			</div>
		</div>
		<div class="box ranking" use:reveal={false}>
			{#if !board}
				<span class="skeleton line"></span>
			{:else if !board.length}
				<p class="soft">Noch hat niemand ein Spiel zu Ende gewürfelt. Sei die erste Zeile!</p>
			{:else}
				<table>
					<thead>
						<tr><th scope="col">#</th><th scope="col">Name</th><th scope="col">Punkte</th><th scope="col" class="wide-only">Fünferpasch</th><th scope="col" class="wide-only">Am</th></tr>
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
				<h2 id="stats-h" class="h-band">Deine Statistik</h2>
				<p class="soft">Spiele, Siege, Punkte und Turnierplätze</p>
			</div>
		</div>
		{#if me}
			<div class="profile">
				<div class="tiles">
					<div class="box tile" data-tone="gold" use:reveal>
						<span class="label">Bestes Spiel</span>
						<span class="value num">{me.best ?? '–'}</span>
						<span class="hint">vollständige Zettel</span>
					</div>
					<div class="box tile" use:reveal style:--i="1">
						<span class="label">Schnitt</span>
						<span class="value num">{me.average === null ? '–' : me.average.toLocaleString('de-DE')}</span>
						<span class="hint">Punkte pro Spiel</span>
					</div>
					<div class="box tile" use:reveal style:--i="2">
						<span class="label">Spiele</span>
						<span class="value num">{me.games}</span>
						<span class="hint">{me.wins} gewonnen{me.forfeits ? `, ${me.forfeits} verlassen` : ''}</span>
					</div>
					<div class="box tile" use:reveal style:--i="3">
						<span class="label">Fünferpasch</span>
						<span class="value num">{me.fiveKinds}</span>
						<span class="hint">fünf gleiche gewürfelt</span>
					</div>
				</div>
				<div class="row">
					<div class="box" use:reveal>
						<h3 class="eyebrow">Letzte Spiele</h3>
						{#if !me.recent.length}
							<p class="soft">Noch keine beendeten Spiele.</p>
						{:else}
							<ul class="recent">
								{#each me.recent as g (g.id)}
									{@const mine = g.players.find((p) => p.you)}
									<li>
										<span class="place num" data-place={mine?.place}>{mine?.place ?? '–'}</span>
										<span class="who">
											<strong>{mine?.total ?? '–'} Punkte</strong>
											<span class="soft small">
												{g.players.length === 1 ? 'allein' : `gegen ${g.players.filter((p) => !p.you).map((p) => `${p.name} (${p.total})`).join(', ')}`}{g.mode === 'tournament' ? ' · Turnier' : ''}
											</span>
										</span>
										<span class="soft small">{date(g.finishedMs)}</span>
									</li>
								{/each}
							</ul>
						{/if}
					</div>
					<div class="box medals" use:reveal style:--i="1">
						<h3 class="eyebrow">Turnierplätze</h3>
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
				<p>Mit einem Konto siehst du hier deine besten Spiele, deinen Schnitt, deine Fünferpasche und Turnierplätze.</p>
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
		accent-color: var(--redstone);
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
