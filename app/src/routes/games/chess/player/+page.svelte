<script lang="ts">
	import { tr } from '$lib/i18n';
	import { page } from '$app/state';
	import { account, api, errorText } from '$lib/account.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import ChessProfile from '$lib/games/chess/ChessProfile.svelte';
	import type { Profile } from '$lib/games/chess/types';

	// the name comes from ?name= (only known in the browser: the page is prerendered)
	let profile = $state<Profile | null>(null);
	let problem = $state<string | null>(null);

	$effect(() => {
		if (!account.ready) return;
		const name = page.url.searchParams.get('name') ?? '';
		profile = null;
		problem = null;
		if (!name) {
			problem = tr('Hier fehlt der Name.', 'The name is missing here.');
			return;
		}
		api<Profile>(`chess/players/${encodeURIComponent(name)}`)
			.then((res) => (profile = res))
			.catch((err) => (problem = errorText(err)));
	});
</script>

<svelte:head>
	<title>{profile ? `${profile.name} · ` : ''}{tr('Schach', 'Chess')} · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<McHero
	tone="emerald"
	eyebrow={tr('Schach · Spielerprofil', 'Chess · player profile')}
	title={profile?.name ?? tr('Spieler', 'Player')}
	lead={profile
		? `${profile.rating} Elo${profile.provisional ? tr(' (vorläufig)', ' (provisional)') : ''} · ${tr(`${profile.games} gewertete Partien`, `${profile.games} rated games`)}${profile.own ? tr(' · dein Profil', ' · your profile') : ''}`
		: tr('Wertung, Bilanz und die letzten Partien', 'Rating, record and the last games')}
/>

<section class="band teeth" aria-label={tr('Profil', 'Profile')}>
	<div class="wrap">
		{#if problem}
			<div class="box flat" role="alert">
				<p>{problem}</p>
				<a class="btn small" href="/games/chess/#bestenlisten">{tr('Zur Rangliste', 'To the ranking')}</a>
			</div>
		{:else if profile}
			<ChessProfile {profile} />
			{#if !profile.own}
				<p class="soft note">
					{tr(
						'Öffentlich sind nur gewertete und Turnierpartien. Gegner, die nicht auf Bestenlisten erscheinen wollen, stehen hier ohne Namen.',
						'Only rated and tournament games are public. Opponents who don’t want to appear on leaderboards are shown without a name.'
					)}
				</p>
			{/if}
		{:else}
			<span class="skeleton line"></span>
		{/if}
		<a class="btn small back" href="/games/chess/">{tr('← Zurück zum Schach', '← Back to chess')}</a>
	</div>
</section>

<style>
	.line {
		display: block;
		height: 200px;
	}

	.note {
		margin: 16px 0 0;
		font-weight: 600;
	}

	.back {
		margin-top: 20px;
	}

	p {
		margin: 0 0 8px;
	}
</style>
