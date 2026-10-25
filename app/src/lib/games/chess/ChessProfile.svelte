<script lang="ts">
	import { reveal } from '$lib/minecraft/reveal';
	import { MODE_LABELS, REASONS } from './board';
	import { playHref, profileHref } from './connection.svelte';
	import type { Profile } from './types';

	/** Rating, record, medals and the latest games of one player (own or public profile). */
	let { profile }: { profile: Profile } = $props();

	const total = $derived(profile.wins + profile.losses + profile.draws);
	const pct = (n: number) => (total ? (100 * n) / total : 0);
	const played = $derived(Object.values(profile.played).reduce((a, b) => a + (b ?? 0), 0));
	const date = (ms: number) => new Date(ms).toLocaleDateString('de-DE', { day: 'numeric', month: 'short' });
	const OUTCOME = { win: ['S', 'Sieg'], draw: ['R', 'Remis'], loss: ['N', 'Niederlage'] } as const;
	const MEDALS = [
		['1', 'gold', 'Turniersiege'],
		['2', 'stone', 'Zweite Plätze'],
		['3', 'lava', 'Dritte Plätze']
	] as const;
	// the rating after each rated game, oldest first (from the latest games)
	const curve = $derived(
		profile.recent
			.filter((g) => g.rated && g.rating !== null && g.delta !== null)
			.map((g) => (g.rating ?? 0) + (g.delta ?? 0))
			.reverse()
	);
	const spark = $derived.by(() => {
		if (curve.length < 2) return null;
		const min = Math.min(...curve) - 5;
		const max = Math.max(...curve) + 5;
		const points = curve.map((r, i) => `${(i / (curve.length - 1)) * 100},${30 - ((r - min) / (max - min)) * 30}`);
		return { points: points.join(' '), min, max };
	});
</script>

<div class="profile">
	<div class="tiles">
		<div class="box tile" data-tone="emerald" use:reveal>
			<span class="label">Wertung</span>
			<span class="value num">{profile.rating}</span>
			<span class="hint">{profile.provisional ? `vorläufig, ${profile.games}/30 Partien` : 'Elo'}</span>
		</div>
		<div class="box tile" use:reveal style:--i="1">
			<span class="label">Beste Wertung</span>
			<span class="value num">{profile.peak}</span>
			<span class="hint">bisher erreicht</span>
		</div>
		<div class="box tile" use:reveal style:--i="2">
			<span class="label">Gewertete Partien</span>
			<span class="value num">{profile.games}</span>
			<span class="hint">{played} Partien insgesamt</span>
		</div>
		<div class="box tile" use:reveal style:--i="3">
			<span class="label">Siegquote</span>
			<span class="value num">{profile.winRate === null ? '–' : `${Math.round(profile.winRate * 100)} %`}</span>
			<span class="hint">gewertet</span>
		</div>
	</div>

	<div class="row">
		<div class="box record" use:reveal>
			<h3 class="eyebrow">Bilanz gewertet</h3>
			<div class="bar" role="img" aria-label="{profile.wins} Siege, {profile.draws} Remis, {profile.losses} Niederlagen">
				<span class="win" style:width="{pct(profile.wins)}%"></span>
				<span class="draw" style:width="{pct(profile.draws)}%"></span>
				<span class="loss" style:width="{pct(profile.losses)}%"></span>
			</div>
			<dl>
				<div><dt>Siege</dt><dd class="num">{profile.wins}</dd></div>
				<div><dt>Remis</dt><dd class="num">{profile.draws}</dd></div>
				<div><dt>Niederlagen</dt><dd class="num">{profile.losses}</dd></div>
			</dl>
			{#if spark}
				<svg class="spark" viewBox="0 0 100 30" preserveAspectRatio="none" role="img" aria-label="Wertungsverlauf der letzten gewerteten Partien">
					<polyline points={spark.points} />
				</svg>
				<p class="soft small">Verlauf der letzten {curve.length} gewerteten Partien</p>
			{/if}
		</div>
		<div class="box medals" use:reveal style:--i="1">
			<h3 class="eyebrow">Turniere</h3>
			<ul>
				{#each MEDALS as [place, tone, label] (place)}
					<li>
						<span class="medal" data-tone={tone === 'stone' ? undefined : tone} class:silver={tone === 'stone'}>{place}</span>
						<span>{label}</span>
						<span class="num">{profile.medals[place] ?? 0}</span>
					</li>
				{/each}
			</ul>
			<p class="soft small">{profile.played.tournament ?? 0} Turnierpartien · {profile.played.casual ?? 0} private Partien</p>
		</div>
	</div>

	<div class="box recent" use:reveal>
		<h3 class="eyebrow">Letzte Partien</h3>
		{#if profile.recent.length}
			<ol>
				{#each profile.recent as g (g.id)}
					<li>
						<span class="mark {g.outcome}" title={OUTCOME[g.outcome][1]}>{OUTCOME[g.outcome][0]}<span class="visually-hidden">: {OUTCOME[g.outcome][1]}</span></span>
						<span class="who">
							<span class="vs">
								{#if g.opponent !== 'Gast' && g.opponent !== 'Privates Konto' && g.opponent !== 'Gelöschtes Konto'}
									<a href={profileHref(g.opponent)}>{g.opponent}</a>
								{:else}{g.opponent}{/if}
								{#if g.opponentRating}<span class="soft">({g.opponentRating})</span>{/if}
							</span>
							<span class="meta">{MODE_LABELS[g.mode]}{g.armageddon ? ' · Armageddon' : ''} · {REASONS[g.reason] ?? g.reason} · {g.moves} Halbzüge · {date(g.finishedMs)}</span>
						</span>
						<span class="delta num" class:up={(g.delta ?? 0) > 0} class:down={(g.delta ?? 0) < 0}>
							{g.delta === null ? '' : `${g.delta > 0 ? '+' : g.delta < 0 ? '−' : '±'}${Math.abs(g.delta)}`}
						</span>
						{#if profile.own}<a class="watch" href={playHref(g.id)} aria-label="Partie gegen {g.opponent} ansehen">Ansehen</a>{/if}
					</li>
				{/each}
			</ol>
		{:else}
			<p class="soft">Noch keine beendete Partie.</p>
		{/if}
	</div>
</div>

<style>
	.profile {
		display: grid;
		gap: 20px;
	}

	.tiles {
		display: grid;
		grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
		gap: 16px;
	}

	.tile {
		display: grid;
		gap: 6px;
	}

	.label,
	.hint {
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.8;
	}

	.hint {
		font-size: 0.72rem;
		opacity: 0.65;
	}

	.value {
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
	}

	.row {
		display: grid;
		grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
		gap: 16px;
	}

	@media (max-width: 760px) {
		.row {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	h3 {
		margin: 0 0 10px;
	}

	.bar {
		display: flex;
		height: 18px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px 2px 12px;
	}

	.bar span {
		height: 100%;
	}

	.win {
		background: var(--grass);
	}

	.draw {
		background: var(--gold);
	}

	.loss {
		background: var(--redstone);
	}

	dl {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 8px;
		margin: 0;
	}

	dt {
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.75;
	}

	dd {
		margin: 2px 0 0;
		font-size: 1.2rem;
	}

	.spark {
		width: 100%;
		height: 48px;
		margin-top: 12px;
	}

	.spark polyline {
		fill: none;
		stroke: var(--emerald);
		stroke-width: 2;
		vector-effect: non-scaling-stroke;
	}

	.small {
		font-size: 0.85rem;
	}

	.medals ul {
		display: grid;
		gap: 8px;
		margin: 0 0 10px;
		padding: 0;
		list-style: none;
	}

	.medals li {
		display: grid;
		grid-template-columns: 32px 1fr auto;
		align-items: center;
		gap: 10px;
		font-weight: 700;
	}

	.medal {
		display: grid;
		place-items: center;
		width: 28px;
		height: 28px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
	}

	.medal.silver {
		background: #c9ced6;
	}

	.recent ol {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.recent li {
		display: grid;
		grid-template-columns: 30px minmax(0, 1fr) auto auto;
		align-items: center;
		gap: 12px;
		padding: 8px 0;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
	}

	.recent li:first-child {
		border-top: 0;
	}

	.mark {
		display: grid;
		place-items: center;
		width: 28px;
		height: 28px;
		font-weight: 800;
		color: var(--on-tone);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.mark.win {
		background: var(--grass);
	}

	.mark.draw {
		background: var(--gold);
	}

	.mark.loss {
		background: var(--redstone);
	}

	.who {
		display: grid;
		min-width: 0;
	}

	.vs {
		font-weight: 800;
	}

	.vs a {
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	.meta {
		overflow: hidden;
		font-size: 0.8rem;
		font-weight: 600;
		color: var(--ink-soft);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.delta {
		min-width: 3.5ch;
		text-align: right;
	}

	.delta.up {
		color: color-mix(in srgb, var(--grass) 55%, var(--ink));
	}

	.delta.down {
		color: var(--redstone);
	}

	.watch {
		font-size: 0.85rem;
		font-weight: 800;
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	@media (max-width: 520px) {
		.recent li {
			grid-template-columns: 30px minmax(0, 1fr) auto;
		}

		.watch {
			grid-column: 2;
		}
	}
</style>
