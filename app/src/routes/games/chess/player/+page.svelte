<script lang="ts">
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
			problem = 'Hier fehlt der Name.';
			return;
		}
		api<Profile>(`chess/players/${encodeURIComponent(name)}`)
			.then((res) => (profile = res))
			.catch((err) => (problem = errorText(err)));
	});
</script>

<svelte:head>
	<title>{profile ? `${profile.name} · ` : ''}Schach · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<McHero
	tone="emerald"
	eyebrow="Schach · Spielerprofil"
	title={profile?.name ?? 'Spieler'}
	lead={profile
		? `${profile.rating} Elo${profile.provisional ? ' (vorläufig)' : ''} · ${profile.games} gewertete Partien${profile.own ? ' · dein Profil' : ''}`
		: 'Wertung, Bilanz und die letzten Partien'}
/>

<section class="band teeth" aria-label="Profil">
	<div class="wrap">
		{#if problem}
			<div class="box flat" role="alert">
				<p>{problem}</p>
				<a class="btn small" href="/games/chess/#bestenlisten">Zur Rangliste</a>
			</div>
		{:else if profile}
			<ChessProfile {profile} />
			{#if !profile.own}<p class="soft note">Öffentlich sind nur gewertete und Turnierpartien. Gegner, die nicht auf Bestenlisten erscheinen wollen, stehen hier ohne Namen.</p>{/if}
		{:else}
			<span class="skeleton line"></span>
		{/if}
		<a class="btn small back" href="/games/chess/">← Zurück zum Schach</a>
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
