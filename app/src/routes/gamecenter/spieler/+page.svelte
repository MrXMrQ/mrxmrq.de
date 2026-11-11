<script lang="ts">
	import { account, api, errorText } from '$lib/account.svelte';
	import Avatar from '$lib/gamecenter/Avatar.svelte';
	import Badge from '$lib/gamecenter/Badge.svelte';
	import { loadCatalog } from '$lib/gamecenter/store.svelte';
	import { coins, pick } from '$lib/gamecenter/texts';
	import type { PlayerRow, Quest } from '$lib/gamecenter/types';
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/**
	 * Everyone who plays here with their name on the leaderboards: level, coins earned, quests and
	 * their rarest badges; a search narrows the list. A card leads to the profile.
	 */
	let players = $state<PlayerRow[] | null>(null);
	let problem = $state<string | null>(null);
	let query = $state('');
	let quests = $state<Map<string, Quest>>(new Map());

	$effect(() => {
		loadCatalog()
			.then((c) => (quests = new Map(c.permanent.map((q) => [q.id, q]))))
			.catch(() => {});
	});

	// the whole list once (it is short), filtered here while typing
	$effect(() => {
		void account.user;
		api<{ players: PlayerRow[] }>('gc/players')
			.then((res) => (players = res.players))
			.catch((err) => (problem = errorText(err)));
	});

	const shown = $derived.by(() => {
		const q = query.trim().toLowerCase();
		return (players ?? []).filter((p) => !q || p.name.toLowerCase().includes(q));
	});

	const profileHref = (name: string) => `/gamecenter/profil/?name=${encodeURIComponent(name)}`;
</script>

<svelte:head>
	<title>{tr('Spieler', 'Players')} · Gamecenter · mrxmrq</title>
	<meta name="description" content={tr('Alle Spieler von mrxmrq mit Level, Coins, Quests und Abzeichen.', 'All players of mrxmrq with level, coins, quests and badges.')} />
</svelte:head>

<McHero
	tone="pink"
	eyebrow="Gamecenter · {tr('Spieler', 'Players')}"
	title={tr('Spieler', 'Players')}
	lead={tr(
		'Wer hier spielt, mit Level, verdienten Coins und den seltensten Abzeichen. Ein Klick öffnet das Profil.',
		'Who plays here, with level, coins earned and the rarest badges. A click opens the profile.'
	)}
>
	<label class="search">
		<span class="visually-hidden">{tr('Spieler suchen', 'Search players')}</span>
		<PixelIcon name="eye" size={16} />
		<input class="input" type="search" placeholder={tr('Name suchen …', 'Search a name …')} bind:value={query} maxlength="24" autocomplete="off" />
	</label>
</McHero>

<section class="band teeth" data-band="night" aria-labelledby="players-h">
	<BandDeco stars seed={61} count={6} />
	<div class="wrap">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="players-h" class="h-band">{tr('Alle Spieler', 'All players')}</h2>
				<p class="soft">
					{#if players}
						{tr(`${shown.length} von ${players.length}, nach verdienten Coins`, `${shown.length} of ${players.length}, by coins earned`)}
					{:else}
						{tr('Nach verdienten Coins', 'By coins earned')}
					{/if}
				</p>
			</div>
		</div>
		{#if problem}
			<div class="box flat" role="alert"><p>{problem}</p></div>
		{:else if !players}
			<div class="grid list">
				{#each [0, 1, 2] as i (i)}<span class="skeleton card-skel"></span>{/each}
			</div>
		{:else if !shown.length}
			<div class="box flat"><p>{tr('Niemand mit diesem Namen.', 'Nobody by that name.')}</p></div>
		{:else}
			<div class="grid list">
				{#each shown as p, i (p.name)}
					<a class="box lift player" href={profileHref(p.name)} style:--i={i % 3} use:reveal>
						<span class="who">
							<Avatar name={p.name} size={56} />
							<span class="id">
								<strong class="name">{p.name}</strong>
								<span class="lv">{tr('Level', 'Level')} <span class="num">{p.level}</span>{#if account.user?.name === p.name} · {tr('du', 'you')}{/if}</span>
							</span>
							<span class="rank num">#{i + 1}</span>
						</span>
						<span class="figures">
							<span><PixelIcon name="coin" size={16} /><span class="num">{coins(p.earned)}</span></span>
							<span><PixelIcon name="shield" size={16} /><span class="num">{p.badges}</span> {tr('Abzeichen', 'badges')}</span>
							<span><PixelIcon name="check" size={16} /><span class="num">{p.quests}</span> Quests</span>
						</span>
						{#if p.showcase.length}
							<span class="showcase">
								{#each p.showcase as id (id)}
									{@const q = quests.get(id)}
									{#if q}<Badge icon={q.icon} rarity={q.rarity} size={32} label={pick(q.name)} />{/if}
								{/each}
							</span>
						{/if}
					</a>
				{/each}
			</div>
		{/if}
		<p class="soft note">
			{tr(
				'Hier steht, wer in den Einstellungen „Mit meinem Namen auf Bestenlisten erscheinen“ eingeschaltet hat.',
				'Listed are those who switched on “Appear on leaderboards with my name” in their settings.'
			)}
		</p>
	</div>
</section>

<style>
	.search {
		display: flex;
		align-items: center;
		gap: 10px;
		margin-top: 18px;
	}

	.list {
		--min: 300px;
		gap: 20px;
	}

	.card-skel {
		display: block;
		height: 160px;
	}

	.player {
		display: grid;
		gap: 14px;
	}

	.who {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.id {
		display: grid;
		flex: 1;
		gap: 6px;
		min-width: 0;
	}

	.name {
		overflow: hidden;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 20px;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.lv {
		color: var(--ink-soft);
		font-size: 0.85rem;
		font-weight: 800;
	}

	.rank {
		align-self: flex-start;
		color: var(--ink-soft);
		font-weight: 800;
	}

	.figures {
		display: flex;
		flex-wrap: wrap;
		gap: 6px 16px;
		font-size: 0.88rem;
		font-weight: 700;
	}

	.figures > span {
		display: inline-flex;
		align-items: center;
		gap: 6px;
	}

	.showcase {
		display: flex;
		gap: 4px;
	}

	.note {
		margin: 24px 0 0;
		font-weight: 600;
	}
</style>
