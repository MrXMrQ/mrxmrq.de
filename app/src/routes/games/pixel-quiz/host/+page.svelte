<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import { goto } from '$app/navigation';
	import { account, api, ApiError, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import { check, type Checked } from '$lib/games/quiz/board';
	import { keepSeat, playHref } from '$lib/games/quiz/seats';
	import { ANSWER_TIMES, BUZZER_TIMES, TIMES_DEFAULT, type BoardSummary, type Preset } from '$lib/games/quiz/types';

	const game = getGame('pixel-quiz')!;
	const UPLOAD_MAX = 20 * 1024 * 1024;

	let presets = $state<Preset[]>([]);
	let presetError = $state<string | null>(null);
	let name = $state('');
	let password = $state('');
	let maxPlayers = $state(6);
	// the countdown lengths: fixed for the whole lobby
	let answerTime = $state<number>(TIMES_DEFAULT.answer);
	let buzzerTime = $state<number>(TIMES_DEFAULT.buzzer);
	// a preset id, or "own" for an uploaded board
	let choice = $state<string>('');
	let file = $state<File | null>(null);
	let preview = $state<Checked | null>(null);
	let fileError = $state<string | null>(null);
	let error = $state<string | null>(null);
	let busy = $state(false);
	let dragging = $state(false);

	$effect(() => {
		api<{ presets: Preset[] }>('quiz/presets')
			.then((res) => {
				presets = res.presets;
				choice ||= res.presets[0]?.id ?? '';
			})
			.catch((err) => (presetError = errorText(err)));
	});

	$effect(() => {
		if (account.user && !name) name = `${account.user.name}s Quiz`;
	});

	async function pick(next: File | undefined) {
		file = null;
		preview = null;
		fileError = null;
		if (!next) return;
		choice = 'own';
		if (next.size > UPLOAD_MAX) {
			fileError = tr('Die Datei ist größer als 20 MB.', 'The file is larger than 20 MB.');
			return;
		}
		file = next;
		if (next.name.toLowerCase().endsWith('.json')) {
			try {
				preview = check(JSON.parse(await next.text()));
				if (preview.images.length) fileError = tr('Dieses Board braucht Bilder: bitte die JSON mit den Bildern als ZIP hochladen.', 'This board needs pictures: please upload the JSON with the pictures as a ZIP.');
			} catch {
				fileError = tr('Das ist kein gültiges JSON.', 'That isn’t valid JSON.');
			}
		}
	}

	function onDrop(event: DragEvent) {
		event.preventDefault();
		dragging = false;
		pick(event.dataTransfer?.files[0]);
	}

	async function upload(lobby: string, token: string): Promise<BoardSummary> {
		const zip = file!.name.toLowerCase().endsWith('.zip');
		let res: Response;
		try {
			res = await fetch(`/api/quiz/lobbies/${lobby}/board`, {
				method: 'POST',
				headers: { 'x-quiz-token': token, 'content-type': zip ? 'application/zip' : 'application/json' },
				body: file
			});
		} catch {
			throw new ApiError(tr('Der Server ist gerade nicht erreichbar. Bitte versuch es gleich nochmal.', 'The server can’t be reached right now. Please try again in a moment.'), 0);
		}
		const data = await res.json().catch(() => ({}));
		if (!res.ok) throw new ApiError(data.error ?? tr('Das Board konnte nicht geladen werden.', 'The board couldn’t be loaded.'), res.status);
		return data.board;
	}

	async function create(event: SubmitEvent) {
		event.preventDefault();
		if (choice === 'own' && (!file || fileError || preview?.problems.length)) {
			error = tr('Bitte erst ein gültiges Board auswählen.', 'Please pick a valid board first.');
			return;
		}
		busy = true;
		error = null;
		try {
			const lobby = await api<{ id: string; token: string }>('quiz/lobbies', {
				name,
				password: password || null,
				maxPlayers,
				answerTime,
				buzzerTime,
				preset: choice === 'own' ? presets[0].id : choice
			});
			keepSeat(lobby.id, { id: 'host', token: lobby.token });
			if (choice === 'own') await upload(lobby.id, lobby.token);
			await goto(playHref(lobby.id));
		} catch (err) {
			error = errorText(err);
		} finally {
			busy = false;
		}
	}

	const round1 = (p: Preset) => p.rounds[0].map((c) => c.name).join(' · ');
</script>

<svelte:head>
	<title>{tr('Lobby hosten', 'Host a lobby')} · Pixel-Quiz · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<GameShell {game} eyebrow={tr('Lobby hosten', 'Host a lobby')} jumps={false}>
	{#snippet aside()}
		<section class="rules" aria-labelledby="host-h">
			<h2 id="host-h" class="eyebrow">{tr('Als Host', 'As the host')}</h2>
			<ul>
				{#if i18n.lang === 'en'}
					<li>You moderate: only you see the answers.</li>
					<li>You click the question the player calls and reveal it. Before that you choose whether they answer first or everyone may buzz right away.</li>
					<li>Whoever may answer gets a countdown: the picker on reveal, the others on buzzing. It only shows the time; you can pause, reset or cancel it.</li>
					<li>Then you judge: right or wrong. Only you open the buzzer for everyone. “Close question” turns the buzzer off and shows everyone the solution; after that you close it for good.</li>
				{:else}
					<li>Du moderierst: nur du siehst die Antworten.</li>
				<li>Du klickst die Frage an, die der Spieler ansagt, und deckst sie auf. Vorher wählst du, ob er zuerst antwortet oder gleich alle buzzern dürfen.</li>
				<li>Wer antworten darf, bekommt einen Countdown: der Wähler beim Aufdecken, die anderen beim Buzzern. Er zeigt nur die Zeit; du kannst ihn anhalten, zurücksetzen oder abbrechen.</li>
				<li>Danach bewertest du: richtig oder falsch. Nur du gibst den Buzzer für alle frei. „Frage schließen“ schaltet den Buzzer ab und zeigt allen die Lösung, danach schließt du sie endgültig.</li>
				{/if}
			</ul>
			<p class="soft small">
				{tr('Die Lobby schließt, wenn du sie 2 Minuten verlässt. Hochgeladene Boards und Bilder werden dann gelöscht.', 'The lobby closes when you leave it for 2 minutes. Uploaded boards and pictures are deleted then.')}
			</p>
			<a class="back" href="/games/pixel-quiz/">{tr('← Zu den Lobbys', '← To the lobbies')}</a>
		</section>
	{/snippet}

	<div class="setup">
		{#if !account.ready}
			<div class="loading" aria-busy="true"><span class="skeleton"></span></div>
		{:else if !account.user}
			<div class="box flat">
				<p class="strong">{tr('Zum Hosten brauchst du ein Konto.', 'To host you need an account.')}</p>
				<p class="soft small">{tr('Mitspielen geht auch ohne, über die Lobby-Liste.', 'Playing works without one, from the lobby list.')}</p>
				<a class="btn small" data-tone="sky" href="/account/">{tr('Zum Konto →', 'To your account →')}</a>
			</div>
		{:else}
			<form class="box" onsubmit={create}>
				<div class="fields">
					<label>
						<span>{tr('Name der Lobby', 'Lobby name')}</span>
						<input class="input" bind:value={name} required minlength="2" maxlength="40" />
					</label>
					<label>
						<span>{tr('Passwort', 'Password')} <small>({tr('optional', 'optional')})</small></span>
						<input class="input" type="text" bind:value={password} maxlength="64" autocomplete="off" placeholder={tr('ohne Passwort offen', 'open without a password')} />
					</label>
					<label>
						<span>{tr('Spieler', 'Players')}</span>
						<select class="input" bind:value={maxPlayers}>
							{#each [2, 3, 4, 5, 6] as n (n)}<option value={n}>bis {n}</option>{/each}
						</select>
					</label>
				</div>

				<fieldset class="times">
					<legend>Countdown <small>({tr('gilt für das ganze Spiel', 'for the whole game')})</small></legend>
					{@render presets_(tr('Antwortzeit', 'Answer time'), tr('wenn der Wähler zuerst antwortet', 'when the picker answers first'), ANSWER_TIMES, answerTime, (s) => (answerTime = s))}
					{@render presets_(tr('Nach dem Buzzern', 'After a buzz'), tr('wenn jemand anderes gebuzzert hat', 'when someone else buzzed'), BUZZER_TIMES, buzzerTime, (s) => (buzzerTime = s))}
					<p class="soft small">
						{tr('Läuft die Zeit ab, passiert nichts von selbst: du entscheidest. Ändern geht nur mit einer neuen Lobby.', 'When the time runs out nothing happens by itself: you decide. Changing it takes a new lobby.')}
					</p>
				</fieldset>

				<fieldset class="boards">
					<legend>Board</legend>
					{#if presetError}<p class="error">{presetError}</p>{/if}
					{#each presets as preset (preset.id)}
						<label class="option" class:on={choice === preset.id}>
							<input type="radio" name="board" value={preset.id} bind:group={choice} />
							<span class="option-name">{st(preset.name)}</span>
							<span class="option-meta">{preset.rounds.length} {tr('Runden', 'rounds')} · {round1(preset)}</span>
						</label>
					{/each}
					<label
						class="option drop"
						class:on={choice === 'own'}
						class:dragging
						ondragover={(e) => (e.preventDefault(), (dragging = true))}
						ondragleave={() => (dragging = false)}
						ondrop={onDrop}
					>
						<input type="radio" name="board" value="own" bind:group={choice} />
						<span class="option-name">{tr('Eigenes Board', 'Your own board')}</span>
						<span class="option-meta">{tr('JSON oder ZIP (mit Bildern) hierher ziehen oder auswählen', 'Drag a JSON or ZIP (with pictures) here or choose one')}</span>
						<input
							class="file"
							type="file"
							accept=".json,.zip,application/json,application/zip"
							onchange={(e) => pick((e.currentTarget as HTMLInputElement).files?.[0])}
						/>
					</label>
					{#if choice === 'own'}
						<div class="preview" aria-live="polite">
							{#if file}<p class="soft small">{file.name} · {(file.size / 1024).toFixed(0)} KB</p>{/if}
							{#if fileError}<p class="error">{fileError}</p>{/if}
							{#if preview}
								<p class="strong">{preview.name}</p>
								{#each preview.rounds as round, r (r)}
									<p class="small">{tr('Runde', 'Round')} {r + 1}: {round.map((c) => `${c.name} (${c.questions})`).join(' · ')}</p>
								{/each}
								{#each preview.problems.slice(0, 6) as problem (problem)}<p class="error">{problem}</p>{/each}
								{#if preview.problems.length > 6}<p class="error">{tr(`… und ${preview.problems.length - 6} weitere`, `… and ${preview.problems.length - 6} more`)}</p>{/if}
							{:else if file && !fileError}
								<p class="small">{tr('Die ZIP wird beim Erstellen geprüft.', 'The ZIP is checked when the lobby is created.')}</p>
							{/if}
						</div>
					{/if}
				</fieldset>

				<button class="btn" data-tone={game.tone} disabled={busy || !presets.length}>{busy ? tr('Wird eröffnet …', 'Opening …') : tr('Lobby eröffnen', 'Open lobby')}</button>
				{#if error}<p class="error" role="alert">{error}</p>{/if}
			</form>
		{/if}
	</div>
</GameShell>

{#snippet presets_(label: string, hint: string, values: readonly number[], value: number, set: (s: number) => void)}
	<div class="time-row" role="radiogroup" aria-label={label}>
		<span class="time-label">{label} <small>{hint}</small></span>
		<div class="segmented">
			{#each values as s (s)}
				<button type="button" class="seg" role="radio" aria-checked={value === s} onclick={() => set(s)}>{s} s</button>
			{/each}
		</div>
	</div>
{/snippet}

<style>
	.setup {
		width: min(100%, 720px);
	}

	.fields {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
		gap: 12px 16px;
		margin-bottom: 18px;
	}

	label > span,
	legend {
		font-size: 0.85rem;
		font-weight: 800;
	}

	.fields label {
		display: grid;
		gap: 4px;
	}

	/* fill their column (the global .input is wider) and share one height, select included */
	.fields .input {
		width: calc(100% - 2 * var(--px));
		height: 48px;
		min-width: 0;
	}

	.times {
		display: grid;
		gap: 10px;
		margin: 0 0 18px;
		padding: 0;
		border: 0;
	}

	.times p {
		margin: 0;
	}

	.time-row {
		display: grid;
		gap: 4px;
	}

	.time-label {
		font-size: 0.85rem;
		font-weight: 700;
	}

	.time-label small,
	legend small {
		font-weight: 600;
		color: var(--ink-soft);
	}

	.segmented {
		display: flex;
		flex-wrap: wrap;
		justify-self: start;
		margin: 2px;
		box-shadow: var(--outline-thin);
	}

	.seg {
		min-width: 3.6rem;
		padding: 8px 10px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		font: inherit;
		font-weight: 800;
		cursor: pointer;
	}

	.seg + .seg {
		box-shadow: inset 2px 0 0 var(--line);
	}

	.seg[aria-checked='true'] {
		background: var(--gold);
		color: var(--on-tone);
	}

	.boards {
		display: grid;
		gap: 8px;
		margin: 0 0 16px;
		padding: 0;
		border: 0;
	}

	legend {
		margin-bottom: 6px;
	}

	.option {
		position: relative;
		display: grid;
		gap: 2px;
		padding: 10px 12px 10px 46px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
		cursor: pointer;
		transition: transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.option:hover {
			transform: translateY(-2px);
		}
	}

	.option.on {
		background: color-mix(in srgb, var(--diamond) 30%, var(--white));
		box-shadow: var(--outline-thin), inset 4px 0 0 var(--diamond);
	}

	.option input[type='radio'] {
		position: absolute;
		top: 10px;
		left: 12px;
		margin: 0;
	}

	.option-name {
		font-weight: 800;
	}

	.option-meta {
		font-size: 0.82rem;
		font-weight: 600;
		color: var(--ink-soft);
	}

	.drop.dragging {
		box-shadow: var(--outline-thin), 0 0 0 4px var(--gold);
	}

	.file {
		margin-top: 6px;
		font-size: 0.85rem;
	}

	.preview {
		padding: 10px 12px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.preview p,
	.box p {
		margin: 0 0 6px;
	}

	.strong {
		font-weight: 800;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
	}

	.error {
		margin: 6px 0 0;
		color: var(--redstone);
		font-weight: 700;
	}

	.rules ul {
		display: grid;
		gap: 8px;
		margin: 0 0 12px;
		padding-left: 1.1em;
		font-weight: 600;
	}

	.back {
		font-weight: 700;
	}

	.loading .skeleton {
		height: 240px;
	}
</style>
