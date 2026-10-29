<script lang="ts">
	import { tr } from '$lib/i18n';
	/** Shows a new recovery code once; going on needs the promise that it has been kept. */
	let { code, name, onDone }: { code: string; name: string; onDone: () => void } = $props();

	let kept = $state(false);
	let copied = $state(false);

	async function copy() {
		try {
			await navigator.clipboard.writeText(code);
			copied = true;
			setTimeout(() => (copied = false), 2000);
		} catch {
			// no clipboard (http, old browser): the code can still be selected by hand
		}
	}

	const file = $derived(
		URL.createObjectURL(
			new Blob([`${tr(`Wiederherstellungscode für dein Konto „${name}“ auf mrxmrq.de:`, `Recovery code for your account “${name}” on mrxmrq.de:`)}\n\n${code}\n`], { type: 'text/plain' })
		)
	);
	$effect(() => () => URL.revokeObjectURL(file));
</script>

<div class="box recovery" data-tone="gold">
	<h2 class="h-title">{tr('Dein Wiederherstellungscode', 'Your recovery code')}</h2>
	<p>
		{tr(
			'Damit setzt du ein neues Passwort, falls du deins vergisst. Wir haben keine E-Mail-Adresse von dir:',
			'With it you set a new password if you forget yours. We have no email address of yours:'
		)}
		<strong>{tr('ohne diesen Code ist das Konto dann verloren.', 'without this code the account is lost then.')}</strong>
		{tr('Er wird nur dieses eine Mal angezeigt.', 'It is shown only this once.')}
	</p>
	<output class="code" aria-label={tr('Wiederherstellungscode', 'Recovery code')}>{code}</output>
	<div class="actions">
		<button class="btn small" type="button" onclick={copy}>{copied ? tr('Kopiert ✓', 'Copied ✓') : tr('Kopieren', 'Copy')}</button>
		<a class="btn small" href={file} download="mrxmrq-{tr('wiederherstellungscode', 'recovery-code')}-{name}.txt">{tr('Als Datei speichern', 'Save as a file')}</a>
	</div>
	<label class="check">
		<input type="checkbox" bind:checked={kept} />
		Ich habe den Code sicher aufbewahrt (z. B. im Passwort-Manager).
	</label>
	<button class="btn" data-tone="grass" type="button" disabled={!kept} onclick={onDone}>{tr('Weiter', 'Continue')}</button>
</div>

<style>
	.recovery {
		max-width: 640px;
	}

	.h-title {
		margin: 0 0 10px;
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	p {
		margin: 0 0 16px;
		font-weight: 550;
	}

	.code {
		display: block;
		padding: 14px 16px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline);
		margin: var(--px);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 28px;
		letter-spacing: 0;
		user-select: all;
		overflow-wrap: anywhere;
	}

	.actions {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 10px;
		margin: 14px 0 8px;
	}

	.check {
		margin: 10px 0 14px;
	}

	.btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
		transform: none;
	}
</style>
