<script lang="ts">
	import { tr } from '$lib/i18n';
	import { errorText } from '$lib/account.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { checkLink, reportLink } from './api';
	import { codeFrom, displayUrl, STATES, type CheckResult } from './logic';

	/** Where does a short link lead? Shown without following it, with a way to report it. */
	let { initial = '' }: { initial?: string } = $props();

	let text = $state('');
	let result = $state<CheckResult | null>(null);
	let error = $state('');
	let busy = $state(false);
	let reported = $state<'no' | 'asking' | 'done'>('no');

	async function check(event?: SubmitEvent) {
		event?.preventDefault();
		const code = codeFrom(text);
		result = null;
		reported = 'no';
		if (!code) {
			error = tr('Gib einen Kurzlink wie mrxmrq.de/s/abc2345 oder nur den Code ein.', 'Enter a short link like mrxmrq.de/s/abc2345 or just the code.');
			return;
		}
		busy = true;
		error = '';
		try {
			result = await checkLink(code);
		} catch (err) {
			error = errorText(err);
		} finally {
			busy = false;
		}
	}

	async function report() {
		if (!result) return;
		busy = true;
		try {
			await reportLink(result.code);
			reported = 'done';
		} catch (err) {
			error = errorText(err);
		} finally {
			busy = false;
		}
	}

	// a status page sends visitors here with the code of the dead link
	$effect(() => {
		if (initial) {
			text = initial;
			check();
		}
	});
</script>

<div class="check box" use:reveal>
	<form onsubmit={check}>
		<label class="field">
			<span>{tr('Kurzlink oder Code', 'Short link or code')}</span>
			<span class="row">
				<input
					class="input"
					type="text"
					autocomplete="off"
					spellcheck="false"
					maxlength="200"
					placeholder="mrxmrq.de/s/…"
					bind:value={text}
				/>
				<button class="btn small" type="submit" disabled={busy || !text.trim()}>{tr('Prüfen', 'Check')}</button>
			</span>
		</label>
	</form>

	{#if error}<p class="error" role="alert">{error}</p>{/if}

	{#if result}
		{@const look = STATES[result.state]}
		<div class="result" role="status">
			<p class="line">
				<span class="mono">/s/{result.code}</span>
				<span class="sticker" data-tone={look.tone}>{look.label}</span>
			</p>
			{#if result.target}
				<p class="to">{tr('führt zu', 'leads to')} <strong>{displayUrl(result.target)}</strong></p>
				<p class="muted fine">{tr('Prüf die Domain, bevor du irgendwo Passwörter oder Zahlungsdaten eingibst.', 'Check the domain before you enter passwords or payment details anywhere.')}</p>
			{:else}
				<p class="to">{look.hint}: {tr('der Link leitet gerade nirgendwohin weiter.', 'the link doesn’t redirect anywhere right now.')}</p>
			{/if}

			{#if reported === 'done'}
				<p class="ok">{tr('Danke, die Meldung ist angekommen. Wir sehen uns den Link an.', 'Thanks, the report arrived. We’ll look at the link.')}</p>
			{:else if reported === 'asking'}
				<div class="ask">
					<p>{tr('Führt der Link zu Phishing, Schadsoftware, Betrug oder Spam? Dann melde ihn, wir prüfen und sperren ihn.', 'Does the link lead to phishing, malware, fraud or spam? Then report it; we’ll check and block it.')}</p>
					<button class="btn small" data-tone="redstone" type="button" disabled={busy} onclick={report}>{tr('Link melden', 'Report link')}</button>
					<button class="btn small" type="button" onclick={() => (reported = 'no')}>{tr('Abbrechen', 'Cancel')}</button>
				</div>
			{:else if result.state !== 'blocked'}
				<button class="link-btn" type="button" onclick={() => (reported = 'asking')}>{tr('Link melden …', 'Report link …')}</button>
			{/if}
		</div>
	{/if}
</div>

<style>
	.check {
		display: grid;
		gap: 14px;
		max-width: 720px;
	}

	form {
		display: grid;
	}

	.field {
		display: grid;
		gap: 6px;
		font-weight: 700;
	}

	.row {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px;
	}

	.row .input {
		flex: 1 1 220px;
		width: auto;
	}

	.row .btn {
		margin-block: 0;
	}

	.btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.result {
		display: grid;
		gap: 8px;
		padding-top: 12px;
		border-top: 2px dashed color-mix(in srgb, var(--line) 25%, transparent);
	}

	.result p {
		margin: 0;
	}

	.line {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 12px;
	}

	.sticker {
		padding: 2px 8px;
		font-family: var(--font-body);
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.to {
		overflow-wrap: anywhere;
	}

	.fine {
		font-size: 0.85rem;
	}

	.ask {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 8px;
	}

	.ask p {
		flex-basis: 100%;
		margin-bottom: 4px;
	}

	.ask .btn {
		margin-block: 0;
	}

	.link-btn {
		justify-self: start;
		padding: 0;
		border: 0;
		background: none;
		color: var(--ink-soft);
		font: inherit;
		font-size: 0.85rem;
		font-weight: 700;
		text-decoration: underline;
		cursor: pointer;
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
</style>
