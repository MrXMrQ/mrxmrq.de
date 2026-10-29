<script lang="ts">
	import { tr } from '$lib/i18n';
	import { goto } from '$app/navigation';
	import { account, api, ApiError, errorText } from '$lib/account.svelte';
	import { kinoSeats, roomHref } from '$lib/games/kino/connection.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	const STEPS = $derived([
		{
			icon: 'screen',
			tone: 'lava',
			text: tr(
				'Raum eröffnen (mit Konto) und den Einladungslink teilen. Mitschauen geht auch als Gast.',
				'Open a room (with an account) and share the invite link. Guests can watch along too.'
			)
		},
		{
			icon: 'controller',
			tone: 'gold',
			text: tr(
				'Der Host wählt ein YouTube-Video und steuert: Start, Pause, Spulen. Alle anderen Player folgen.',
				'The host picks a YouTube video and is in control: play, pause, seek. Everyone else’s player follows.'
			)
		},
		{
			icon: 'clock',
			tone: 'emerald',
			text: tr('Wer kurz weg ist oder neu lädt, landet wieder an der richtigen Stelle.', 'Whoever is gone briefly or reloads lands back at the right spot.')
		},
		{
			icon: 'user',
			tone: 'sky',
			text: tr(
				'Ist der Host länger als 30 Sekunden weg, übernimmt, wer am längsten im Raum ist.',
				'If the host is gone for more than 30 seconds, whoever has been in the room longest takes over.'
			)
		}
	]);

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
		content={tr(
			'Pixel-Kino: YouTube-Videos zusammen schauen. Raum eröffnen, Link teilen, der Host steuert für alle, mit Chat. Gäste ohne Konto willkommen.',
			'Pixel-Kino: watch YouTube videos together. Open a room, share the link, the host is in control for everyone, with chat. Guests without an account welcome.'
		)}
	/>
</svelte:head>

<McHero
	tone="lava"
	eyebrow="Watch Together"
	title="Pixel-Kino"
	lead={tr(
		'Videos zusammen schauen, egal wo ihr seid: Raum eröffnen, Link teilen, und alle sehen dieselbe Stelle im selben Moment. Mit Chat daneben.',
		'Watch videos together wherever you are: open a room, share the link, and everyone sees the same moment at the same time. With chat beside it.'
	)}
/>

<section class="band teeth" data-band="night" aria-labelledby="start-h">
	<BandDeco stars seed={61} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="start-h" class="h-band">{tr('Los geht’s', 'Let’s go')}</h2>
				<p class="soft">{tr('Eigenen Raum eröffnen oder bei Freunden einsteigen.', 'Open your own room or join friends.')}</p>
			</div>
		</div>

		<div class="modes">
			<section class="box mode" aria-labelledby="new-h" use:reveal>
				<h3 id="new-h" class="h3">{tr('Raum eröffnen', 'Open a room')}</h3>
				{#if !account.ready}
					<div class="skeleton form-skel"></div>
				{:else if account.user}
					<form class="form" onsubmit={create}>
						<label class="field">
							<span>{tr('Name des Raums', 'Room name')} <small>({tr('optional', 'optional')})</small></span>
							<input class="input" maxlength="40" placeholder={tr(`Kino von ${account.user.name}`, `${account.user.name}’s cinema`)} bind:value={name} aria-invalid={error?.field === 'name'} />
						</label>
						<label class="field">
							<span>{tr('Erstes Video', 'First video')} <small>({tr('optional, YouTube-Link', 'optional, YouTube link')})</small></span>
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
						<button class="btn" data-tone="lava" disabled={busy}>{tr('Raum eröffnen', 'Open a room')}</button>
					</form>
				{:else}
					<p class="muted">{tr('Zum Eröffnen brauchst du ein Konto: nur ein Name und ein Passwort. Mitschauen geht auch ohne.', 'To open one you need an account: just a name and a password. Watching works without.')}</p>
					<a class="btn" data-tone="lava" href="/account/">{tr('Zum Konto', 'To your account')}</a>
				{/if}
			</section>

			<section class="box mode" aria-labelledby="join-h" use:reveal style:--i="1">
				<h3 id="join-h" class="h3">{tr('Raum beitreten', 'Join a room')}</h3>
				<p class="muted">{tr('Mit dem Einladungslink geht es direkt in den Raum. Oder hier den Code eingeben:', 'The invite link takes you straight into the room. Or enter the code here:')}</p>
				<form class="form code" onsubmit={join}>
					<label class="field">
						<span>{tr('Raum-Code', 'Room code')}</span>
						<input class="input" bind:value={code} maxlength="200" placeholder="z. B. K7QH2M" autocomplete="off" spellcheck="false" />
					</label>
					<button class="btn small" disabled={!code.trim()}>{tr('Beitreten', 'Join')}</button>
				</form>
			</section>
		</div>
	</div>
</section>

<section class="band teeth" aria-labelledby="how-h">
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="how-h" class="h-band">{tr('So geht’s', 'How it works')}</h2>
				<p class="soft">{tr('Einer steuert, alle schauen dasselbe.', 'One is in control, everyone watches the same.')}</p>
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
					{tr(
						'Die Videos kommen von YouTube. Der Player lädt erst, wenn du im Raum zustimmst; vorher geht keine Anfrage an Google. Manche Videos dürfen nicht auf anderen Seiten laufen, das entscheidet YouTube.',
						'The videos come from YouTube. The player only loads once you agree in the room; before that no request goes to Google. Some videos may not play on other sites, YouTube decides that.'
					)}
				</p>
				<a href="/datenschutz/#pixel-kino">{tr('Mehr in der Datenschutzerklärung', 'More in the privacy policy (German)')}</a>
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
