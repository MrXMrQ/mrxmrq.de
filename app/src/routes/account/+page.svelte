<script lang="ts">
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	// Placeholder only: there are no accounts, logins or sessions yet (see README).
	const PLANS = [
		{ icon: 'star', tone: 'gold', text: 'Highscores und Serien aus den Games behalten' },
		{ icon: 'arrow', tone: 'grass', text: 'auf einem anderen Gerät weiterspielen' },
		{ icon: 'user', tone: 'sky', text: 'ein eigenes Profil mit Kopf und Namen' }
	];
</script>

<svelte:head>
	<title>Konto · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<McHero
	tone="sky"
	eyebrow="Dein Konto · kommt bald"
	title="Konto"
	lead="Hier kannst du dich irgendwann anmelden. Noch gibt es keine Konten: nichts wird gespeichert und niemand ist eingeloggt."
/>

<section class="band teeth" data-band="night" aria-labelledby="plan-h">
	<BandDeco stars seed={40} count={6} />
	<div class="wrap account">
		<!-- what the profile will roughly look like; deliberately empty -->
		<div class="box profile" use:reveal>
			<div class="who">
				<img src="/minecraft/head-fallback.svg" alt="" width="72" height="72" />
				<div>
					<p class="eyebrow">Profil</p>
					<p class="nobody">Noch kein Konto</p>
				</div>
			</div>
			<div class="slots" aria-hidden="true">
				{#each { length: 3 }, i (i)}<span class="slot"></span>{/each}
			</div>
			<span class="sticker" data-tone="gold">Kommt bald</span>
		</div>

		<div class="plan" use:reveal style:--i="1">
			<h2 id="plan-h" class="h-band">Geplant</h2>
			<p class="soft">Konten kommen in einer späteren Version. Die Ideen dafür:</p>
			<ul>
				{#each PLANS as plan (plan.text)}
					<li>
						<span class="ico" data-tone={plan.tone}><PixelIcon name={plan.icon} size={16} /></span>
						{plan.text}
					</li>
				{/each}
			</ul>
		</div>
	</div>
</section>

<style>
	.account {
		display: grid;
		grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
		align-items: center;
		gap: 32px 48px;
	}

	@media (max-width: 860px) {
		.account {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.profile {
		max-width: 460px;
	}

	.profile .sticker {
		position: absolute;
		top: -14px;
		right: 18px;
	}

	.who {
		display: flex;
		align-items: center;
		gap: 18px;
	}

	.who img {
		image-rendering: pixelated;
		box-shadow: var(--outline);
		margin: var(--px);
		opacity: 0.6;
	}

	.who .eyebrow {
		margin-bottom: 8px;
		color: var(--ink-soft);
	}

	.nobody {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
	}

	/* empty slots where highscores will go */
	.slots {
		display: grid;
		gap: 10px;
		margin-top: 22px;
	}

	.slot {
		height: 40px;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 25%, transparent);
		background: repeating-linear-gradient(-45deg, transparent 0 8px, color-mix(in srgb, var(--ink) 6%, transparent) 8px 16px);
	}

	.plan .h-band {
		margin-bottom: 12px;
	}

	.plan p {
		font-weight: 600;
	}

	.plan ul {
		display: grid;
		gap: 12px;
		margin: 18px 0 0;
		padding: 0;
		list-style: none;
	}

	.plan li {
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
</style>
