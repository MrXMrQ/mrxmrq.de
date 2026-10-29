<script lang="ts">
	import { tr } from '$lib/i18n';
	import { GAMES, gameHref } from '$lib/games';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	// Placeholder until the first game is finished; then one card per game with its download.
	const PLANS = $derived([
		tr('eine Karte pro Spiel mit Bildern und Beschreibung', 'one card per game with pictures and a description'),
		tr('Download direkt von hier, ohne Anmeldung', 'download right here, without signing up'),
		tr('Version und Änderungen auf einen Blick', 'version and changes at a glance')
	]);
</script>

<svelte:head>
	<title>Downloads · Games · mrxmrq</title>
	<meta name="description" content={tr('Meine eigenen Spiele zum Herunterladen', 'My own games to download')} />
</svelte:head>

<McHero
	tone="lava"
	eyebrow={tr('Games · kommt bald', 'Games · coming soon')}
	title="Downloads"
	lead={tr(
		'Meine eigenen Spiele zum Herunterladen. Noch ist keins fertig, aber hier landen sie, sobald es so weit ist.',
		'My own games to download. None is finished yet, but they will land here as soon as they are.'
	)}
>
	<div class="actions">
		<a class="btn" href="/games/">{tr('← Alle Games', '← All games')}</a>
	</div>
</McHero>

<section class="band teeth" data-band="night" aria-labelledby="plan-h">
	<BandDeco stars seed={50} count={6} />
	<div class="wrap soon">
		<!-- where the game cards will go; deliberately empty -->
		<div class="box shelf" use:reveal>
			<p class="eyebrow">{tr('Meine Spiele', 'My games')}</p>
			<div class="slots" aria-hidden="true">
				{#each { length: 3 }, i (i)}
					<span class="slot"><span class="cover"></span><span class="lines"></span></span>
				{/each}
			</div>
			<span class="sticker" data-tone="gold">{tr('Kommt bald', 'Coming soon')}</span>
		</div>

		<div class="plan" use:reveal style:--i="1">
			<h2 id="plan-h" class="h-band">{tr('Der Plan', 'The plan')}</h2>
			<p class="soft">{tr('Noch gibt es nichts herunterzuladen. Geplant ist:', 'There is nothing to download yet. Planned:')}</p>
			<ul>
				{#each PLANS as plan (plan)}
					<li><span class="swatch" data-tone="lava"></span>{plan}</li>
				{/each}
			</ul>
		</div>
	</div>
</section>

<section class="band teeth tight" aria-labelledby="more-h">
	<div class="wrap">
		<h2 id="more-h" class="eyebrow" use:reveal>{tr('Bis dahin im Browser', 'Until then, in the browser')}</h2>
		<ul class="others" use:reveal>
			{#each GAMES as game (game.id)}
				<li>
					<a class="chip" data-tone={game.tone} href={gameHref(game.id)}>
						<PixelIcon name={game.icon} size={16} />
						{game.name}
					</a>
				</li>
			{/each}
		</ul>
	</div>
</section>

<style>
	.actions {
		margin-top: 22px;
	}

	.soon {
		display: grid;
		grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr);
		align-items: center;
		gap: 32px 48px;
	}

	@media (max-width: 860px) {
		.soon {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.shelf .sticker {
		position: absolute;
		top: -14px;
		right: 18px;
	}

	.shelf .eyebrow {
		color: var(--ink-soft);
	}

	/* empty game cards: a cover and two lines of text */
	.slots {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 14px;
	}

	.slot {
		display: grid;
		gap: 10px;
	}

	.cover {
		aspect-ratio: 4 / 3;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 25%, transparent);
		background: repeating-linear-gradient(-45deg, transparent 0 8px, color-mix(in srgb, var(--ink) 6%, transparent) 8px 16px);
	}

	.lines {
		height: 28px;
		background:
			linear-gradient(color-mix(in srgb, var(--ink) 14%, transparent) 0 0) 0 0 / 80% 10px no-repeat,
			linear-gradient(color-mix(in srgb, var(--ink) 9%, transparent) 0 0) 0 18px / 55% 10px no-repeat;
	}

	.plan .h-band {
		margin-bottom: 12px;
	}

	.plan p {
		font-weight: 600;
	}

	.plan ul {
		display: grid;
		gap: 10px;
		margin: 18px 0 0;
		padding: 0;
		list-style: none;
	}

	.plan li {
		display: flex;
		align-items: center;
		gap: 12px;
		font-size: 1.05rem;
		font-weight: 650;
	}

	.others {
		display: flex;
		flex-wrap: wrap;
		gap: 10px 12px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.others .chip {
		min-height: 40px;
		padding-inline: 12px 14px;
		font-weight: 700;
	}

	.others .chip :global(svg) {
		color: var(--ink);
	}
</style>
