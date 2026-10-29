<script lang="ts">
	import { tr } from '$lib/i18n';
	import GamePreview from '$lib/components/GamePreview.svelte';
	import { GAMES, gameHref } from '$lib/games';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	let { data } = $props();
	const game = $derived(data.game);
	const others = $derived(GAMES.filter((g) => g.id !== game.id));
</script>

<svelte:head>
	<title>{game.name} · Games · mrxmrq</title>
	<meta name="description" content="{game.name}: {game.description}" />
</svelte:head>

<McHero tone={game.tone} eyebrow={tr('Games · kommt bald', 'Games · coming soon')} title={game.name} lead={game.description}>
	<div class="actions">
		<a class="btn" href="/games/">{tr('← Alle Games', '← All games')}</a>
	</div>
</McHero>

<section class="band teeth" data-band="night" aria-labelledby="plan-h">
	<BandDeco stars seed={30 + game.id.length} count={6} />
	<div class="wrap soon">
		<div class="box screen" data-tone={game.tone} use:reveal>
			<GamePreview id={game.id} large />
			<span class="sticker" data-tone="gold">{tr('Kommt bald', 'Coming soon')}</span>
		</div>

		<div class="plan" use:reveal style:--i="1">
			<h2 id="plan-h" class="h-band">{tr('Der Plan', 'The plan')}</h2>
			<p class="soft">
				{tr(
					`${game.name} ist noch im Bau. Bis es spielbar ist, gibt es hier nur diese Vorschau. Geplant sind:`,
					`${game.name} is still being built. Until it’s playable there is only this preview. Planned:`
				)}
			</p>
			<ul>
				{#each game.plans as plan (plan)}
					<li><span class="swatch" data-tone={game.tone}></span>{plan}</li>
				{/each}
			</ul>
		</div>
	</div>
</section>

<section class="band teeth tight" aria-labelledby="more-h">
	<div class="wrap">
		<h2 id="more-h" class="eyebrow" use:reveal>{tr('Auch in Arbeit', 'Also in the works')}</h2>
		<ul class="others" use:reveal>
			{#each others as other (other.id)}
				<li>
					<a class="chip" data-tone={other.tone} href={gameHref(other.id)}>
						<PixelIcon name={other.icon} size={16} />
						{other.name}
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

	.screen {
		padding: calc(var(--px) * 3);
	}

	.screen .sticker {
		position: absolute;
		top: -14px;
		right: 18px;
	}

	.plan .h-band {
		margin-bottom: 12px;
	}

	.plan p {
		max-width: 46ch;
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
