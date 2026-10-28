<script lang="ts">
	import { goto } from '$app/navigation';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import Commander from '$lib/games/ships/Commander.svelte';
	import { playHref, shipsSeats } from '$lib/games/ships/connection.svelte';
	import { CHARACTER_IDS, COMMANDERS, ENERGY, MODES, type Mode } from '$lib/games/ships/rules';
	import type { BoardRow, Overview, PublicLobby } from '$lib/games/ships/types';
	import Stat from '$lib/games/Stat.svelte';
	import Switch from '$lib/games/Switch.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('pixel-ships')!;

	let overview = $state<Overview | null>(null);
	let loadError = $state<string | null>(null);
	let board = $state<BoardRow[] | null>(null);
	let lobbies = $state<PublicLobby[] | null>(null);

	let mode = $state<Mode>('tactics');
	let listed = $state(false);
	let code = $state('');
	let busy = $state(false);
	let formError = $state<string | null>(null);

	const me = $derived(overview?.me ?? null);

	async function load() {
		try {
			overview = await api<Overview>('ships/me');
			loadError = null;
		} catch (err) {
			loadError = errorText(err);
		}
	}

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		load();
		api<{ players: BoardRow[] }>('ships/leaderboard')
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
					lobbies = (await api<{ lobbies: PublicLobby[] }>('ships/lobbies')).lobbies;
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
		formError = null;
		try {
			const lobby = await api<{ id: string; token: string }>('ships/lobbies', { mode, public: listed });
			shipsSeats.keep(lobby.id, lobby.token);
			await goto(playHref(lobby.id));
		} catch (err) {
			formError = errorText(err);
		} finally {
			busy = false;
		}
	}

	function joinCode(event: SubmitEvent) {
		event.preventDefault();
		const value = code.trim().toUpperCase();
		if (value) goto(playHref(value));
	}

	const date = (ms: number) => new Date(ms).toLocaleDateString('de-DE', { day: 'numeric', month: 'short' });
	const percent = (hits: number, shots: number) => (shots ? `${Math.round((100 * hits) / shots)} %` : '–');
</script>

<svelte:head>
	<title>Pixel-Ships · Games · mrxmrq</title>
	<meta
		name="description"
		content="Pixel-Ships, Seeschlacht zu zweit: Flotte aufstellen und versenken, klassisch oder mit drei Kommandanten, Energie und Fähigkeiten. Lobbys mit Freunden, Gäste ohne Konto."
	/>
</svelte:head>

<GameShell {game} eyebrow="Seeschlacht zu zweit" jumps={false}>
	{#snippet status()}
		{#if me?.wins}<Stat label="Deine Siege" value={me.wins} tone={game.tone} />{/if}
		<Stat label="Spiele laufen" value={overview?.playing ?? '–'} />
		<Stat label="Offene Lobbys" value={lobbies?.length ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">So wird gespielt</h2>
			<ul>
				<li>Jeder stellt fünf Schiffe auf ein Meer aus 10 × 10 Feldern: 5, 4, 3, 3 und 2 Felder lang. Sie dürfen sich berühren, nicht überlappen.</li>
				<li>Abwechselnd wird geschossen. Nach einem Treffer bist du nochmal dran, nach Wasser ist der andere am Zug. Ein Schiff sinkt, wenn alle seine Felder getroffen sind.</li>
				<li>Wer zuerst die ganze Flotte versenkt, gewinnt. Wer beginnt, wird ausgelost.</li>
			</ul>
			<h2 class="eyebrow">Modus Pixel-Ships</h2>
			<p class="soft">
				Jede Aktion ist ein Schuss oder eine Fähigkeit deines Kommandanten; trifft sie, bist du nochmal dran. Energie: +{ENERGY.turn} nach jedem Zug, +{ENERGY.hit} wenn der Zug trifft, höchstens {ENERGY.max}.
				Aufklärung schießt nie und bringt keinen Treffer-Bonus.
			</p>
			<h2 class="eyebrow">Fair Play</h2>
			<p class="soft">Nur der Server kennt beide Flotten und wertet jeden Schuss. Wer am Zug ist und 90 Sekunden nicht verbunden ist, verliert.</p>
		</section>
	{/snippet}

	<div class="modes">
		{#if me && (me.active.length || me.lobby)}
			<div class="box flat running" data-tone="gold">
				{#each me.active as running (running.id)}
					<p>
						<strong>Dein Spiel gegen {running.opponent} läuft ({MODES[running.mode].name}).</strong>
						<a class="btn small" data-tone="grass" href={playHref(running.id)}>Weiterspielen</a>
					</p>
				{/each}
				{#if me.lobby}
					<p><strong>Deine Lobby ist offen.</strong> <a class="btn small" data-tone="grass" href={playHref(me.lobby)}>Zur Lobby</a></p>
				{/if}
			</div>
		{/if}
		{#if loadError}<p class="box flat" role="alert">{loadError}</p>{/if}

		<section class="box mode" aria-labelledby="friends-h">
			<div class="mode-head">
				<h2 id="friends-h" class="h3">Mit Freunden</h2>
				<span class="chip">2 Spieler</span>
			</div>
			<p class="soft">Lobby öffnen, Link schicken, Flotten aufstellen. Dein Gegner braucht kein Konto.</p>
			{#if account.user}
				<form class="form" onsubmit={createLobby}>
					<fieldset class="pick-mode">
						<legend>Modus</legend>
						{#each Object.entries(MODES) as [id, m] (id)}
							<label class="option" class:on={mode === id}>
								<input type="radio" name="mode" value={id} bind:group={mode} />
								<span class="oname">{m.name}</span>
								<span class="soft small">{m.short}</span>
							</label>
						{/each}
					</fieldset>
					<Switch
						bind:checked={listed}
						label="In der Liste offener Lobbys zeigen"
						hint="Dann sieht jeder deinen Namen und den Modus und kann beitreten. Sonst nur mit Code oder Link."
						on="Sichtbar"
						off="Privat"
					/>
					<button class="btn" data-tone={game.tone} disabled={busy}>Lobby erstellen</button>
					{#if formError}<p class="error" role="alert">{formError}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">Zum Erstellen brauchst du ein <a href="/account/">Konto</a>, mitspielen geht auch so.</p>
			{/if}
			<form class="form code" onsubmit={joinCode}>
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
							<span class="lhost"><strong>{l.host}</strong> <span class="soft">sucht Gegner</span></span>
							<span class="chip">{MODES[l.mode].name}</span>
							{#if shipsSeats.get(l.id)}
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
	</div>
</GameShell>

<section id="kommandanten" class="band teeth" data-tone="sky" aria-labelledby="cmd-h">
	<BandDeco seed={61} count={4} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="cmd-h" class="h-band">Die Kommandanten</h2>
				<p class="soft">Im Modus Pixel-Ships wählt jeder vor dem Spiel einen. Der Gegner sieht deine Wahl erst beim Start.</p>
			</div>
		</div>
		<div class="commanders">
			{#each CHARACTER_IDS as id, i (id)}
				<div use:reveal style:--i={i}><Commander commander={COMMANDERS[id]} /></div>
			{/each}
		</div>
		<div class="box energy-rules" use:reveal>
			<h3 class="eyebrow">Energie</h3>
			<ul>
				<li><span class="num">+{ENERGY.turn}</span> nach jedem eigenen Zug, egal ob Schuss oder Fähigkeit</li>
				<li><span class="num">+{ENERGY.hit}</span> wenn dein Zug mindestens ein Schiffsteil trifft (einmal pro Zug, auch bei mehreren Treffern; gutgeschrieben, wenn der Zug endet)</li>
				<li><span class="num">{ENERGY.max}</span> höchstens; Leicht kostet 2, Mittel 4, Ultimativ 8. Eine Fähigkeit ersetzt den Schuss dieses Zugs.</li>
			</ul>
		</div>
	</div>
</section>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">Bestenliste</h2>
				<p class="soft">Konten nach gewonnenen Spielen. Gleichstand: bessere Siegquote, dann bessere Trefferquote.</p>
			</div>
		</div>
		<div class="box ranking" use:reveal={false}>
			{#if !board}
				<span class="skeleton line"></span>
			{:else if !board.length}
				<p class="soft">Noch hat niemand eine Seeschlacht gewonnen. Sei die erste Zeile!</p>
			{:else}
				<table>
					<thead>
						<tr><th scope="col">#</th><th scope="col">Name</th><th scope="col">Siege</th><th scope="col" class="wide-only">Spiele</th><th scope="col" class="wide-only">Treffer</th></tr>
					</thead>
					<tbody>
						{#each board as row, i (row.name)}
							<tr class:me={row.name === account.user?.name}>
								<td class="num rank" class:top={i === 0}>{i + 1}</td>
								<td>{row.name}</td>
								<td class="num">{row.wins}</td>
								<td class="num wide-only">{row.games}</td>
								<td class="num wide-only">{percent(row.hits, row.shots)}</td>
							</tr>
						{/each}
					</tbody>
				</table>
			{/if}
		</div>
	</div>
</section>

<section id="statistik" class="band teeth" data-tone={game.tone} aria-labelledby="stats-h">
	<BandDeco seed={67} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="stats-h" class="h-band">Deine Statistik</h2>
				<p class="soft">Siege, Treffer, versenkte Schiffe und deine Kommandanten</p>
			</div>
		</div>
		{#if me}
			<div class="profile">
				<div class="tiles">
					<div class="box tile" data-tone="gold" use:reveal>
						<span class="label">Siege</span>
						<span class="value num">{me.wins}</span>
						<span class="hint">von {me.games} Spielen{me.forfeits ? `, ${me.forfeits} aufgegeben` : ''}</span>
					</div>
					<div class="box tile" use:reveal style:--i="1">
						<span class="label">Trefferquote</span>
						<span class="value num">{me.accuracy === null ? '–' : `${Math.round(me.accuracy)}%`}</span>
						<span class="hint">{me.hits} Treffer, {me.misses} Wasser</span>
					</div>
					<div class="box tile" use:reveal style:--i="2">
						<span class="label">Versenkt</span>
						<span class="value num">{me.sunk}</span>
						<span class="hint">gegnerische Schiffe</span>
					</div>
					<div class="box tile" use:reveal style:--i="3">
						<span class="label">Fähigkeiten</span>
						<span class="value num">{me.abilities}</span>
						<span class="hint">eingesetzt</span>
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
									<li>
										<span class="result" class:won={g.won}>{g.won ? 'S' : 'N'}</span>
										<span class="who">
											<strong>{g.won ? 'Sieg' : 'Niederlage'} gegen {g.opponent}</strong>
											<span class="soft small">
												{MODES[g.mode].name}{g.character ? ` · ${COMMANDERS[g.character].name}` : ''}{g.opponentCharacter ? ` gegen ${COMMANDERS[g.opponentCharacter].name}` : ''} · {g.hits}/{g.shots} Treffer · {g.sunk} versenkt{g.reason === 'forfeit' ? ' · aufgegeben' : ''}
											</span>
										</span>
										<span class="soft small">{date(g.finishedMs)}</span>
									</li>
								{/each}
							</ul>
						{/if}
					</div>
					<div class="box per" use:reveal style:--i="1">
						<h3 class="eyebrow">Nach Modus</h3>
						<ul>
							{#each Object.entries(MODES) as [id, m] (id)}
								{@const s = me.modes[id as Mode]}
								<li><span>{m.name}</span><span class="num">{s.wins}/{s.games}</span></li>
							{/each}
						</ul>
						<h3 class="eyebrow">Nach Kommandant</h3>
						<ul>
							{#each CHARACTER_IDS as id (id)}
								{@const s = me.characters[id]}
								<li>
									<span class="cmd"><span class="mini" data-tone={COMMANDERS[id].tone}><PixelIcon name={COMMANDERS[id].icon} size={16} /></span>{COMMANDERS[id].name}</span>
									<span class="num">{s.wins}/{s.games}</span>
								</li>
							{/each}
						</ul>
						<p class="soft small">Siege / Spiele</p>
					</div>
				</div>
			</div>
		{:else if account.ready && !account.user}
			<div class="box flat" use:reveal>
				<p>Mit einem Konto siehst du hier deine Siege, deine Trefferquote, versenkte Schiffe und wie gut du mit jedem Kommandanten spielst.</p>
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

	.pick-mode {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
		gap: 8px;
		flex-basis: 100%;
		margin: 0;
		padding: 0;
		border: 0;
	}

	.pick-mode legend {
		margin-bottom: 4px;
		font-size: 0.85rem;
		font-weight: 800;
	}

	.form .option {
		display: grid;
		gap: 2px;
		padding: 10px 12px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
		cursor: pointer;
	}

	.option.on {
		background: color-mix(in srgb, var(--lapis) 18%, var(--white));
		box-shadow: var(--outline-thin), inset 4px 0 0 var(--lapis);
	}

	.option input {
		position: absolute;
		opacity: 0;
		pointer-events: none;
	}

	.option:has(input:focus-visible) {
		outline: 3px solid var(--focus);
	}

	.oname {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
		text-transform: uppercase;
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

	.line {
		display: block;
		height: 44px;
	}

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
		margin: 0 0 16px;
		font-weight: 600;
	}

	/* ----- commanders ----- */
	.commanders {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
		gap: 8px;
		align-items: start;
	}

	.commanders > div {
		display: grid;
	}

	.energy-rules {
		margin-top: 12px;
	}

	.energy-rules h3 {
		margin: 0 0 8px;
	}

	.energy-rules ul {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
		font-weight: 600;
	}

	.energy-rules li {
		display: grid;
		grid-template-columns: 48px minmax(0, 1fr);
		align-items: center;
		gap: 10px;
	}

	.energy-rules .num {
		display: grid;
		place-items: center;
		height: 28px;
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
		font-family: var(--font-display);
		font-size: var(--pix-2);
	}

	/* ----- leaderboard ----- */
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
		background: color-mix(in srgb, var(--lapis) 20%, transparent);
	}

	.rank {
		width: 3ch;
	}

	.rank.top {
		color: var(--on-tone);
		background: var(--gold);
		text-align: center;
	}

	/* ----- own statistics ----- */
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
	.per ul {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.per ul {
		margin-bottom: 14px;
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
	.per li:first-child {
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

	.result {
		display: grid;
		place-items: center;
		height: 28px;
		background: var(--paper-2);
		font-family: var(--font-display);
		font-size: var(--pix-2);
	}

	.result.won {
		background: var(--gold);
		color: var(--on-tone);
	}

	.per li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
		padding: 6px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		font-weight: 700;
	}

	.per p {
		margin: 0;
	}

	.cmd {
		display: flex;
		align-items: center;
		gap: 8px;
	}

	.mini {
		display: grid;
		place-items: center;
		width: 24px;
		height: 24px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel);
	}

	@media (max-width: 560px) {
		.wide-only {
			display: none;
		}
	}
</style>
