<script lang="ts">
	import { locale, tr } from '$lib/i18n';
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

	const date = (ms: number) => new Date(ms).toLocaleDateString(locale(), { day: 'numeric', month: 'short' });
	const percent = (hits: number, shots: number) => (shots ? `${Math.round((100 * hits) / shots)} %` : '–');
</script>

<svelte:head>
	<title>Pixel-Ships · Games · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Pixel-Ships, Seeschlacht zu zweit: Flotte aufstellen und versenken, klassisch oder mit drei Kommandanten, Energie und Fähigkeiten. Lobbys mit Freunden, Gäste ohne Konto.',
			'Pixel-Ships, a naval battle for two: place your fleet and sink theirs, classic or with three commanders, energy and abilities. Lobbies with friends, guests without an account.'
		)}
	/>
</svelte:head>

<GameShell {game} eyebrow={tr('Seeschlacht zu zweit', 'Naval battle for two')} jumps={false} start>
	{#snippet status()}
		{#if me?.wins}<Stat label={tr('Deine Siege', 'Your wins')} value={me.wins} tone={game.tone} />{/if}
		<Stat label={tr('Spiele laufen', 'Games running')} value={overview?.playing ?? '–'} />
		<Stat label={tr('Offene Lobbys', 'Open lobbies')} value={lobbies?.length ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">{tr('So wird gespielt', 'How it’s played')}</h2>
			<ul>
				<li>
					{tr(
						'Jeder stellt fünf Schiffe auf ein Meer aus 10 × 10 Feldern: 5, 4, 3, 3 und 2 Felder lang. Sie dürfen sich berühren, nicht überlappen.',
						'Each player places five ships on a sea of 10 × 10 cells: 5, 4, 3, 3 and 2 cells long. They may touch, not overlap.'
					)}
				</li>
				<li>
					{tr(
						'Abwechselnd wird geschossen. Nach einem Treffer bist du nochmal dran, nach Wasser ist der andere am Zug. Ein Schiff sinkt, wenn alle seine Felder getroffen sind.',
						'You take turns shooting. After a hit you go again, after water it’s the other player’s turn. A ship sinks when all its cells are hit.'
					)}
				</li>
				<li>{tr('Wer zuerst die ganze Flotte versenkt, gewinnt. Wer beginnt, wird ausgelost.', 'Whoever sinks the whole fleet first wins. Who starts is drawn by lot.')}</li>
			</ul>
			<h2 class="eyebrow">{tr('Modus Pixel-Ships', 'Pixel-Ships mode')}</h2>
			<p class="soft">
				{tr(
					`Jede Aktion ist ein Schuss oder eine Fähigkeit deines Kommandanten; trifft sie, bist du nochmal dran. Energie: +${ENERGY.action} für jeden Schuss, Treffer oder nicht, höchstens ${ENERGY.max}. Aufklärung schießt nie, zählt aber wie ein Schuss.`,
					`Every action is a shot or an ability of your commander; if it hits, you go again. Energy: +${ENERGY.action} for every shot, hit or not, at most ${ENERGY.max}. Scouting never shoots, but counts like a shot.`
				)}
			</p>
			<h2 class="eyebrow">Fair Play</h2>
			<p class="soft">
				{tr(
					'Nur der Server kennt beide Flotten und wertet jeden Schuss. Wer am Zug ist und 90 Sekunden nicht verbunden ist oder 5 Minuten nichts tut, verliert.',
					'Only the server knows both fleets and judges every shot. Whoever is on turn and disconnected for 90 seconds or does nothing for 5 minutes loses.'
				)}
			</p>
		</section>
	{/snippet}

	<div class="modes">
		{#if me && (me.active.length || me.lobby)}
			<div class="box flat running" data-tone="gold">
				{#each me.active as running (running.id)}
					<p>
						<strong>
							{tr(`Dein Spiel gegen ${running.opponent} läuft (${MODES[running.mode].name}).`, `Your game against ${running.opponent} is on (${MODES[running.mode].name}).`)}
						</strong>
						<a class="btn small" data-tone="grass" href={playHref(running.id)}>{tr('Weiterspielen', 'Continue')}</a>
					</p>
				{/each}
				{#if me.lobby}
					<p><strong>{tr('Deine Lobby ist offen.', 'Your lobby is open.')}</strong> <a class="btn small" data-tone="grass" href={playHref(me.lobby)}>{tr('Zur Lobby', 'To the lobby')}</a></p>
				{/if}
			</div>
		{/if}
		{#if loadError}<p class="box flat" role="alert">{loadError}</p>{/if}

		<section class="box mode" aria-labelledby="friends-h">
			<div class="mode-head">
				<h2 id="friends-h" class="h3">{tr('Mit Freunden', 'With friends')}</h2>
				<span class="chip">{tr('2 Spieler', '2 players')}</span>
			</div>
			<p class="soft">{tr('Lobby öffnen, Link schicken, Flotten aufstellen. Dein Gegner braucht kein Konto.', 'Open a lobby, send the link, place your fleets. Your opponent needs no account.')}</p>
			{#if account.user}
				<form class="form" onsubmit={createLobby}>
					<fieldset class="pick-mode">
						<legend>{tr('Modus', 'Mode')}</legend>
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
						label={tr('In der Liste offener Lobbys zeigen', 'Show in the list of open lobbies')}
						hint={tr(
							'Dann sieht jeder deinen Namen und den Modus und kann beitreten. Sonst nur mit Code oder Link.',
							'Then everyone sees your name and the mode and can join. Otherwise only with the code or link.'
						)}
						on={tr('Sichtbar', 'Visible')}
						off={tr('Privat', 'Private')}
					/>
					<button class="btn" data-tone={game.tone} disabled={busy}>{tr('Lobby erstellen', 'Create lobby')}</button>
					{#if formError}<p class="error" role="alert">{formError}</p>{/if}
				</form>
			{:else if account.ready}
				<p class="soft small">
					{tr('Zum Erstellen brauchst du ein', 'To create one you need an')} <a href="/account/">{tr('Konto', 'account')}</a>{tr(', mitspielen geht auch so.', '; joining works without.')}
				</p>
			{/if}
			<form class="form code" onsubmit={joinCode}>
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
							<span class="lhost"><strong>{l.host}</strong> <span class="soft">{tr('sucht Gegner', 'looking for an opponent')}</span>{#if l.stake}<span class="soft"> · {l.stake < 0 ? tr('eigener Pot', 'custom pot') : tr(`um ${l.stake} Coins`, `for ${l.stake} coins`)}</span>{/if}</span>
							<span class="chip">{MODES[l.mode].name}</span>
							{#if shipsSeats.get(l.id)}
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
	</div>
</GameShell>

<section id="kommandanten" class="band teeth" data-tone="sky" aria-labelledby="cmd-h">
	<BandDeco seed={61} count={4} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="cmd-h" class="h-band">{tr('Die Kommandanten', 'The commanders')}</h2>
				<p class="soft">
					{tr(
						'Im Modus Pixel-Ships wählt jeder vor dem Spiel einen. Der Gegner sieht deine Wahl erst beim Start.',
						'In Pixel-Ships mode everyone picks one before the game. Your opponent only sees your choice at the start.'
					)}
				</p>
			</div>
		</div>
		<div class="commanders">
			{#each CHARACTER_IDS as id, i (id)}
				<div use:reveal style:--i={i}><Commander commander={COMMANDERS[id]} /></div>
			{/each}
		</div>
		<div class="box energy-rules" use:reveal>
			<h3 class="eyebrow">{tr('Energie', 'Energy')}</h3>
			<ul>
				<li>
					<span class="num">+{ENERGY.action}</span>
					{tr(
						'für jeden Schuss, ob Treffer oder Wasser, sofort gutgeschrieben; eine Fähigkeit zählt wie ein Schuss',
						'for every shot, hit or water, credited at once; an ability counts like a shot'
					)}
				</li>
				<li class="note">{tr('Zwei Treffer und ein Fehlschuss bringen also +3; das Ende deines Zugs bringt nichts extra.', 'So two hits and a miss bring +3; the end of your turn brings nothing extra.')}</li>
				<li>
					<span class="num">{ENERGY.max}</span>
					{tr('höchstens; Leicht kostet 2, Mittel 4, Ultimativ 8. Eine Fähigkeit ersetzt einen Schuss.', 'at most; light costs 2, medium 4, ultimate 8. An ability replaces a shot.')}
				</li>
			</ul>
		</div>
	</div>
</section>

<section id="bestenlisten" class="band teeth" aria-labelledby="boards-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="boards-h" class="h-band">{tr('Bestenliste', 'Leaderboard')}</h2>
				<p class="soft">{tr('Konten nach gewonnenen Spielen. Gleichstand: bessere Siegquote, dann bessere Trefferquote.', 'Accounts by games won. Tie: better win rate, then better accuracy.')}</p>
			</div>
		</div>
		<div class="box ranking" use:reveal={false}>
			{#if !board}
				<span class="skeleton line"></span>
			{:else if !board.length}
				<p class="soft">{tr('Noch hat niemand eine Seeschlacht gewonnen. Sei die erste Zeile!', 'Nobody has won a naval battle yet. Be the first row!')}</p>
			{:else}
				<table>
					<thead>
						<tr><th scope="col">#</th><th scope="col">{tr('Name', 'Name')}</th><th scope="col">{tr('Siege', 'Wins')}</th><th scope="col" class="wide-only">{tr('Spiele', 'Games')}</th><th scope="col" class="wide-only">{tr('Treffer', 'Hits')}</th></tr>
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
				<h2 id="stats-h" class="h-band">{tr('Deine Statistik', 'Your statistics')}</h2>
				<p class="soft">{tr('Siege, Treffer, versenkte Schiffe und deine Kommandanten', 'Wins, hits, ships sunk and your commanders')}</p>
			</div>
		</div>
		{#if me}
			<div class="profile">
				<div class="tiles">
					<div class="box tile" data-tone="gold" use:reveal>
						<span class="label">{tr('Siege', 'Wins')}</span>
						<span class="value num">{me.wins}</span>
						<span class="hint">
							{tr(`von ${me.games} Spielen`, `of ${me.games} games`)}{me.forfeits ? tr(`, ${me.forfeits} aufgegeben`, `, ${me.forfeits} given up`) : ''}
						</span>
					</div>
					<div class="box tile" use:reveal style:--i="1">
						<span class="label">{tr('Trefferquote', 'Accuracy')}</span>
						<span class="value num">{me.accuracy === null ? '–' : `${Math.round(me.accuracy)}%`}</span>
						<span class="hint">{tr(`${me.hits} Treffer, ${me.misses} Wasser`, `${me.hits} hits, ${me.misses} water`)}</span>
					</div>
					<div class="box tile" use:reveal style:--i="2">
						<span class="label">{tr('Versenkt', 'Sunk')}</span>
						<span class="value num">{me.sunk}</span>
						<span class="hint">{tr('gegnerische Schiffe', 'enemy ships')}</span>
					</div>
					<div class="box tile" use:reveal style:--i="3">
						<span class="label">{tr('Fähigkeiten', 'Abilities')}</span>
						<span class="value num">{me.abilities}</span>
						<span class="hint">{tr('eingesetzt', 'used')}</span>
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
									<li>
										<span class="result" class:won={g.won}>{g.won ? tr('S', 'W') : tr('N', 'L')}</span>
										<span class="who">
											<strong>{g.won ? tr('Sieg', 'Win') : tr('Niederlage', 'Loss')} {tr('gegen', 'against')} {g.opponent}</strong>
											<span class="soft small">
												{MODES[g.mode].name}{g.character ? ` · ${COMMANDERS[g.character].name}` : ''}{g.opponentCharacter
												? ` ${tr('gegen', 'against')} ${COMMANDERS[g.opponentCharacter].name}`
												: ''} · {g.hits}/{g.shots} {tr('Treffer', 'hits')} · {g.sunk} {tr('versenkt', 'sunk')}{g.reason === 'forfeit' ? tr(' · aufgegeben', ' · given up') : ''}
											</span>
										</span>
										<span class="soft small">{date(g.finishedMs)}</span>
									</li>
								{/each}
							</ul>
						{/if}
					</div>
					<div class="box per" use:reveal style:--i="1">
						<h3 class="eyebrow">{tr('Nach Modus', 'By mode')}</h3>
						<ul>
							{#each Object.entries(MODES) as [id, m] (id)}
								{@const s = me.modes[id as Mode]}
								<li><span>{m.name}</span><span class="num">{s.wins}/{s.games}</span></li>
							{/each}
						</ul>
						<h3 class="eyebrow">{tr('Nach Kommandant', 'By commander')}</h3>
						<ul>
							{#each CHARACTER_IDS as id (id)}
								{@const s = me.characters[id]}
								<li>
									<span class="cmd"><span class="mini" data-tone={COMMANDERS[id].tone}><PixelIcon name={COMMANDERS[id].icon} size={16} /></span>{COMMANDERS[id].name}</span>
									<span class="num">{s.wins}/{s.games}</span>
								</li>
							{/each}
						</ul>
						<p class="soft small">{tr('Siege / Spiele', 'wins / games')}</p>
					</div>
				</div>
			</div>
		{:else if account.ready && !account.user}
			<div class="box flat" use:reveal>
				<p>
					{tr(
						'Mit einem Konto siehst du hier deine Siege, deine Trefferquote, versenkte Schiffe und wie gut du mit jedem Kommandanten spielst.',
						'With an account you see your wins, your accuracy, ships sunk and how well you play with each commander here.'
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

	/* a line without figure: under the text of the line before */
	.energy-rules li.note {
		display: block;
		padding-left: 58px;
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
