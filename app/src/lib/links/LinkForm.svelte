<script lang="ts">
	import { tr } from '$lib/i18n';
	import { ApiError, errorText } from '$lib/account.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { createLink } from './api';
	import CopyButton from './CopyButton.svelte';
	import { displayUrl, fromLocalInput, shortUrl, toLocalInput, type Link, type Quota } from './logic';
	import QrCode from './QrCode.svelte';

	/** New short link: destination, optional wished-for name and expiry; then the result to copy. */
	let {
		origin,
		quota,
		onCreated
	}: { origin: string; quota: Quota | null; onCreated: (link: Link, quota: Quota) => void } = $props();

	let target = $state('');
	let alias = $state('');
	let expires = $state(false);
	let expiresAt = $state('');
	let busy = $state(false);
	let error = $state<{ text: string; field?: string } | null>(null);
	let created = $state<Link | null>(null);
	let urlInput = $state<HTMLInputElement>();

	// the earliest and a sensible default expiry: in an hour, in a week
	const minExpiry = () => toLocalInput(new Date(Date.now() + 3600_000).toISOString());
	function toggleExpiry() {
		if (expires && !expiresAt) expiresAt = toLocalInput(new Date(Date.now() + 7 * 86400_000).toISOString());
	}

	async function submit(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		error = null;
		try {
			const res = await createLink({
				target,
				...(alias.trim() ? { alias: alias.trim() } : {}),
				...(expires && expiresAt ? { expiresAt: fromLocalInput(expiresAt) ?? '' } : {})
			});
			created = res.link;
			onCreated(res.link, res.quota);
			target = alias = '';
			expires = false;
			expiresAt = '';
		} catch (err) {
			error = { text: errorText(err), field: err instanceof ApiError ? err.field : undefined };
		} finally {
			busy = false;
		}
	}

	function another() {
		created = null;
		queueMicrotask(() => urlInput?.focus());
	}

	const full = $derived(quota ? quota.total >= quota.max || quota.today >= quota.perDay : false);
</script>

{#if created}
	{@const url = shortUrl(origin, created)}
	<div class="box result" data-tone="diamond" role="status" use:reveal>
		<div class="text">
			<p class="eyebrow">{tr('Dein Kurzlink ist fertig', 'Your short link is ready')}</p>
			<a class="short mono" href={created.path} target="_blank" rel="noopener">{url.replace(/^https?:\/\//, '')}</a>
			<p class="to">→ <span>{displayUrl(created.target)}</span></p>
			<div class="actions">
				<CopyButton text={url} label={tr('Link kopieren', 'Copy link')} />
				<button class="btn small" type="button" onclick={another}>{tr('Noch einen', 'Another one')}</button>
			</div>
		</div>
		<QrCode text={url} name={created.code} />
	</div>
{:else}
	<form class="box form" onsubmit={submit} novalidate use:reveal>
		<label class="field">
			<span>{tr('Lange Adresse', 'Long address')}</span>
			<input
				bind:this={urlInput}
				class="input big"
				type="text"
				inputmode="url"
				autocomplete="url"
				spellcheck="false"
				maxlength="2048"
				placeholder="https://…"
				required
				bind:value={target}
				aria-invalid={error?.field === 'target'}
				aria-describedby={error?.field === 'target' ? 'link-error' : undefined}
			/>
		</label>

		<div class="row">
			<label class="field alias">
				<span>{tr('Wunschname', 'Custom name')} <small>({tr('optional', 'optional')})</small></span>
				<span class="prefixed">
					<span class="prefix mono" aria-hidden="true">/s/</span>
					<input
						class="input"
						type="text"
						autocomplete="off"
						spellcheck="false"
						maxlength="32"
						placeholder={tr('zufällig', 'random')}
						bind:value={alias}
						aria-invalid={error?.field === 'alias'}
						aria-describedby="alias-hint"
					/>
				</span>
				<small id="alias-hint" class="hint">{tr('3–32 Zeichen: Buchstaben, Ziffern, - und _', '3–32 characters: letters, digits, - and _')}</small>
			</label>

			<div class="field expiry">
				<label class="check">
					<input type="checkbox" bind:checked={expires} onchange={toggleExpiry} />
					<span>{tr('Läuft ab', 'Expires')}</span>
				</label>
				{#if expires}
					<input
						class="input"
						type="datetime-local"
						min={minExpiry()}
						required
						bind:value={expiresAt}
						aria-label={tr('Ablaufdatum', 'Expiry date')}
						aria-invalid={error?.field === 'expiresAt'}
					/>
				{:else}
					<small class="hint">{tr('Ohne Datum gilt der Link, bis du ihn ausschaltest oder löschst.', 'Without a date the link works until you turn it off or delete it.')}</small>
				{/if}
			</div>
		</div>

		{#if error}<p id="link-error" class="error" role="alert">{error.text}</p>{/if}

		<div class="submit">
			<button class="btn" data-tone="diamond" type="submit" disabled={busy || !target.trim() || full}>
				<PixelIcon name="link" size={16} /> {tr('Kürzen', 'Shorten')}
			</button>
			{#if quota}
				<small class="muted">
					{#if full}
						{tr(
							`Grenze erreicht: höchstens ${quota.perDay} neue Links in 24 Stunden und ${quota.max} insgesamt.`,
							`Limit reached: at most ${quota.perDay} new links in 24 hours and ${quota.max} in total.`
						)}
					{:else}
						{tr(
							`Heute noch ${quota.perDay - quota.today} von ${quota.perDay} · ${quota.total} von ${quota.max} Links`,
							`${quota.perDay - quota.today} of ${quota.perDay} left today · ${quota.total} of ${quota.max} links`
						)}
					{/if}
				</small>
			{/if}
		</div>
	</form>
{/if}

<style>
	.form {
		display: grid;
		gap: 18px;
	}

	.field {
		display: grid;
		gap: 6px;
		font-weight: 700;
		min-width: 0;
	}

	.field small {
		font-weight: 500;
	}

	.field .input {
		width: calc(100% - var(--px) * 2);
	}

	.input.big {
		font-size: 1.1rem;
		padding-block: 14px;
	}

	.row {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		gap: 18px 24px;
		align-items: start;
	}

	@media (max-width: 640px) {
		.row {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.prefixed {
		display: flex;
		align-items: center;
	}

	.prefix {
		align-self: stretch;
		display: grid;
		place-items: center;
		padding-inline: 10px;
		background: var(--paper-2);
		box-shadow: var(--outline);
		margin: var(--px) 0 var(--px) var(--px);
	}

	.prefixed .input {
		flex: 1;
		min-width: 0;
	}

	.hint {
		color: var(--ink-soft);
		font-size: 0.85rem;
	}

	.submit {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 8px 16px;
	}

	.submit .btn {
		margin-block: 0;
	}

	.btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.input[aria-invalid='true'] {
		box-shadow: var(--outline), 0 0 0 calc(var(--px) + 3px) var(--redstone);
	}

	.error {
		margin: 0;
		padding: 10px 12px;
		font-weight: 700;
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		box-shadow: inset 4px 0 0 var(--redstone);
	}

	.result {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 20px 32px;
	}

	.result .text {
		display: grid;
		gap: 10px;
		min-width: 0;
		flex: 1 1 280px;
	}

	.result .eyebrow {
		margin: 0;
	}

	.short {
		color: inherit;
		font-size: var(--pix-3);
		line-height: 28px;
		overflow-wrap: anywhere;
		text-decoration-thickness: 3px;
		text-underline-offset: 5px;
	}

	@media (max-width: 480px) {
		.short {
			font-size: var(--pix-2);
			line-height: 24px;
		}
	}

	.to {
		margin: 0;
		font-weight: 650;
		overflow-wrap: anywhere;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
		margin-top: 6px;
	}

	.actions .btn {
		margin-block: 0;
	}
</style>
