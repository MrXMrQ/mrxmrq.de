<script lang="ts">
	import { goto } from '$app/navigation';
	import { account, api, ApiError, errorText } from '$lib/account.svelte';
	import { kinoSeats, roomHref } from '$lib/games/kino/connection.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const STEPS = [
		{ icon: 'screen', tone: 'lava', text: 'Raum eröffnen (mit Konto) und den Einladungslink teilen. Mitschauen geht auch als Gast.' },
		{ icon: 'controller', tone: 'gold', text: 'Der Host wählt ein YouTube-Video und steuert: Start, Pause, Spulen. Alle anderen Player folgen.' },
		{ icon: 'clock', tone: 'emerald', text: 'Wer kurz weg ist oder neu lädt, landet wieder an der richtigen Stelle.' },
		{ icon: 'user', tone: 'sky', text: 'Ist der Host länger als 30 Sekunden weg, übernimmt, wer am längsten im Raum ist.' }
	];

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
	<title>Pixel-Kino · mrxmrq</title>
	<meta
		name="description"
		content="Pixel-Kino: YouTube-Videos zusammen schauen. Raum eröffnen, Link teilen, der Host steuert für alle, mit Chat. Gäste ohne Konto willkommen."
	/>
</svelte:head>

<McHero
	tone="lava"
	eyebrow="Watch Together"
	title="Pixel-Kino"
	lead="Videos zusammen schauen, egal wo ihr seid: Raum eröffnen, Link teilen, und alle sehen dieselbe Stelle im selben Moment. Mit Chat daneben."
/>

<section class="band teeth" data-band="night" aria-labelledby="start-h">
	<BandDeco stars seed={61} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="start-h" class="h-band">Los geht's</h2>
				<p class="soft">Eigenen Raum eröffnen oder bei Freunden einsteigen.</p>
			</div>
		</div>

		<div class="modes">
			<section class="box mode" aria-labelledby="new-h" use:reveal>
				<h3 id="new-h" class="h3">Raum eröffnen</h3>
				{#if !account.ready}
					<div class="skeleton form-skel"></div>
				{:else if account.user}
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
						<button class="btn" data-tone="lava" disabled={busy}>Raum eröffnen</button>
					</form>
				{:else}
					<p class="muted">Zum Eröffnen brauchst du ein Konto: nur ein Name und ein Passwort. Mitschauen geht auch ohne.</p>
					<a class="btn" data-tone="lava" href="/account/">Zum Konto</a>
				{/if}
			</section>

			<section class="box mode" aria-labelledby="join-h" use:reveal style:--i="1">
				<h3 id="join-h" class="h3">Raum beitreten</h3>
				<p class="muted">Mit dem Einladungslink geht es direkt in den Raum. Oder hier den Code eingeben:</p>
				<form class="form code" onsubmit={join}>
					<label class="field">
						<span>Raum-Code</span>
						<input class="input" bind:value={code} maxlength="200" placeholder="z. B. K7QH2M" autocomplete="off" spellcheck="false" />
					</label>
					<button class="btn small" disabled={!code.trim()}>Beitreten</button>
				</form>
			</section>
		</div>
	</div>
</section>

<section class="band teeth" aria-labelledby="how-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="how-h" class="h-band">So geht's</h2>
				<p class="soft">Einer steuert, alle schauen dasselbe.</p>
			</div>
		</div>
		<div class="how">
			<ul class="steps">
				{#each STEPS as step, i (step.text)}
					<li use:reveal style:--i={i}>
						<span class="ico" data-tone={step.tone}><PixelIcon name={step.icon} size={16} /></span>
						{step.text}
					</li>
				{/each}
			</ul>
			<div class="box flat youtube" use:reveal style:--i="1">
				<p class="eyebrow">YouTube</p>
				<p>
					Die Videos kommen von YouTube. Der Player lädt erst, wenn du im Raum zustimmst; vorher geht keine Anfrage an
					Google. Manche Videos dürfen nicht auf anderen Seiten laufen, das entscheidet YouTube.
				</p>
				<a href="/datenschutz/#pixel-kino">Mehr in der Datenschutzerklärung</a>
			</div>
		</div>
	</div>
</section>

<style>
	.modes {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr));
		gap: 24px 20px;
		align-items: start;
	}

	.mode {
		display: grid;
		gap: 12px;
		min-width: 0;
	}

	.mode h3,
	.mode p {
		margin: 0;
	}

	.form {
		display: grid;
		gap: 12px;
	}

	.form-skel {
		height: 180px;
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

	.how {
		display: grid;
		grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
		gap: 28px 48px;
		align-items: start;
	}

	@media (max-width: 860px) {
		.how {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.steps {
		display: grid;
		gap: 16px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.steps li {
		display: flex;
		align-items: center;
		gap: 14px;
		font-size: 1.05rem;
		font-weight: 650;
	}

	.ico {
		display: grid;
		place-items: center;
		flex: none;
		width: 36px;
		height: 36px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.youtube {
		display: grid;
		gap: 10px;
		justify-items: start;
		background: var(--white);
		color: var(--ink);
	}

	.youtube p {
		margin: 0;
	}

	.youtube a {
		font-weight: 700;
	}
</style>
