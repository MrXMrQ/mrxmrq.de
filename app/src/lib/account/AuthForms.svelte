<script lang="ts">
	import { account, api, ApiError, errorText, type User } from '$lib/account.svelte';
	import RecoveryCode from './RecoveryCode.svelte';

	/** Login, sign-up and password reset with the recovery code (logged-out visitors). */

	type Mode = 'login' | 'register' | 'recover';
	const MODES: { id: Mode; label: string }[] = [
		{ id: 'login', label: 'Anmelden' },
		{ id: 'register', label: 'Registrieren' },
		{ id: 'recover', label: 'Passwort vergessen' }
	];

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
		if (mode !== 'login' && password !== repeat) return fail('Die Passwörter stimmen nicht überein.', 'repeat');
		if (mode !== 'login' && password.length < 10) return fail('Das Passwort braucht mindestens 10 Zeichen.', 'password');
		if (mode === 'register' && !adult) return fail('Ein Konto gibt es erst ab 18 Jahren.', 'adult');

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
		<div class="modes" role="group" aria-label="Was möchtest du tun?">
			{#each MODES as m (m.id)}
				<button type="button" class="mode" aria-pressed={mode === m.id} onclick={() => switchTo(m.id)}>{m.label}</button>
			{/each}
		</div>

		<form onsubmit={submit} novalidate>
			{#if mode === 'recover'}
				<p class="intro">Mit deinem Wiederherstellungscode setzt du ein neues Passwort.</p>
			{/if}

			<label class="field">
				<span>Benutzername</span>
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
				{#if mode === 'register'}<small>3–16 Zeichen: Buchstaben, Ziffern oder _. Erscheint auf den Bestenlisten.</small>{/if}
			</label>

			{#if mode === 'recover'}
				<label class="field">
					<span>Wiederherstellungscode</span>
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
				<span>{mode === 'recover' ? 'Neues Passwort' : 'Passwort'}</span>
				<input
					class="input"
					type="password"
					autocomplete={mode === 'login' ? 'current-password' : 'new-password'}
					maxlength="128"
					required
					aria-invalid={invalid('password')}
					bind:value={password}
				/>
				{#if mode !== 'login'}<small>Mindestens 10 Zeichen. Am besten ein Passwort-Manager.</small>{/if}
			</label>

			{#if mode !== 'login'}
				<label class="field">
					<span>Passwort wiederholen</span>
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
					Ich bin mindestens 18 Jahre alt.
				</label>
				<p class="note">
					Wir speichern nur deinen Namen und dein Passwort als Hash, keine E-Mail-Adresse. Mehr dazu in der
					<a href="/datenschutz/">Datenschutzerklärung</a>.
				</p>
			{/if}

			{#if error}<p class="error" role="alert">{error}</p>{/if}

			<button class="btn" data-tone="sky" type="submit" disabled={busy}>
				{busy ? 'Moment …' : mode === 'login' ? 'Anmelden' : mode === 'register' ? 'Konto anlegen' : 'Passwort setzen'}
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

	.check {
		display: flex;
		align-items: flex-start;
		gap: 10px;
		font-weight: 650;
	}

	.check input {
		width: 20px;
		height: 20px;
		margin: 2px 0 0;
		flex: none;
		accent-color: var(--ink);
	}

	.check.invalid {
		color: var(--redstone);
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
