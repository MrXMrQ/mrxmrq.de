<script lang="ts">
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

	const STATUS = { waiting: 'Wartet', playing: 'Läuft', ended: 'Vorbei' };
</script>

<svelte:head>
	<title>Pixel-Quiz · Games · mrxmrq</title>
	<meta name="description" content="Die Quizshow für deine Freunde: Lobby hosten, Board wählen, buzzern. Mit eigenen Boards und optionaler Kamera." />
</svelte:head>

<GameShell {game} eyebrow="Quizshow" jumps={false}>
	{#snippet status()}
		<Stat label="Offene Lobbys" value={lobbies?.length ?? '–'} />
	{/snippet}

	{#snippet aside()}
		<section class="rules" aria-labelledby="rules-h">
			<h2 id="rules-h" class="eyebrow">So geht's</h2>
			<ol>
				<li>Einer hostet und moderiert: Er liest vor, bewertet und zeigt am Ende die Lösung.</li>
				<li>Reihum wählt ein Spieler eine Frage. Je mehr Punkte, desto schwerer.</li>
				<li>Wer wählt, antwortet zuerst, bis der Host den Buzzer für alle freigibt. Dann antwortet, wer zuerst buzzert. Falsch kostet die Hälfte der Punkte.</li>
				<li>In Runde 2 zählt alles doppelt.</li>
			</ol>
			<p class="soft">Geredet wird im Discord, hier gibt es Board, Buzzer und auf Wunsch eure Kamerabilder.</p>
			{#if account.user}
				<a class="btn" data-tone={game.tone} href="/games/pixel-quiz/host/">Lobby hosten</a>
			{:else if account.ready}
				<a class="btn" href="/account/">Zum Hosten anmelden</a>
				<p class="soft small">Mitspielen geht auch ohne Konto.</p>
			{/if}
		</section>
	{/snippet}

	<div class="list">
		<h2 class="eyebrow">Offene Lobbys</h2>
		{#if loadError && !lobbies}
			<p class="box flat note" role="alert">{loadError}</p>
		{:else if !lobbies}
			<div class="loading" aria-busy="true"><span class="skeleton"></span><span class="skeleton"></span></div>
		{:else if !lobbies.length}
			<div class="box flat empty">
				<p>Gerade ist keine Lobby offen.</p>
				<p class="soft small">{account.user ? 'Hoste doch eine für deine Freunde.' : 'Wer ein Konto hat, kann eine hosten.'}</p>
			</div>
		{:else}
			<ul>
				{#each lobbies as lobby (lobby.id)}
					{@const mine = seatFor(lobby.id)}
					<li class="box lobby">
						<div class="top">
							<div class="info">
								<p class="title">
									{#if lobby.locked}<span class="lock" title="Mit Passwort"><PixelIcon name="shield" size={16} /><span class="visually-hidden">Mit Passwort</span></span>{/if}
									{lobby.name}
								</p>
								<p class="meta">Host: {lobby.host} · Board: {lobby.board}</p>
							</div>
							<span class="chip status {lobby.status}">{STATUS[lobby.status]}</span>
							<span class="num count" title="Spieler">{lobby.players}/{lobby.maxPlayers}</span>
							{#if mine}
								<a class="btn small" data-tone={game.tone} href={playHref(lobby.id)}>Zurück ins Spiel</a>
							{:else}
								<button
									class="btn small"
									data-tone={game.tone}
									disabled={lobby.status !== 'waiting' || lobby.players >= lobby.maxPlayers}
									aria-expanded={joining === lobby.id}
									onclick={() => open(lobby)}
								>
									{lobby.status !== 'waiting' ? 'Läuft' : lobby.players >= lobby.maxPlayers ? 'Voll' : 'Beitreten'}
								</button>
							{/if}
						</div>
						{#if joining === lobby.id}
							<form class="join" onsubmit={(e) => join(e, lobby)}>
								{#if account.user}
									<p class="soft small">Du spielst als <strong>{account.user.name}</strong>.</p>
								{:else}
									<label>
										<span>Dein Name</span>
										<input class="input" bind:value={name} required minlength="2" maxlength="16" autocomplete="nickname" />
									</label>
								{/if}
								{#if lobby.locked}
									<label>
										<span>Passwort</span>
										<input class="input" type="password" bind:value={password} required autocomplete="off" />
									</label>
								{/if}
								<button class="btn small" data-tone="grass" disabled={busy}>Los geht's</button>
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
				<h2 id="format-h" class="h-band">Eigenes Board</h2>
				<p class="soft">Als Host kannst du statt eines Presets dein eigenes Board hochladen.</p>
			</div>
		</div>
		<div class="format">
			<div class="box" use:reveal>
				<ul class="facts">
					<li><strong>1 oder 2 Runden</strong>, je 2–6 Kategorien mit 3–5 Fragen. Standard: 6 × 4.</li>
					<li><strong>Punkte</strong> steigen mit der Schwierigkeit, Runde 2 zählt automatisch doppelt.</li>
					<li><strong>Typen:</strong> <code>text</code>, <code>image</code> (mit <code>image_main</code>) und <code>mix</code> (dazu <code>hints</code>).</li>
					<li><strong>Bilder</strong> (PNG, JPEG, WebP, GIF, je bis 2 MB) packst du mit der JSON in eine ZIP. Sie werden mit der Lobby gelöscht.</li>
				</ul>
				<button class="btn" data-tone={game.tone} onclick={download}>Vorlage herunterladen</button>
			</div>
			<pre class="box code" use:reveal style:--i="1"><code>{`{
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

	.small {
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
