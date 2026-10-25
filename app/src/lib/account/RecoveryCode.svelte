<script lang="ts">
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
			new Blob([`Wiederherstellungscode für dein Konto „${name}“ auf mrxmrq.de:\n\n${code}\n`], { type: 'text/plain' })
		)
	);
	$effect(() => () => URL.revokeObjectURL(file));
</script>

<div class="box recovery" data-tone="gold">
	<h2 class="h-title">Dein Wiederherstellungscode</h2>
	<p>
		Damit setzt du ein neues Passwort, falls du deins vergisst. Wir haben keine E-Mail-Adresse von dir: <strong
			>ohne diesen Code ist das Konto dann verloren.</strong
		> Er wird nur dieses eine Mal angezeigt.
	</p>
	<output class="code" aria-label="Wiederherstellungscode">{code}</output>
	<div class="actions">
		<button class="btn small" type="button" onclick={copy}>{copied ? 'Kopiert ✓' : 'Kopieren'}</button>
		<a class="btn small" href={file} download="mrxmrq-wiederherstellungscode-{name}.txt">Als Datei speichern</a>
	</div>
	<label class="check">
		<input type="checkbox" bind:checked={kept} />
		Ich habe den Code sicher aufbewahrt (z. B. im Passwort-Manager).
	</label>
	<button class="btn" data-tone="grass" type="button" disabled={!kept} onclick={onDone}>Weiter</button>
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
		display: flex;
		align-items: flex-start;
		gap: 10px;
		margin: 10px 0 14px;
		font-weight: 650;
	}

	.check input {
		width: 20px;
		height: 20px;
		margin: 2px 0 0;
		flex: none;
		accent-color: var(--ink);
	}

	.btn:disabled {
		opacity: 0.5;
		cursor: not-allowed;
		transform: none;
	}
</style>
