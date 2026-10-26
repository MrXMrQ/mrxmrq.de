<script lang="ts">
	import { goto } from '$app/navigation';
	import { account, api, ApiError, errorText } from '$lib/account.svelte';
	import { getGame } from '$lib/games';
	import GameShell from '$lib/games/GameShell.svelte';
	import { kinoSeats, roomHref } from '$lib/games/kino/connection.svelte';

	const game = getGame('pixel-kino')!;

	let name = $state('');
	let url = $state('');
	let code = $state('');
	let busy = $state(false);
	let error = $state<{ text: string; field?: string } | null>(null);

	async function create(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		error = null;
		try {
			const room = await api<{ id: string; token: string }>('kino/rooms', { name: name.trim() || null, url: url.trim() || null });
			kinoSeats.keep(room.id, room.token);
			await goto(roomHref(room.id));
		} catch (err) {
			error = { text: errorText(err), field: err instanceof ApiError ? err.field : undefined };
		} finally {
			busy = false;
		}
	}

	function join(event: SubmitEvent) {
		event.preventDefault();
		// a whole invitation link works too
		const value = code.trim().match(/(?:[?&]r=)?([A-Za-z0-9]{6})\s*$/)?.[1];
		if (value) goto(roomHref(value.toUpperCase()));
	}
</script>

<svelte:head>
	<title>Pixel-Kino · Games · mrxmrq</title>
	<meta
		name="description"
		content="Pixel-Kino: YouTube-Videos zusammen schauen. Raum eröffnen, Link teilen, der Host steuert für alle, mit Chat. Gäste ohne Konto willkommen."
	/>
</svelte:head>

<GameShell {game} eyebrow="Watch Together" jumps={false}>
	{#snippet aside()}
		<section class="rules" aria-labelledby="how-h">
			<h2 id="how-h" class="eyebrow">So geht's</h2>
			<ul>
				<li>Raum eröffnen (mit Konto) und den Einladungslink teilen. Mitschauen geht auch als Gast.</li>
				<li>Der Host wählt ein YouTube-Video und steuert: Start, Pause, Spulen. Alle anderen Player folgen.</li>
				<li>Wer kurz weg ist oder neu lädt, landet wieder an der richtigen Stelle.</li>
				<li>Ist der Host länger als 30 Sekunden weg, übernimmt, wer am längsten im Raum ist.</li>
			</ul>
			<h2 class="eyebrow">YouTube</h2>
			<p class="soft">
				Videos kommen von YouTube. Der Player lädt erst, wenn du zustimmst; manche Videos dürfen nicht auf anderen
				Seiten laufen, das entscheidet YouTube.
			</p>
		</section>
	{/snippet}

	<div class="modes">
		<section class="box mode" aria-labelledby="new-h">
			<h2 id="new-h" class="h3">Raum eröffnen</h2>
			{#if account.user}
				<form class="form" onsubmit={create}>
					<label class="field">
						<span>Name des Raums <small>(optional)</small></span>
						<input class="input" maxlength="40" placeholder="Kino von {account.user.name}" bind:value={name} aria-invalid={error?.field === 'name'} />
					</label>
					<label class="field">
						<span>Erstes Video <small>(optional, YouTube-Link)</small></span>
						<input
							class="input"
							inputmode="url"
							spellcheck="false"
							autocomplete="off"
							maxlength="500"
							placeholder="https://youtu.be/…"
							bind:value={url}
							aria-invalid={error?.field === 'url'}
						/>
					</label>
					{#if error}<p class="error" role="alert">{error.text}</p>{/if}
					<button class="btn" data-tone={game.tone} disabled={busy}>Raum eröffnen</button>
				</form>
			{:else if account.ready}
				<p class="soft">Zum Eröffnen brauchst du ein <a href="/account/">Konto</a>. Mitschauen geht auch ohne.</p>
			{/if}
		</section>

		<section class="box mode" aria-labelledby="join-h">
			<h2 id="join-h" class="h3">Raum beitreten</h2>
			<p class="soft">Mit dem Einladungslink geht es direkt in den Raum. Oder hier den Code eingeben:</p>
			<form class="form code" onsubmit={join}>
				<label class="field">
					<span>Raum-Code</span>
					<input class="input" bind:value={code} maxlength="200" placeholder="z. B. K7QH2M" autocomplete="off" spellcheck="false" />
				</label>
				<button class="btn small" disabled={!code.trim()}>Beitreten</button>
			</form>
		</section>
	</div>
</GameShell>

<style>
	.modes {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 300px), 1fr));
		gap: 24px 20px;
		align-items: start;
		width: 100%;
	}

	.mode {
		display: grid;
		gap: 12px;
		min-width: 0;
	}

	.mode h2,
	.mode p {
		margin: 0;
	}

	.form {
		display: grid;
		gap: 12px;
	}

	.field {
		display: grid;
		gap: 6px;
		font-weight: 700;
	}

	.field small {
		font-weight: 500;
		color: var(--ink-soft);
	}

	.field .input {
		width: calc(100% - var(--px) * 2);
	}

	.code {
		grid-template-columns: minmax(0, 1fr) auto;
		align-items: end;
	}

	.btn {
		justify-self: start;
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

	.rules ul {
		display: grid;
		gap: 8px;
		margin: 0 0 18px;
		padding-left: 18px;
	}

	.rules h2 {
		margin: 0 0 10px;
	}

	.rules p {
		margin: 0;
	}
</style>
