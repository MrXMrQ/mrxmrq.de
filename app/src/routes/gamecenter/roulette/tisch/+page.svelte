<script lang="ts">
	import { untrack } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/state';
	import { account, api, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { RouletteConnection } from '$lib/gamecenter/roulette/connection.svelte';
	import RouletteTable from '$lib/gamecenter/roulette/RouletteTable.svelte';
	import type { RlRules } from '$lib/gamecenter/types';
	import Switch from '$lib/games/Switch.svelte';
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';

	/**
	 * A Pixel-Roulette table (?t=CODE, prerendered page). Coming here sits down at the table (an
	 * invitation link does the same), then the WebSocket carries the rounds (rouletteroutes.py).
	 */
	let rules = $state<RlRules | null>(null);
	let conn = $state<RouletteConnection | null>(null);
	let id = $state<string | null>(null);
	let problem = $state<string | null>(null);
	let copied = $state(false);
	let listed = $state(false);

	$effect(() => {
		api<{ table: RlRules }>('roulette/table')
			.then((res) => (rules = res.table))
			.catch(() => {});
	});

	$effect(() => {
		if (!account.ready) return;
		void account.user;
		const tid = page.url.searchParams.get('t')?.trim().toUpperCase() ?? '';
		return untrack(() => open(tid));
	});

	function open(tid: string) {
		conn?.disconnect();
		conn = null;
		id = tid || null;
		problem = null;
		if (!tid) {
			problem = tr('Hier fehlt der Code des Tisches.', 'The table’s code is missing here.');
			return;
		}
		if (!account.user) return;
		let stopped = false;
		api<{ id: string }>(`roulette/tables/${encodeURIComponent(tid)}/join`, {})
			.then(() => {
				if (stopped) return;
				const c = new RouletteConnection(tid);
				c.connect();
				conn = c;
			})
			.catch((err) => (problem = errorText(err)));
		return () => {
			stopped = true;
			conn?.disconnect();
		};
	}

	// the host's switch follows the table
	$effect(() => {
		const st = conn?.state;
		if (st) listed = st.public;
	});

	function setPublic(value: boolean) {
		conn?.send({ type: 'public', public: value });
	}

	async function copyLink() {
		try {
			await navigator.clipboard.writeText(location.href);
			copied = true;
			setTimeout(() => (copied = false), 2000);
		} catch {
			copied = false;
		}
	}

	function leave() {
		conn?.send({ type: 'leave' });
		goto('/gamecenter/roulette/');
	}

	useFooter(() => ({
		links: [
			{ href: '/gamecenter/roulette/', label: 'Pixel-Roulette' },
			{ href: '/gamecenter/blackjack/', label: 'Pixel-Jack' },
			{ href: '/gamecenter/', label: 'Gamecenter' }
		]
	}));
</script>

<svelte:head>
	<title>{id ? `Tisch ${id}` : 'Tisch'} · Pixel-Roulette · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<section class="band stage" data-tone="sky" aria-labelledby="rl-title">
	<BandDeco seed={45} count={4} />
	<div class="wrap">
		<header class="stage-head">
			<div>
				<a class="crumb" href="/gamecenter/roulette/">← Pixel-Roulette</a>
				<h1 id="rl-title" class="h-band">{tr('Tisch', 'Table')} {id ?? ''}</h1>
			</div>
			{#if conn?.state}
				<div class="head-tools">
					<button class="btn small" onclick={copyLink}><PixelIcon name="link" size={16} />{copied ? tr('Kopiert!', 'Copied!') : tr('Link kopieren', 'Copy link')}</button>
					{#if conn.state.host}
						<Switch
							bind:checked={listed}
							onchange={(value: boolean) => setPublic(value)}
							label={tr('In der Liste offener Tische', 'In the list of open tables')}
							on={tr('Sichtbar', 'Visible')}
							off={tr('Privat', 'Private')}
						/>
					{/if}
					<button class="btn small" data-tone="redstone" onclick={leave}>{tr('Tisch verlassen', 'Leave table')}</button>
				</div>
			{/if}
		</header>

		{#if !account.ready}
			<span class="skeleton block"></span>
		{:else if !account.user}
			<div class="box notice">
				<p>{tr('Am Roulette-Tisch wird mit Coins gesetzt: dafür brauchst du ein Konto.', 'At the roulette table you bet coins: you need an account for that.')}</p>
				<a class="btn" data-tone="gold" href="/account/">{tr('Anmelden oder registrieren', 'Sign in or sign up')}</a>
			</div>
		{:else if problem}
			<div class="box notice">
				<p><strong>{problem}</strong></p>
				<a class="btn" href="/gamecenter/roulette/">{tr('Zu den Tischen', 'To the tables')}</a>
			</div>
		{:else if conn?.closed}
			<div class="box notice">
				<p><strong>{conn.closed}</strong></p>
				<a class="btn" href="/gamecenter/roulette/">{tr('Zu den Tischen', 'To the tables')}</a>
			</div>
		{:else if conn?.state && rules}
			{#if conn.status === 'reconnecting'}<p class="offline" role="status">{tr('Verbindung weg, verbinde neu …', 'Connection lost, reconnecting …')}</p>{/if}
			{#if conn.error}<p class="offline" role="alert">{conn.error}</p>{/if}
			<RouletteTable {conn} {rules} />
		{:else}
			<span class="skeleton block"></span>
		{/if}
	</div>
</section>

<style>
	.stage {
		padding-block: 28px 48px;
	}

	.stage-head {
		position: relative;
		z-index: 1;
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 12px 32px;
		width: min(100%, 1160px);
		margin: 0 auto 18px;
	}

	.stage-head h1 {
		margin: 4px 0 0;
	}

	.crumb {
		font-weight: 800;
		text-decoration: none;
	}

	.crumb:hover {
		text-decoration: underline;
	}

	.head-tools {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 10px 14px;
	}

	.head-tools .btn {
		margin-block: 0;
		gap: 8px;
	}

	.stage .wrap > :global(*) {
		position: relative;
		z-index: 1;
	}

	.notice {
		display: grid;
		justify-items: start;
		gap: 12px;
		width: min(100%, 560px);
		margin-inline: auto;
	}

	.notice p {
		margin: 0;
	}

	.offline {
		width: min(100%, 1160px);
		margin: 0 auto 10px;
		font-weight: 800;
	}

	.skeleton.block {
		display: block;
		width: min(100%, 1160px);
		height: 720px;
		margin-inline: auto;
	}
</style>
