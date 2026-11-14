<script lang="ts">
	import { i18n, texts, tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import { goto } from '$app/navigation';
	import { account, api, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import { template } from '$lib/games/quiz/board';
	import { keepSeat, playHref, seatFor } from '$lib/games/quiz/seats';
	import type { QuizLobby } from '$lib/games/quiz/types';
	import Stat from '$lib/games/Stat.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const game = getGame('pixel-quiz')!;
	const NAME_KEY = 'quiz:name';

	let lobbies = $state<QuizLobby[] | null>(null);
	let loadError = $state<string | null>(null);
	let joining = $state<string | null>(null);
	let name = $state('');
	let password = $state('');
	let joinError = $state<string | null>(null);
	let busy = $state(false);

	// lobbies are asked for every few seconds while the tab is visible
	$effect(() => {
		let timer: ReturnType<typeof setTimeout>;
		let stopped = false;
		async function poll() {
			if (document.visibilityState === 'visible') {
				try {
					lobbies = (await api<{ lobbies: QuizLobby[] }>('quiz/lobbies')).lobbies;
					loadError = null;
				} catch (err) {
					loadError = errorText(err);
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

	$effect(() => {
		try {
			name = localStorage.getItem(NAME_KEY) ?? '';
		} catch {
			name = '';
		}
	});

	function open(lobby: QuizLobby) {
		joining = joining === lobby.id ? null : lobby.id;
		password = '';
		joinError = null;
	}

	async function join(event: SubmitEvent, lobby: QuizLobby) {
		event.preventDefault();
		busy = true;
		joinError = null;
		try {
			const seat = await api<{ id: string; token: string }>(`quiz/lobbies/${lobby.id}/join`, {
				name: account.user ? null : name,
				password: lobby.locked ? password : null
			});
			keepSeat(lobby.id, seat);
			try {
				if (!account.user) localStorage.setItem(NAME_KEY, name);
			} catch {
				// remembering the name is only a convenience
			}
			await goto(playHref(lobby.id));
		} catch (err) {
			joinError = errorText(err);
		} finally {
			busy = false;
		}
	}

	function download() {
		const url = URL.createObjectURL(new Blob([template()], { type: 'application/json' }));
		const a = Object.assign(document.createElement('a'), { href: url, download: 'pixel-quiz-vorlage.json' });
		a.click();
		URL.revokeObjectURL(url);
	}

	const STATUS = texts({ waiting: ['Wartet', 'Waiting'], playing: ['Läuft', 'Playing'], ended: ['Vorbei', 'Over'] });
</script>

<svelte:head>
	<title>Pixel-Quiz · Games · mrxmrq</title>
	<meta name="description" content={tr(
			'Die Quizshow für deine Freunde: Lobby hosten, Board wählen, buzzern. Mit eigenen Boards und optionaler Kamera.',
			'The quiz show for your friends: host a lobby, pick a board, buzz. With your own boards and an optional camera.'
		)} />
</svelte:head>

<GameShell {game} eyebrow={tr('Quizshow', 'Quiz show')} jumps={false} start>
	{#snippet status()}
		<Stat label={tr('Offene Lobbys', 'Open lobbies')} value={lobbies?.length ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">{tr('So geht’s', 'How to play')}</h2>
			<ol>
				<li>{tr('Einer hostet und moderiert: Er liest vor, bewertet und zeigt am Ende die Lösung.', 'One person hosts and moderates: reads out, judges and shows the solution at the end.')}</li>
				<li>{tr('Reihum wählt ein Spieler eine Frage. Je mehr Punkte, desto schwerer.', 'Players take turns picking a question. The more points, the harder.')}</li>
				<li>
					{tr(
						'Wer wählt, antwortet zuerst, bis der Host den Buzzer für alle freigibt. Dann antwortet, wer zuerst buzzert. Falsch kostet die Hälfte der Punkte.',
						'Whoever picks answers first, until the host opens the buzzer for everyone. Then whoever buzzes first answers. Wrong costs half the points.'
					)}
				</li>
				<li>{tr('In Runde 2 zählt alles doppelt.', 'In round 2 everything counts double.')}</li>
			</ol>
			<p class="soft">{tr('Geredet wird im Discord, hier gibt es Board, Buzzer und auf Wunsch eure Kamerabilder.', 'You talk on Discord; here you get the board, the buzzer and, if you like, your webcams.')}</p>
			{#if account.user}
				<a class="btn" data-tone={game.tone} href="/games/pixel-quiz/host/">{tr('Lobby hosten', 'Host a lobby')}</a>
			{:else if account.ready}
				<a class="btn" href="/account/">{tr('Zum Hosten anmelden', 'Sign in to host')}</a>
				<p class="soft small">{tr('Mitspielen geht auch ohne Konto.', 'Playing works without an account too.')}</p>
			{/if}
		</section>
	{/snippet}

	<div class="list">
		<h2 class="eyebrow">{tr('Offene Lobbys', 'Open lobbies')}</h2>
		{#if loadError && !lobbies}
			<p class="box flat note" role="alert">{loadError}</p>
		{:else if !lobbies}
			<div class="loading" aria-busy="true"><span class="skeleton"></span><span class="skeleton"></span></div>
		{:else if !lobbies.length}
			<div class="box flat empty">
				<p>{tr('Gerade ist keine Lobby offen.', 'No lobby is open right now.')}</p>
				<p class="soft small">{account.user ? tr('Hoste doch eine für deine Freunde.', 'Why not host one for your friends?') : tr('Wer ein Konto hat, kann eine hosten.', 'Anyone with an account can host one.')}</p>
			</div>
		{:else}
			<ul>
				{#each lobbies as lobby (lobby.id)}
					{@const mine = seatFor(lobby.id)}
					<li class="box lobby">
						<div class="top">
							<div class="info">
								<p class="title">
									{#if lobby.locked}<span class="lock" title={tr('Mit Passwort', 'With password')}
										><PixelIcon name="shield" size={16} /><span class="visually-hidden">{tr('Mit Passwort', 'With password')}</span></span>{/if}
									{lobby.name}
								</p>
								<p class="meta">Host: {lobby.host} · Board: {st(lobby.board)}</p>
							</div>
							<span class="chip status {lobby.status}">{STATUS[lobby.status]}</span>
							<span class="num count" title={tr('Spieler', 'Players')}>{lobby.players}/{lobby.maxPlayers}</span>
							{#if mine}
								<a class="btn small" data-tone={game.tone} href={playHref(lobby.id)}>{tr('Zurück ins Spiel', 'Back to the game')}</a>
							{:else}
								<button
									class="btn small"
									data-tone={game.tone}
									disabled={lobby.status !== 'waiting' || lobby.players >= lobby.maxPlayers}
									aria-expanded={joining === lobby.id}
									onclick={() => open(lobby)}
								>
									{lobby.status !== 'waiting' ? tr('Läuft', 'Playing') : lobby.players >= lobby.maxPlayers ? tr('Voll', 'Full') : tr('Beitreten', 'Join')}
								</button>
							{/if}
						</div>
						{#if joining === lobby.id}
							<form class="join" onsubmit={(e) => join(e, lobby)}>
								{#if account.user}
									<p class="soft small">{tr('Du spielst als', 'You play as')} <strong>{account.user.name}</strong>.</p>
								{:else}
									<label>
										<span>{tr('Dein Name', 'Your name')}</span>
										<input class="input" bind:value={name} required minlength="2" maxlength="16" autocomplete="nickname" />
									</label>
								{/if}
								{#if lobby.locked}
									<label>
										<span>{tr('Passwort', 'Password')}</span>
										<input class="input" type="password" bind:value={password} required autocomplete="off" />
									</label>
								{/if}
								<button class="btn small" data-tone="grass" disabled={busy}>{tr('Los geht’s', 'Let’s go')}</button>
								{#if joinError}<p class="error" role="alert">{joinError}</p>{/if}
							</form>
						{/if}
					</li>
				{/each}
			</ul>
		{/if}
	</div>
</GameShell>

<section id="board-format" class="band teeth" aria-labelledby="format-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="format-h" class="h-band">{tr('Eigenes Board', 'Your own board')}</h2>
				<p class="soft">{tr('Als Host kannst du statt eines Presets dein eigenes Board hochladen.', 'As a host you can upload your own board instead of a preset.')}</p>
			</div>
		</div>
		<div class="format">
			<div class="box" use:reveal>
				<ul class="facts">
					{#if i18n.lang === 'en'}
					<li><strong>1 or 2 rounds</strong>, each with 2–6 categories of 3–5 questions. Default: 6 × 4.</li>
					<li><strong>Points</strong> rise with the difficulty, round 2 counts double automatically.</li>
					<li><strong>Types:</strong> <code>text</code>, <code>image</code> (with <code>image_main</code>) and <code>mix</code> (plus <code>hints</code>).</li>
					<li><strong>Pictures</strong> (PNG, JPEG, WebP, GIF, up to 2 MB each) go into a ZIP with the JSON. They are deleted with the lobby.</li>
				{:else}
					<li><strong>1 oder 2 Runden</strong>, je 2–6 Kategorien mit 3–5 Fragen. Standard: 6 × 4.</li>
					<li><strong>Punkte</strong> steigen mit der Schwierigkeit, Runde 2 zählt automatisch doppelt.</li>
					<li><strong>Typen:</strong> <code>text</code>, <code>image</code> (mit <code>image_main</code>) und <code>mix</code> (dazu <code>hints</code>).</li>
					<li><strong>Bilder</strong> (PNG, JPEG, WebP, GIF, je bis 2 MB) packst du mit der JSON in eine ZIP. Sie werden mit der Lobby gelöscht.</li>
				{/if}
				</ul>
				<button class="btn" data-tone={game.tone} onclick={download}>{tr('Vorlage herunterladen', 'Download template')}</button>
			</div>
			<!-- svelte-ignore a11y_no_noninteractive_tabindex: scrolls sideways on phones, also by keyboard -->
			<pre class="box code" use:reveal style:--i="1" role="region" aria-label={tr('Beispiel für ein Board', 'Example of a board')} tabindex="0"><code>{`{
  "board_name": "Mein Quiz",
  "rounds": [
    { "categories": [
      { "name": "Weltall",
        "questions": [
          { "type": "text", "value": 100,
            "text": "Welcher Planet hat Ringe?",
            "answer": "Saturn" },
          { "type": "image", "value": 200,
            "text": "Welcher Planet ist das?",
            "image_main": "mars.png",
            "answer": "Mars" }
        ] }
    ] }
  ]
}`}</code></pre>
		</div>
	</div>
</section>

<style>
	.list {
		width: min(100%, 720px);
	}

	.list ul {
		display: grid;
		gap: 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.lobby {
		padding: 14px 16px;
		margin-block: 2px 10px;
	}

	.top {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 14px;
	}

	.info {
		flex: 1 1 220px;
		min-width: 0;
	}

	.title {
		display: flex;
		align-items: center;
		gap: 8px;
		margin: 0;
		font-weight: 800;
		font-size: 1.05rem;
	}

	.lock {
		display: inline-grid;
		color: var(--lava);
	}

	.meta {
		margin: 2px 0 0;
		font-size: 0.88rem;
		font-weight: 600;
		color: var(--ink-soft);
	}

	.status {
		font-weight: 800;
	}

	.status.waiting {
		background: var(--grass);
		color: var(--on-tone);
	}

	.status.playing {
		background: var(--gold);
		color: var(--on-tone);
	}

	.count {
		min-width: 3ch;
		text-align: right;
	}

	.top .btn {
		margin-block: 0 8px;
	}

	/* running or full: clearly not clickable */
	.top .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}

	.join {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		gap: 8px 14px;
		margin-top: 12px;
		padding-top: 12px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.join label {
		display: grid;
		gap: 4px;
		font-size: 0.85rem;
		font-weight: 800;
	}

	.join .input {
		width: 200px;
		margin: 2px;
	}

	.join .btn {
		margin-block: 0 8px;
	}

	.error {
		flex-basis: 100%;
		margin: 0;
		color: var(--redstone);
		font-weight: 700;
	}

	.empty p,
	.note {
		margin: 0 0 4px;
		font-weight: 700;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
	}

	.loading {
		display: grid;
		gap: 12px;
	}

	.loading .skeleton {
		height: 64px;
	}

	.rules ol {
		display: grid;
		gap: 8px;
		margin: 0 0 12px;
		padding-left: 1.2em;
		font-weight: 600;
	}

	.rules p {
		margin: 0 0 12px;
		font-weight: 600;
	}

	.format {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		gap: 20px 28px;
		align-items: start;
	}

	@media (max-width: 860px) {
		.format {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.facts {
		display: grid;
		gap: 10px;
		margin: 0 0 16px;
		padding-left: 1.1em;
		font-weight: 600;
	}

	code {
		font-size: 0.85rem;
	}

	.code {
		overflow-x: auto;
		margin-top: 2px;
		font-size: 0.85rem;
		line-height: 1.5;
	}
</style>
