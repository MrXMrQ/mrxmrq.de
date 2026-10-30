<script lang="ts">
	import { locale, tr } from '$lib/i18n';
	import { ApiError, errorText } from '$lib/account.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import { changeLink, deleteLink, type LinkChange } from './api';
	import CopyButton from './CopyButton.svelte';
	import LinkStats from './LinkStats.svelte';
	import {
		dateText,
		displayUrl,
		fromLocalInput,
		relative,
		shortUrl,
		STATES,
		toLocalInput,
		type Link,
		type Quota
	} from './logic';
	import QrCode from './QrCode.svelte';

	/** One of the owner's links: short link, destination, numbers, and what can be done with it. */
	let {
		link,
		origin,
		onChange,
		onDelete
	}: {
		link: Link;
		origin: string;
		onChange: (link: Link) => void;
		onDelete: (id: number, quota: Quota) => void;
	} = $props();

	let panel = $state<'stats' | 'qr' | 'edit' | 'delete' | null>(null);
	// phones: the rarer actions stay behind "Mehr", so a long list stays a list
	let more = $state(false);
	let busy = $state(false);
	let error = $state<{ text: string; field?: string } | null>(null);
	let message = $state('');

	// edit form
	let target = $state('');
	let expires = $state(false);
	let expiresAt = $state('');

	const url = $derived(shortUrl(origin, link));
	const look = $derived(STATES[link.state]);

	function open(which: typeof panel) {
		error = null;
		message = '';
		panel = panel === which ? null : which;
		if (panel === 'edit') {
			target = link.target;
			expires = !!link.expiresAt;
			expiresAt = link.expiresAt ? toLocalInput(link.expiresAt) : toLocalInput(new Date(Date.now() + 7 * 86400_000).toISOString());
		}
	}

	async function run(fn: () => Promise<void>) {
		busy = true;
		error = null;
		message = '';
		try {
			await fn();
		} catch (err) {
			error = { text: errorText(err), field: err instanceof ApiError ? err.field : undefined };
		} finally {
			busy = false;
		}
	}

	const update = (body: LinkChange, done: string) =>
		run(async () => {
			onChange((await changeLink(link.id, body)).link);
			message = done;
		});

	function save(event: SubmitEvent) {
		event.preventDefault();
		const body: LinkChange = {};
		if (target.trim() !== link.target) body.target = target;
		// compared at minute precision, as the input shows it
		const before = link.expiresAt ? toLocalInput(link.expiresAt) : '';
		if ((expires ? expiresAt : '') !== before) body.expiresAt = expires ? fromLocalInput(expiresAt) : null;
		if (!Object.keys(body).length) {
			panel = null;
			return;
		}
		run(async () => {
			onChange((await changeLink(link.id, body)).link);
			panel = null;
			message = tr('Gespeichert. Der Link leitet ab sofort so weiter.', 'Saved. The link redirects like this from now on.');
		});
	}

	const remove = () =>
		run(async () => {
			const res = await deleteLink(link.id);
			onDelete(link.id, res.quota);
		});
</script>

<!-- an opened panel (statistics, editing …) keeps the link still while you work in it -->
<article class="item box flat" class:dim={link.state !== 'active'} aria-labelledby="link-{link.id}" use:reveal={!panel}>
	<div class="main">
		<div class="top">
			<span class="sticker state" data-tone={look.tone} title={look.hint}>{look.label}</span>
			<a id="link-{link.id}" class="code mono" href={link.path} target="_blank" rel="noopener">/s/{link.code}</a>
		</div>
		<p class="target">
			<span class="arrow" aria-hidden="true">→</span>
			<a href={link.target} target="_blank" rel="noopener noreferrer nofollow" title={link.target}>{displayUrl(link.target)}</a>
		</p>
		<p class="meta">
			<span title={dateText(link.createdAt)}>{tr('erstellt', 'created')} {relative(link.createdAt)}</span>
			<span title={link.lastClickAt ? dateText(link.lastClickAt) : undefined}>
				{link.lastClickAt ? `${tr('zuletzt geöffnet', 'last opened')} ${relative(link.lastClickAt)}` : tr('noch nie geöffnet', 'never opened')}
			</span>
			{#if link.expiresAt}
				<span class:warn={link.state === 'expired'} title={dateText(link.expiresAt)}>
					{link.state === 'expired' ? tr('abgelaufen', 'expired') : tr('läuft ab', 'expires')}
					{relative(link.expiresAt)}
				</span>
			{/if}
		</p>
	</div>

	<div class="count">
		<span class="num">{link.clicks.toLocaleString(locale())}</span>
		<span class="lbl">{link.clicks === 1 ? tr('Aufruf', 'click') : tr('Aufrufe', 'clicks')}</span>
	</div>

	<div class="actions" class:more>
		<CopyButton text={url} />
		<button class="btn small" type="button" aria-expanded={panel === 'qr'} onclick={() => open('qr')}>QR</button>
		<button class="btn small toggle" type="button" aria-expanded={more} onclick={() => (more = !more)}>{more ? tr('Weniger', 'Less') : tr('Mehr', 'More')}</button>
		<button class="btn small extra" type="button" aria-expanded={panel === 'stats'} onclick={() => open('stats')}>{tr('Statistik', 'Statistics')}</button>
		{#if !link.blocked}
			<button class="btn small extra" type="button" aria-expanded={panel === 'edit'} onclick={() => open('edit')}>{tr('Bearbeiten', 'Edit')}</button>
			{#if link.enabled}
				<button class="btn small extra" type="button" disabled={busy} onclick={() => update({ enabled: false }, tr('Ausgeschaltet: der Link leitet nicht mehr weiter.', 'Turned off: the link no longer redirects.'))}
					>{tr('Ausschalten', 'Turn off')}</button
				>
			{:else}
				<button class="btn small extra" type="button" data-tone="grass" disabled={busy} onclick={() =>
						update(
							{ enabled: true },
							link.state === 'expired'
								? tr('Eingeschaltet, aber abgelaufen: setz unter „Bearbeiten“ ein neues Datum.', 'Turned on, but expired: set a new date under “Edit”.')
								: tr('Eingeschaltet: der Link leitet wieder weiter.', 'Turned on: the link redirects again.')
						)}>{tr('Einschalten', 'Turn on')}</button
				>
			{/if}
		{/if}
		<button class="btn small extra" type="button" data-tone="redstone" aria-expanded={panel === 'delete'} onclick={() => open('delete')}>{tr('Löschen', 'Delete')}</button>
	</div>

	{#if link.blocked}
		<p class="blocked">
			{tr(
				'Dieser Link wurde wegen eines Verstoßes gegen die Regeln gesperrt (zum Beispiel Phishing oder Schadsoftware) und leitet nicht mehr weiter. Du kannst ihn nur noch löschen.',
				'This link was blocked for breaking the rules (for example phishing or malware) and no longer redirects. You can only delete it.'
			)}
		</p>
	{/if}

	{#if message}<p class="ok" role="status">{message}</p>{/if}
	{#if error && panel !== 'edit'}<p class="error" role="alert">{error.text}</p>{/if}

	{#if panel === 'stats'}
		<div class="panel"><LinkStats {link} /></div>
	{:else if panel === 'qr'}
		<div class="panel qr">
			<QrCode text={url} name={link.code} />
			<p class="muted fine">{tr('Zum Ausdrucken oder für Folien. Der Code bleibt gleich, auch wenn du das Ziel änderst.', 'For printing or slides. The code stays the same even if you change the destination.')}</p>
		</div>
	{:else if panel === 'edit'}
		<form class="panel edit" onsubmit={save}>
			<label class="field">
				<span>{tr('Ziel', 'Destination')}</span>
				<input
					class="input"
					type="text"
					inputmode="url"
					spellcheck="false"
					maxlength="2048"
					required
					bind:value={target}
					aria-invalid={error?.field === 'target'}
				/>
			</label>
			<div class="field">
				<label class="check">
					<input type="checkbox" bind:checked={expires} />
					<span>{tr('Läuft ab', 'Expires')}</span>
				</label>
				{#if expires}
					<input class="input" type="datetime-local" required bind:value={expiresAt} aria-label={tr('Ablaufdatum', 'Expiry date')} aria-invalid={error?.field === 'expiresAt'} />
				{/if}
			</div>
			<p class="muted fine">{tr('Der Code bleibt; wer den Link schon hat, landet ab sofort beim neuen Ziel.', 'The code stays; whoever already has the link lands at the new destination from now on.')}</p>
			{#if error}<p class="error" role="alert">{error.text}</p>{/if}
			<div class="row">
				<button class="btn small" data-tone="diamond" type="submit" disabled={busy}>{tr('Speichern', 'Save')}</button>
				<button class="btn small" type="button" onclick={() => (panel = null)}>{tr('Abbrechen', 'Cancel')}</button>
			</div>
		</form>
	{:else if panel === 'delete'}
		<div class="panel confirm" role="alertdialog" aria-labelledby="del-{link.id}">
			<p id="del-{link.id}">
				<strong>{tr(`/s/${link.code} wirklich löschen?`, `Really delete /s/${link.code}?`)}</strong>
				{tr(
					'Der Link führt dann nirgends mehr hin, seine Statistik ist weg, und der Code wird wieder frei.',
					'The link then leads nowhere, its statistics are gone, and the code becomes free again.'
				)}
			</p>
			<div class="row">
				<button class="btn small" data-tone="redstone" type="button" disabled={busy} onclick={remove}>{tr('Ja, löschen', 'Yes, delete')}</button>
				<button class="btn small" type="button" onclick={() => (panel = null)}>{tr('Behalten', 'Keep')}</button>
			</div>
		</div>
	{/if}
</article>

<style>
	.item {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		gap: 10px 20px;
		padding: 16px 18px;
		background: var(--white);
		color: var(--ink);
	}

	.dim .main {
		opacity: 0.75;
	}

	.main {
		display: grid;
		gap: 6px;
		min-width: 0;
	}

	.top {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 12px;
	}

	.state {
		padding: 2px 8px;
		font-family: var(--font-body);
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.code {
		color: inherit;
		line-height: 24px;
		overflow-wrap: anywhere;
		text-underline-offset: 4px;
	}

	.target {
		display: flex;
		gap: 8px;
		margin: 0;
		min-width: 0;
		font-weight: 600;
	}

	.target a {
		color: var(--ink-soft);
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.arrow {
		flex: none;
	}

	.meta {
		display: flex;
		flex-wrap: wrap;
		gap: 2px 16px;
		margin: 0;
		font-size: 0.85rem;
		color: var(--ink-soft);
	}

	.warn {
		color: var(--ink);
		font-weight: 700;
	}

	.count {
		display: grid;
		justify-items: end;
		align-content: start;
		gap: 4px;
	}

	.count .num {
		font-size: var(--pix-3);
		line-height: 28px;
	}

	.lbl {
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.actions {
		grid-column: 1 / -1;
		display: flex;
		flex-wrap: wrap;
		gap: 2px;
	}

	.actions .btn,
	.row .btn {
		margin-block: 0;
	}

	.toggle {
		display: none;
	}

	.btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.panel {
		grid-column: 1 / -1;
		padding-top: 14px;
		border-top: 2px dashed color-mix(in srgb, var(--line) 25%, transparent);
	}

	.panel.qr {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 16px 24px;
	}

	.panel.qr p {
		max-width: 36ch;
	}

	.edit {
		display: grid;
		gap: 12px;
	}

	.field {
		display: grid;
		gap: 6px;
		font-weight: 700;
	}

	.field .input {
		width: min(calc(100% - var(--px) * 2), 640px);
	}

	.row {
		display: flex;
		flex-wrap: wrap;
		gap: 4px;
	}

	.confirm p {
		margin: 0 0 12px;
	}

	.fine {
		margin: 0;
		font-size: 0.85rem;
	}

	.input[aria-invalid='true'] {
		box-shadow: var(--outline), 0 0 0 calc(var(--px) + 3px) var(--redstone);
	}

	.error,
	.ok,
	.blocked {
		grid-column: 1 / -1;
		margin: 0;
		padding: 10px 12px;
		font-weight: 700;
	}

	.error,
	.blocked {
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		box-shadow: inset 4px 0 0 var(--redstone);
	}

	.ok {
		background: color-mix(in srgb, var(--grass) 18%, var(--white));
		box-shadow: inset 4px 0 0 var(--grass);
	}

	/* phones: the actions as an even grid instead of ragged rows */
	@media (max-width: 560px) {
		.item {
			padding: 14px;
		}

		.actions {
			display: grid;
			grid-template-columns: minmax(0, 1.5fr) minmax(0, 0.8fr) minmax(0, 1.1fr);
			gap: 6px 4px;
		}

		.toggle {
			display: inline-flex;
		}

		.actions:not(.more) .extra {
			display: none;
		}

		.actions.more .extra {
			grid-column: span 3;
		}

		.actions :global(.btn) {
			padding-inline: 6px;
		}
	}
</style>
