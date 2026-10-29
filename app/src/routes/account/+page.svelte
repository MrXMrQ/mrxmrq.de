<script lang="ts">
	import { tr } from '$lib/i18n';
	import { account } from '$lib/account.svelte';
	import AccountSettings from '$lib/account/AccountSettings.svelte';
	import AuthForms from '$lib/account/AuthForms.svelte';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	// Prerendered as a shell; who is logged in is only known in the browser (/api/me).
	const FACTS = $derived([
		{ icon: 'user', tone: 'sky', text: tr('Nur Name und Passwort, keine E-Mail-Adresse.', 'Only a name and a password, no email address.') },
		{ icon: 'book', tone: 'emerald', text: tr('Passwort vergessen? Dafür gibt es deinen Wiederherstellungscode.', 'Forgot your password? That’s what your recovery code is for.') },
		{ icon: 'star', tone: 'gold', text: tr('Deine Ergebnisse und Streaks aus den Games, auf Wunsch auf den Bestenlisten.', 'Your results and streaks from the games, on the leaderboards if you like.') },
		{ icon: 'skull', tone: 'redstone', text: tr('Jederzeit sofort löschbar, mit allem, was dazugehört.', 'Deletable at once, any time, with everything that belongs to it.') }
	]);
</script>

<svelte:head>
	<title>{tr('Konto', 'Account')} · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

{#if account.user}
	<McHero
		tone="sky"
		eyebrow={tr('Dein Konto', 'Your account')}
		title={tr('Konto', 'Account')}
		lead={tr(
			`Angemeldet als ${account.user.name}. Deine Ergebnisse, Serien und Bestwerte aus den Games zählen jetzt.`,
			`Signed in as ${account.user.name}. Your results, streaks and records from the games count now.`
		)}
	/>
{:else}
	<McHero
		tone="sky"
		eyebrow={tr('Konto', 'Account')}
		title={tr('Konto', 'Account')}
		lead={tr(
			'Ein Konto für die Browser-Games: ein Name, ein Passwort, sonst nichts. Damit zählen deine Ergebnisse und Streaks.',
			'An account for the browser games: a name, a password, nothing else. With it your results and streaks count.'
		)}
	/>
{/if}

<section class="band teeth" data-band="night" aria-label={tr('Konto', 'Account')}>
	<BandDeco stars seed={40} count={6} />
	<div class="wrap">
		{#if !account.ready}
			<div class="loading" aria-busy="true"><span class="skeleton"></span><span class="skeleton"></span></div>
		{:else if account.user}
			<AccountSettings user={account.user} />
		{:else}
			<div class="guest">
				<AuthForms />
				<ul class="facts">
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

<style>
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

	.loading {
		display: grid;
		gap: 16px;
		max-width: 520px;
	}

	.loading .skeleton {
		height: 120px;
		opacity: 0.25;
	}
</style>
