<script lang="ts">
	import { locale, tr } from '$lib/i18n';
	import { page } from '$app/state';
	import { account, errorText } from '$lib/account.svelte';
	import { listLinks } from '$lib/links/api';
	import LinkCheck from '$lib/links/LinkCheck.svelte';
	import LinkForm from '$lib/links/LinkForm.svelte';
	import LinkList from '$lib/links/LinkList.svelte';
	import type { Link, Quota } from '$lib/links/logic';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	// Prerendered as a shell: who is logged in and their links are only known in the browser.
	const FACTS = $derived([
		{ icon: 'link', tone: 'diamond', text: tr('Kurze Links unter mrxmrq.de/s/…, zufällig oder mit Wunschnamen.', 'Short links under mrxmrq.de/s/…, random or with a custom name.') },
		{ icon: 'grid', tone: 'gold', text: tr('Zu jedem Link ein QR-Code zum Herunterladen.', 'A QR code to download for every link.') },
		{ icon: 'clock', tone: 'emerald', text: tr('Ziel ändern, ausschalten oder ablaufen lassen, wann du willst.', 'Change the destination, turn it off or let it expire whenever you like.') },
		{ icon: 'eye', tone: 'pink', text: tr('Aufrufe pro Tag und woher sie kommen, ohne Tracking deiner Besucher.', 'Clicks per day and where they come from, without tracking your visitors.') }
	]);

	let links = $state<Link[] | null>(null);
	let quota = $state<Quota | null>(null);
	let canCreate = $state(true);
	let loadError = $state('');
	let checkCode = $state('');

	const origin = $derived(page.url.origin);

	$effect(() => {
		const user = account.user;
		if (!account.ready) return;
		if (!user) {
			links = null;
			return;
		}
		listLinks()
			.then((res) => {
				links = res.links;
				quota = res.quota;
				canCreate = res.canCreate;
				loadError = '';
			})
			.catch((err) => (loadError = errorText(err)));
	});

	// ?code=… from a status page: check that link right away (query only exists in the browser)
	$effect(() => {
		checkCode = new URLSearchParams(location.search).get('code') ?? '';
	});

	function created(link: Link, q: Quota) {
		links = [link, ...(links ?? [])];
		quota = q;
	}

	function changed(link: Link) {
		links = (links ?? []).map((l) => (l.id === link.id ? link : l));
	}

	function deleted(id: number, q: Quota) {
		links = (links ?? []).filter((l) => l.id !== id);
		quota = q;
	}
</script>

<svelte:head>
	<title>Pixel-Link · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Pixel-Link: lange Adressen als kurze Links unter mrxmrq.de/s/…, mit Wunschnamen, QR-Code, Ablaufdatum und Aufrufzahlen ohne Tracking.',
			'Pixel-Link: long addresses as short links under mrxmrq.de/s/…, with custom names, QR codes, expiry dates and click counts without tracking.'
		)}
	/>
</svelte:head>

<McHero
	tone="diamond"
	eyebrow={tr('Kurzlinks', 'Short links')}
	title="Pixel-Link"
	lead={tr(
		'Aus langen Adressen werden kurze Links zum Teilen: mrxmrq.de/s/… mit QR-Code, Ablaufdatum und Aufrufzahlen. Du behältst die Kontrolle über jeden Link.',
		'Long addresses become short links to share: mrxmrq.de/s/… with a QR code, an expiry date and click counts. You stay in control of every link.'
	)}
/>

<section class="band teeth" data-band="night" aria-labelledby="new-h">
	<BandDeco stars seed={51} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="new-h" class="h-band">{tr('Neuer Link', 'New link')}</h2>
				<p class="soft">{tr('Adresse rein, Kurzlink raus.', 'Address in, short link out.')}</p>
			</div>
		</div>

		{#if !account.ready}
			<div class="skeleton loading" aria-busy="true"></div>
		{:else if account.user && canCreate}
			<LinkForm {origin} {quota} onCreated={created} />
		{:else if account.user}
			<div class="box flat note">
				<p>
					{tr(
						'Kurzlinks erstellen ist gerade nur für ausgewählte Konten freigeschaltet. Links prüfen geht für alle, weiter unten.',
						'Creating short links is only open to selected accounts right now. Checking links works for everyone, further down.'
					)}
				</p>
			</div>
		{:else}
			<div class="guest">
				<div class="box signin" use:reveal>
					<p class="eyebrow">{tr('Mit Konto', 'With an account')}</p>
					<p>
						{tr(
							'Links gehören zu deinem Konto: nur du siehst, änderst und löschst sie. Ein Konto ist ein Name und ein Passwort, sonst nichts.',
							'Links belong to your account: only you see, change and delete them. An account is a name and a password, nothing else.'
						)}
					</p>
					<a class="btn" data-tone="diamond" href="/account/">{tr('Anmelden oder Konto anlegen', 'Sign in or create an account')}</a>
				</div>
				<ul class="facts" use:reveal style:--i="1">
					{#each FACTS as fact (fact.text)}
						<li>
							<span class="ico" data-tone={fact.tone}><PixelIcon name={fact.icon} size={16} /></span>
							{fact.text}
						</li>
					{/each}
				</ul>
			</div>
		{/if}
	</div>
</section>

{#if account.user}
	<section class="band teeth mine" aria-labelledby="mine-h">
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="mine-h" class="h-band">{tr('Deine Links', 'Your links')}</h2>
					<p class="soft">
						{#if links?.length}
							{links.length} {links.length === 1 ? 'Link' : 'Links'} · {links
								.reduce((sum, l) => sum + l.clicks, 0)
								.toLocaleString(locale())}
							{tr('Aufrufe', 'clicks')}
						{:else}
							{tr('Kopieren, prüfen, ändern, ausschalten.', 'Copy, check, change, turn off.')}
						{/if}
					</p>
				</div>
			</div>

			{#if loadError}
				<p class="box flat error" role="alert">{loadError}</p>
			{:else if !links}
				<div class="list-loading" aria-busy="true">
					<span class="skeleton"></span><span class="skeleton"></span><span class="skeleton"></span>
				</div>
			{:else if !links.length}
				<div class="box flat empty" use:reveal>
					<span class="ico" data-tone="diamond"><PixelIcon name="link" size={16} /></span>
					<div>
						<p>
					<strong>{tr('Noch keine Links.', 'No links yet.')}</strong>
					{tr('Dein erster Kurzlink erscheint hier, mit Aufrufen, QR-Code und allem.', 'Your first short link shows up here, with clicks, a QR code and everything.')}
				</p>
						<a class="btn small" href="#new-h">{tr('Ersten Link erstellen ↑', 'Create your first link ↑')}</a>
					</div>
				</div>
			{:else}
				<LinkList {links} {origin} onChange={changed} onDelete={deleted} />
			{/if}
		</div>
	</section>
{/if}

<section class="band teeth" data-tone="gold" aria-labelledby="check-h" id="pruefen">
	<BandDeco seed={52} count={5} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="check-h" class="h-band">{tr('Link prüfen', 'Check a link')}</h2>
				<p class="soft">{tr('Wohin führt ein Kurzlink? Hier siehst du es, ohne ihn zu öffnen.', 'Where does a short link lead? See it here without opening it.')}</p>
			</div>
		</div>
		<div class="check-row">
			<LinkCheck initial={checkCode} />
			<div class="rules" use:reveal style:--i="1">
				<h3 class="eyebrow">{tr('Hausregeln', 'House rules')}</h3>
				<p>
					{tr(
						'Keine Links zu Phishing, Schadsoftware, Betrug, Spam oder illegalen Inhalten. Solche Links sperren wir ohne Vorwarnung, gemeldete Links sehen wir uns an.',
						'No links to phishing, malware, fraud, spam or illegal content. We block such links without warning and look at reported links.'
					)}
				</p>
				<p>
					{tr(
						'Die Ziele prüft niemand automatisch, und unser Server ruft sie nie auf. Öffne Kurzlinks von Fremden mit derselben Vorsicht wie jeden anderen Link.',
						'Nobody checks the destinations automatically, and our server never opens them. Open short links from strangers with the same care as any other link.'
					)}
				</p>
			</div>
		</div>
	</div>
</section>

<style>
	.loading {
		height: 260px;
		opacity: 0.25;
	}

	.guest {
		display: grid;
		grid-template-columns: minmax(0, 520px) minmax(0, 1fr);
		align-items: start;
		gap: 32px 56px;
	}

	@media (max-width: 860px) {
		.guest {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.signin {
		display: grid;
		gap: 12px;
		justify-items: start;
	}

	.signin p {
		margin: 0;
	}

	.signin .btn {
		margin-block: 4px 0;
	}

	.facts {
		display: grid;
		gap: 16px;
		margin: 8px 0 0;
		padding: 0;
		list-style: none;
	}

	.facts li {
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

	.note,
	.empty {
		background: var(--white);
		color: var(--ink);
	}

	.note p {
		margin: 0;
	}

	.empty {
		display: flex;
		align-items: flex-start;
		gap: 16px;
	}

	.empty p {
		margin: 4px 0 12px;
	}

	.empty .btn {
		margin-block: 0;
	}

	.list-loading {
		display: grid;
		gap: 14px;
	}

	.list-loading .skeleton {
		height: 128px;
	}

	.error {
		margin: 0;
		padding: 12px 14px;
		font-weight: 700;
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		color: var(--ink);
	}

	.check-row {
		display: grid;
		grid-template-columns: minmax(0, 1.3fr) minmax(0, 1fr);
		gap: 24px 48px;
		align-items: start;
	}

	@media (max-width: 860px) {
		.check-row {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.rules h3 {
		margin: 0 0 10px;
	}

	.rules p {
		margin: 0 0 10px;
		font-weight: 600;
		max-width: 52ch;
	}
</style>
