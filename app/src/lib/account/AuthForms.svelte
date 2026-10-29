<script lang="ts">
	import { tr } from '$lib/i18n';
	import { account, api, ApiError, errorText, type User } from '$lib/account.svelte';
	import RecoveryCode from './RecoveryCode.svelte';

	/** Login, sign-up and password reset with the recovery code (logged-out visitors). */

	type Mode = 'login' | 'register' | 'recover';
	const MODES: { id: Mode; label: string }[] = $derived([
		{ id: 'login', label: tr('Anmelden', 'Sign in') },
		{ id: 'register', label: tr('Registrieren', 'Sign up') },
		{ id: 'recover', label: tr('Passwort vergessen', 'Forgot password') }
	]);

	let mode = $state<Mode>('login');
	let name = $state('');
	let password = $state('');
	let repeat = $state('');
	let code = $state('');
	let adult = $state(false);

	let busy = $state(false);
	let error = $state('');
	let field = $state<string | undefined>();

	// after sign-up or reset: show the new recovery code before going on
	let pending = $state<{ user: User; code: string } | null>(null);

	function switchTo(next: Mode) {
		mode = next;
		error = '';
		field = undefined;
		password = repeat = code = '';
	}

	function fail(message: string, f?: string) {
		error = message;
		field = f;
	}

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		error = '';
		field = undefined;
		if (mode !== 'login' && password !== repeat) return fail(tr('Die Passwörter stimmen nicht überein.', 'The passwords don’t match.'), 'repeat');
		if (mode !== 'login' && password.length < 10) return fail(tr('Das Passwort braucht mindestens 10 Zeichen.', 'The password needs at least 10 characters.'), 'password');
		if (mode === 'register' && !adult) return fail(tr('Ein Konto gibt es erst ab 18 Jahren.', 'Accounts are only for people 18 and over.'), 'adult');

		busy = true;
		try {
			if (mode === 'login') {
				account.user = (await api<{ user: User }>('login', { name, password })).user;
			} else {
				const body = mode === 'register' ? { name, password, adult } : { name, code, password };
				const res = await api<{ user: User; recoveryCode: string }>(mode, body);
				pending = { user: res.user, code: res.recoveryCode };
			}
		} catch (err) {
			fail(errorText(err), err instanceof ApiError ? err.field : undefined);
		} finally {
			busy = false;
		}
	}

	const invalid = (f: string) => (field === f ? 'true' : undefined);
</script>

{#if pending}
	<RecoveryCode code={pending.code} name={pending.user.name} onDone={() => (account.user = pending?.user ?? null)} />
{:else}
	<div class="box auth">
		<div class="modes" role="group" aria-label={tr('Was möchtest du tun?', 'What would you like to do?')}>
			{#each MODES as m (m.id)}
				<button type="button" class="mode" aria-pressed={mode === m.id} onclick={() => switchTo(m.id)}>{m.label}</button>
			{/each}
		</div>

		<form onsubmit={submit} novalidate>
			{#if mode === 'recover'}
				<p class="intro">{tr('Mit deinem Wiederherstellungscode setzt du ein neues Passwort.', 'With your recovery code you set a new password.')}</p>
			{/if}

			<label class="field">
				<span>{tr('Benutzername', 'Username')}</span>
				<input
					class="input"
					name="username"
					autocomplete="username"
					autocapitalize="none"
					spellcheck="false"
					maxlength="16"
					required
					aria-invalid={invalid('name')}
					bind:value={name}
				/>
				{#if mode === 'register'}<small>{tr('3–16 Zeichen: Buchstaben, Ziffern oder _. Erscheint auf den Bestenlisten.', '3–16 characters: letters, digits or _. Shown on the leaderboards.')}</small>{/if}
			</label>

			{#if mode === 'recover'}
				<label class="field">
					<span>{tr('Wiederherstellungscode', 'Recovery code')}</span>
					<input
						class="input mono-input"
						autocomplete="off"
						autocapitalize="characters"
						spellcheck="false"
						placeholder="XXXX-XXXX-XXXX-XXXX-XXXX"
						required
						bind:value={code}
					/>
				</label>
			{/if}

			<label class="field">
				<span>{mode === 'recover' ? tr('Neues Passwort', 'New password') : tr('Passwort', 'Password')}</span>
				<input
					class="input"
					type="password"
					autocomplete={mode === 'login' ? 'current-password' : 'new-password'}
					maxlength="128"
					required
					aria-invalid={invalid('password')}
					bind:value={password}
				/>
				{#if mode !== 'login'}<small>{tr('Mindestens 10 Zeichen. Am besten ein Passwort-Manager.', 'At least 10 characters. A password manager is best.')}</small>{/if}
			</label>

			{#if mode !== 'login'}
				<label class="field">
					<span>{tr('Passwort wiederholen', 'Repeat password')}</span>
					<input
						class="input"
						type="password"
						autocomplete="new-password"
						maxlength="128"
						required
						aria-invalid={invalid('repeat')}
						bind:value={repeat}
					/>
				</label>
			{/if}

			{#if mode === 'register'}
				<label class="check" class:invalid={field === 'adult'}>
					<input type="checkbox" bind:checked={adult} />
					{tr('Ich bin mindestens 18 Jahre alt.', 'I am at least 18 years old.')}
				</label>
				<p class="note">
					{tr(
						'Wir speichern nur deinen Namen und dein Passwort als Hash, keine E-Mail-Adresse. Mehr dazu in der',
						'We only store your name and your password as a hash, no email address. More in the'
					)}
					<a href="/datenschutz/">{tr('Datenschutzerklärung', 'privacy policy (German)')}</a>.
				</p>
			{/if}

			{#if error}<p class="error" role="alert">{error}</p>{/if}

			<button class="btn" data-tone="sky" type="submit" disabled={busy}>
				{busy
					? tr('Moment …', 'One moment …')
					: mode === 'login'
						? tr('Anmelden', 'Sign in')
						: mode === 'register'
							? tr('Konto anlegen', 'Create account')
							: tr('Passwort setzen', 'Set password')}
			</button>
		</form>
	</div>
{/if}

<style>
	.auth {
		max-width: 520px;
	}

	.modes {
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
		margin: 2px 2px 22px;
		padding: 4px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
	}

	.mode {
		flex: 1 1 auto;
		padding: 8px 10px;
		border: 0;
		background: none;
		color: var(--ink);
		font-weight: 800;
		font-size: 0.9rem;
		cursor: pointer;
		transition: background var(--fast) var(--ease);
	}

	.mode:hover {
		background: var(--white);
	}

	.mode[aria-pressed='true'] {
		background: var(--sky);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	form {
		display: grid;
		gap: 14px;
	}

	.intro,
	.note {
		margin: 0;
		font-weight: 550;
	}

	.note {
		font-size: 0.88rem;
		color: var(--ink-soft);
	}

	.field {
		display: grid;
		gap: 6px;
	}

	.field > span {
		font-weight: 750;
	}

	.field small {
		color: var(--ink-soft);
		font-size: 0.82rem;
	}

	.field .input {
		width: calc(100% - var(--px) * 2);
	}

	.input[aria-invalid='true'] {
		box-shadow: var(--outline), 0 0 0 calc(var(--px) + 3px) var(--redstone);
	}

	.mono-input {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		text-transform: uppercase;
	}

	.check.invalid {
		color: var(--redstone);
	}

	.check.invalid input {
		box-shadow: 0 -2px 0 0 var(--redstone), 0 2px 0 0 var(--redstone), -2px 0 0 0 var(--redstone), 2px 0 0 0 var(--redstone);
	}

	.error {
		margin: 0;
		padding: 10px 12px;
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		box-shadow: inset 4px 0 0 var(--redstone);
		font-weight: 700;
	}

	.btn {
		justify-self: start;
	}

	.btn:disabled {
		opacity: 0.6;
		cursor: wait;
	}
</style>
