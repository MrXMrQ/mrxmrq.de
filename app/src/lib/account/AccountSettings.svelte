<script lang="ts">
	import { locale, tr } from '$lib/i18n';
	import { account, api, errorText, type User } from '$lib/account.svelte';
	import Switch from '$lib/games/Switch.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import RecoveryCode from './RecoveryCode.svelte';

	/** Settings of the logged-in account; every card reports on its own. */
	let { user }: { user: User } = $props();

	class Task {
		busy = $state(false);
		error = $state('');
		ok = $state('');

		async run(fn: () => Promise<string | void>) {
			this.busy = true;
			this.error = this.ok = '';
			try {
				this.ok = (await fn()) ?? '';
			} catch (err) {
				this.error = errorText(err);
			} finally {
				this.busy = false;
			}
		}
	}

	const since = $derived(new Date(user.createdAt).toLocaleDateString(locale(), { dateStyle: 'long' }));

	// ----- logout -----
	const logoutTask = new Task();
	const logout = () =>
		logoutTask.run(async () => {
			await api('logout', {});
			account.user = null;
		});

	// ----- leaderboards -----
	const boardTask = new Task();
	const toggleBoards = (on: boolean) => {
		boardTask.run(async () => {
			account.user = (await api<{ user: User }>('settings', { leaderboards: on })).user;
		});
	};

	// ----- Sudoku replays -----
	const replayTask = new Task();
	const toggleReplays = (on: boolean) => {
		replayTask.run(async () => {
			account.user = (await api<{ user: User }>('settings', { replays: on })).user;
		});
	};

	// ----- password -----
	const pwTask = new Task();
	let current = $state('');
	let next = $state('');
	let repeat = $state('');
	const changePassword = (event: SubmitEvent) => {
		event.preventDefault();
		if (next !== repeat) {
			pwTask.ok = '';
			pwTask.error = tr('Die neuen Passwörter stimmen nicht überein.', 'The new passwords don’t match.');
			return;
		}
		pwTask.run(async () => {
			await api('password', { current, password: next });
			current = next = repeat = '';
			return tr('Passwort geändert. Auf anderen Geräten bist du jetzt abgemeldet.', 'Password changed. You’re now signed out on other devices.');
		});
	};

	// ----- recovery code -----
	const codeTask = new Task();
	let codePassword = $state('');
	let newCode = $state('');
	const renewCode = (event: SubmitEvent) => {
		event.preventDefault();
		codeTask.run(async () => {
			newCode = (await api<{ recoveryCode: string }>('recovery-code', { password: codePassword })).recoveryCode;
			codePassword = '';
		});
	};

	// ----- export (Art. 15/20 DSGVO) -----
	const exportTask = new Task();
	const download = () =>
		exportTask.run(async () => {
			const res = await fetch('/api/export');
			if (!res.ok) throw new Error('export');
			const url = URL.createObjectURL(await res.blob());
			const a = Object.assign(document.createElement('a'), { href: url, download: `mrxmrq-konto-${user.name}.json` });
			a.click();
			URL.revokeObjectURL(url);
		});

	// ----- delete (Art. 17 DSGVO) -----
	const deleteTask = new Task();
	let deletePassword = $state('');
	let sure = $state(false);
	const deleteAccount = (event: SubmitEvent) => {
		event.preventDefault();
		deleteTask.run(async () => {
			await api('delete', { password: deletePassword });
			account.user = null;
		});
	};
</script>

{#snippet status(task: Task)}
	{#if task.error}<p class="error" role="alert">{task.error}</p>{/if}
	{#if task.ok}<p class="ok" role="status">{task.ok}</p>{/if}
{/snippet}

{#if newCode}
	<RecoveryCode code={newCode} name={user.name} onDone={() => (newCode = '')} />
{:else}
	<div class="cards">
		<section class="box card profile" aria-labelledby="profile-h">
			<img src="/minecraft/head-fallback.svg" alt="" width="64" height="64" />
			<div>
				<h2 id="profile-h" class="name">{user.name}</h2>
				<p class="muted">{tr('Dabei seit', 'Member since')} {since}</p>
			</div>
			<button class="btn small" type="button" onclick={logout} disabled={logoutTask.busy}>{tr('Abmelden', 'Sign out')}</button>
			{@render status(logoutTask)}
		</section>

		<section class="box card" aria-labelledby="boards-h">
			<h2 id="boards-h" class="card-h"><span class="ico" data-tone="gold"><PixelIcon name="star" size={16} /></span>{tr('Bestenlisten', 'Leaderboards')}</h2>
			<Switch
				checked={user.leaderboards}
				label={tr('Mit meinem Namen auf Bestenlisten erscheinen', 'Appear on leaderboards with my name')}
				on={tr('Sichtbar', 'Visible')}
				off={tr('Versteckt', 'Hidden')}
				disabled={boardTask.busy}
				onchange={toggleBoards}
			/>
			<p class="muted small">
				{tr(
					'Gilt auch für „Spielen gerade“ bei Wordle und für dein Profil in der Spielerliste des Gamecenters. Ausgeschaltet zählen deine Ergebnisse, Serien und Coins weiter für dich, aber niemand sonst sieht sie.',
					'Also applies to “Playing now” in Wordle and to your profile in the Gamecenter’s player list. When off, your results, streaks and coins still count for you, but nobody else sees them.'
				)}
			</p>
			{@render status(boardTask)}
		</section>

		<section class="box card" aria-labelledby="replays-h">
			<h2 id="replays-h" class="card-h"><span class="ico" data-tone="sky"><PixelIcon name="screen" size={16} /></span>Sudoku-Replays</h2>
			<Switch
				checked={user.replays}
				label={tr('Meine Sudoku-Partien als Replay aufnehmen', 'Record my Sudoku games as replays')}
				on={tr('An', 'On')}
				off={tr('Aus', 'Off')}
				disabled={replayTask.busy}
				onchange={toggleReplays}
			/>
			<p class="muted small">
				{tr(
					'Aufgenommen werden deine Eingaben und Notizen mit Zeitpunkt, andere können die Partie dann Zug um Zug ansehen (nur wenn du auch auf Bestenlisten erscheinst). Ausgeschaltet wird nichts mehr aufgenommen und deine bisherigen Replays sieht nur noch du.',
					'What gets recorded are your entries and notes with their timing; others can then watch the game move by move (only if you appear on leaderboards too). When off, nothing new is recorded and only you see your earlier replays.'
				)}
			</p>
			{@render status(replayTask)}
		</section>

		<section class="box card" aria-labelledby="pw-h">
			<h2 id="pw-h" class="card-h"><span class="ico" data-tone="sky"><PixelIcon name="shield" size={16} /></span>{tr('Passwort ändern', 'Change password')}</h2>
			<form onsubmit={changePassword}>
				<input type="text" name="username" autocomplete="username" value={user.name} hidden />
				<label class="field"><span>{tr('Aktuelles Passwort', 'Current password')}</span>
					<input class="input" type="password" autocomplete="current-password" required bind:value={current} />
				</label>
				<label class="field"><span>{tr('Neues Passwort', 'New password')}</span>
					<input class="input" type="password" autocomplete="new-password" minlength="10" required bind:value={next} />
				</label>
				<label class="field"><span>{tr('Neues Passwort wiederholen', 'Repeat new password')}</span>
					<input class="input" type="password" autocomplete="new-password" required bind:value={repeat} />
				</label>
				{@render status(pwTask)}
				<button class="btn small" data-tone="sky" type="submit" disabled={pwTask.busy}>{tr('Ändern', 'Change')}</button>
			</form>
		</section>

		<section class="box card" aria-labelledby="code-h">
			<h2 id="code-h" class="card-h"><span class="ico" data-tone="emerald"><PixelIcon name="book" size={16} /></span>{tr('Wiederherstellung', 'Recovery')}</h2>
			<p class="muted small">{tr('Code verloren? Hol dir einen neuen; der alte gilt dann nicht mehr.', 'Lost your code? Get a new one; the old one stops working then.')}</p>
			<form onsubmit={renewCode}>
				<input type="text" name="username" autocomplete="username" value={user.name} hidden />
				<label class="field"><span>{tr('Passwort zur Bestätigung', 'Password to confirm')}</span>
					<input class="input" type="password" autocomplete="current-password" required bind:value={codePassword} />
				</label>
				{@render status(codeTask)}
				<button class="btn small" data-tone="emerald" type="submit" disabled={codeTask.busy}>{tr('Neuen Code erzeugen', 'Create a new code')}</button>
			</form>
		</section>

		<section class="box card" aria-labelledby="data-h">
			<h2 id="data-h" class="card-h"><span class="ico" data-tone="lapis"><PixelIcon name="chest" size={16} /></span>{tr('Deine Daten', 'Your data')}</h2>
			<p class="muted small">
				{tr(
					'Alles, was über dein Konto gespeichert ist, als Datei. Was wir speichern und warum, steht in der',
					'Everything stored about your account, as a file. What we store and why is in the'
				)}
				<a href="/datenschutz/">{tr('Datenschutzerklärung', 'privacy policy (German)')}</a>.
			</p>
			{@render status(exportTask)}
			<button class="btn small" type="button" onclick={download} disabled={exportTask.busy}>{tr('Daten herunterladen', 'Download data')}</button>
		</section>

		<section class="box card danger" aria-labelledby="delete-h">
			<h2 id="delete-h" class="card-h"><span class="ico" data-tone="redstone"><PixelIcon name="skull" size={16} /></span>{tr('Konto löschen', 'Delete account')}</h2>
			<p class="muted small">{tr('Sofort und endgültig: dein Konto und alles, was dazugehört.', 'Immediately and for good: your account and everything that belongs to it.')}</p>
			<form onsubmit={deleteAccount}>
				<input type="text" name="username" autocomplete="username" value={user.name} hidden />
				<label class="field"><span>{tr('Passwort zur Bestätigung', 'Password to confirm')}</span>
					<input class="input" type="password" autocomplete="current-password" required bind:value={deletePassword} />
				</label>
				<label class="check">
					<input type="checkbox" bind:checked={sure} />
					{tr('Ich weiß, dass das nicht rückgängig zu machen ist.', 'I know this can’t be undone.')}
				</label>
				{@render status(deleteTask)}
				<button class="btn small" data-tone="redstone" type="submit" disabled={!sure || deleteTask.busy}>{tr('Konto löschen', 'Delete account')}</button>
			</form>
		</section>
	</div>
{/if}

<style>
	.cards {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(320px, 100%), 1fr));
		gap: 24px 20px;
		align-items: start;
	}

	.card {
		display: grid;
		gap: 12px;
		min-width: 0;
	}

	/* the last card fills the row where three fit */
	@media (min-width: 1080px) {
		.danger {
			grid-column: span 2;
		}
	}

	/* one bar across all cards: head, name, logout on the right */
	.profile {
		grid-column: 1 / -1;
		grid-template-columns: auto minmax(0, 1fr) auto;
		align-items: center;
		column-gap: 18px;
	}

	.profile img {
		image-rendering: pixelated;
		box-shadow: var(--outline);
		margin: var(--px);
	}

	.profile .error {
		grid-column: 1 / -1;
	}

	@media (max-width: 560px) {
		.profile {
			grid-template-columns: auto minmax(0, 1fr);
		}

		.profile .btn {
			grid-column: 1 / -1;
		}
	}

	.name {
		margin: 0;
		font-size: var(--pix-3);
		line-height: 28px;
	}

	/* 16 characters do not fit next to the head on a phone */
	@media (max-width: 420px) {
		.name {
			font-size: var(--pix-2);
			line-height: 24px;
		}
	}

	.profile p {
		margin: 4px 0 0;
	}

	.card-h {
		display: flex;
		align-items: center;
		gap: 12px;
		margin: 0;
		font-size: var(--pix-2);
		line-height: 24px;
		text-transform: uppercase;
	}

	.ico {
		display: grid;
		place-items: center;
		width: 32px;
		height: 32px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.small:not(.btn) {
		margin: 0;
		font-size: 0.9rem;
	}

	form {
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
		margin-block: 0;
	}

	.btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.error,
	.ok {
		margin: 0;
		padding: 10px 12px;
		font-weight: 700;
	}

	.error {
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		box-shadow: inset 4px 0 0 var(--redstone);
	}

	.ok {
		background: color-mix(in srgb, var(--grass) 18%, var(--white));
		box-shadow: inset 4px 0 0 var(--grass);
	}

	.danger {
		box-shadow: var(--outline), var(--drop), inset 0 4px 0 var(--redstone);
	}
</style>
