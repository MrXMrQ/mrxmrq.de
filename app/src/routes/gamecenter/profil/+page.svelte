<script lang="ts">
	import { page } from '$app/state';
	import { account, api, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import Avatar from '$lib/gamecenter/Avatar.svelte';
	import Badge from '$lib/gamecenter/Badge.svelte';
	import QuestCard from '$lib/gamecenter/QuestCard.svelte';
	import { gc } from '$lib/gamecenter/store.svelte';
	import { coins, fmtDate, groupInfo, pick, rarityName, RARITY_TONE } from '$lib/gamecenter/texts';
	import type { Profile, Quest, Rarity } from '$lib/gamecenter/types';
	import { GAMES, gameHref } from '$lib/games';
	import { tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import McHero from '$lib/minecraft/McHero.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';
	import StatTile from '$lib/minecraft/StatTile.svelte';

	/**
	 * A player's public profile: level, coins earned, badges with their dates, the quests done,
	 * what is close, and figures per game. The name comes from ?name= (prerendered page).
	 */
	let profile = $state<Profile | null>(null);
	let problem = $state<string | null>(null);
	/** the badge grid: the unlocked ones first, all 45 on request */
	let allBadges = $state(false);

	$effect(() => {
		void gc.bump; // one's own profile follows new coins and badges
		if (!account.ready) return;
		const name = page.url.searchParams.get('name') ?? '';
		problem = null;
		if (!name) {
			profile = null;
			problem = tr('Hier fehlt der Name.', 'The name is missing here.');
			return;
		}
		api<Profile>(`gc/players/${encodeURIComponent(name)}`)
			.then((res) => (profile = res))
			.catch((err) => {
				profile = null;
				problem = errorText(err);
			});
	});

	const ORDER: Rarity[] = ['legendary', 'epic', 'rare', 'common'];

	const earned = $derived(
		(profile?.permanent ?? []).filter((q) => q.doneAt).sort((a, b) => ORDER.indexOf(a.rarity!) - ORDER.indexOf(b.rarity!) || b.doneAt! - a.doneAt!)
	);
	const missing = $derived((profile?.permanent ?? []).filter((q) => !q.doneAt));
	const history = $derived([...earned].sort((a, b) => b.doneAt! - a.doneAt!));
	/** closest to done first, locked ones last */
	const close = $derived(
		missing
			.filter((q) => !q.locked && (q.progress ?? 0) > 0)
			.sort((a, b) => (b.progress ?? 0) / b.goal - (a.progress ?? 0) / a.goal)
			.slice(0, 6)
	);
	const byId = $derived(new Map((profile?.permanent ?? []).map((q) => [q.id, q])));
	const rarityCount = $derived(ORDER.map((r) => ({ rarity: r, n: earned.filter((q) => q.rarity === r).length })));

	interface Figure {
		label: string;
		value: string;
	}

	function figures(p: Profile): { id: string; figures: Figure[] }[] {
		const s = p.stats;
		const n = (v: number | null | undefined) => (v == null ? '–' : coins(v));
		return [
			{ id: 'wordle', figures: [{ label: tr('Gelöst', 'Solved'), value: n(s.wordle.won) }] },
			{
				id: 'sudoku',
				figures: [
					{ label: tr('Gelöst', 'Solved'), value: n(s.sudoku.won) },
					{ label: tr('Schwer+', 'Hard+'), value: n(s.sudoku.hard) },
					{ label: tr('Fehlerfrei', 'Clean'), value: n(s.sudoku.clean) }
				]
			},
			{ id: 'puzzles', figures: [{ label: tr('Gelöst', 'Solved'), value: n(s.puzzles.won) }] },
			{
				id: 'pixelsweeper',
				figures: [
					{ label: tr('Gewonnen', 'Won'), value: n(s.pixelsweeper.won) },
					{ label: tr('Schwer', 'Hard'), value: n(s.pixelsweeper.hard) }
				]
			},
			{
				id: 'snake',
				figures: [
					{ label: tr('Bestwert', 'Best'), value: n(s.snake.best) },
					{ label: tr('Runden', 'Rounds'), value: n(s.snake.rounds) }
				]
			},
			{
				id: 'chess',
				figures: [
					{ label: tr('Siege', 'Wins'), value: n(s.chess.won) },
					{ label: 'Elo', value: n(s.chess.rating) }
				]
			},
			{
				id: 'pixel-pasch',
				figures: [
					{ label: tr('Siege', 'Wins'), value: n(s['pixel-pasch'].won) },
					{ label: tr('Fünferpasche', 'Five of a kinds'), value: n(s['pixel-pasch'].five) }
				]
			},
			{ id: 'pixel-ships', figures: [{ label: tr('Siege', 'Wins'), value: n(s['pixel-ships'].won) }] }
		];
	}

	useFooter(() => ({
		links: [
			{ href: '#abzeichen', label: tr('Abzeichen', 'Badges') },
			{ href: '#fortschritt', label: tr('Fortschritt', 'Progress') },
			{ href: '#verlauf', label: tr('Verlauf', 'History') },
			{ href: '#spiele', label: tr('Spiele', 'Games') }
		]
	}));
</script>

<svelte:head>
	<title>{profile ? `${profile.name} · ` : ''}{tr('Profil', 'Profile')} · Gamecenter · mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<McHero
	tone="pink"
	eyebrow={tr('Gamecenter · Spielerprofil', 'Gamecenter · player profile')}
	title={profile?.name ?? tr('Spieler', 'Player')}
	lead={profile
		? tr(`Level ${profile.level.level} · dabei seit ${fmtDate(Date.parse(profile.since))}`, `Level ${profile.level.level} · playing since ${fmtDate(Date.parse(profile.since))}`) +
			(profile.me ? tr(' · dein Profil', ' · your profile') : '')
		: tr('Abzeichen, Quests und Spiele', 'Badges, quests and games')}
>
	{#if profile && earned.length}
		<div class="showcase">
			{#each earned.slice(0, 5) as q (q.id)}
				<Badge icon={q.icon} rarity={q.rarity} size={48} label={pick(q.name)} />
			{/each}
		</div>
	{/if}
	{#snippet aside()}
		{#if profile}
			<div class="box card-id" data-tone="gold">
				<Avatar name={profile.name} size={84} />
				<div class="lvbox">
					<p class="eyebrow">{tr('Level', 'Level')}</p>
					<p class="lvnum num">{profile.level.level}</p>
					<span class="bar" style:--p={profile.level.progress}><span></span></span>
					<p class="next">{coins(profile.earned)} / {coins(profile.level.to)} Coins</p>
				</div>
			</div>
		{/if}
	{/snippet}
</McHero>

{#if problem}
	<section class="band teeth" aria-label={tr('Profil', 'Profile')}>
		<div class="wrap">
			<div class="box flat" role="alert">
				<p>{problem}</p>
				<a class="btn small" href="/gamecenter/spieler/">{tr('Zu allen Spielern', 'To all players')}</a>
			</div>
		</div>
	</section>
{:else if profile}
	<section class="band teeth" data-band="night" aria-labelledby="figures-h">
		<BandDeco stars seed={71} count={6} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="figures-h" class="h-band">{tr('Überblick', 'Overview')}</h2>
					<p class="soft">
						{profile.me && profile.balance !== undefined
							? tr(`Dein Guthaben: ${coins(profile.balance)} Coins`, `Your balance: ${coins(profile.balance)} coins`)
							: tr('Was zählt, nicht was gerade auf dem Konto liegt', 'What counts, not what sits in the wallet')}
					</p>
				</div>
			</div>
			<div class="grid tiles">
				<StatTile label={tr('Coins verdient', 'Coins earned')} value={profile.earned} format={(v) => coins(Math.round(v))} icon="coin" tone="gold" i={0} />
				<StatTile
					label={tr('Abzeichen', 'Badges')}
					value={profile.badges}
					hint={tr(`von ${profile.permanent.length}`, `of ${profile.permanent.length}`)}
					icon="shield"
					tone="amethyst"
					i={1}
				/>
				<StatTile
					label="Quests"
					value={profile.questsDone}
					hint={tr(`davon ${profile.dailyDone} Tages-Quests`, `${profile.dailyDone} of them daily quests`)}
					icon="check"
					tone="sky"
					i={2}
				/>
				<StatTile
					label={tr('Siege', 'Wins')}
					value={profile.matches.won}
					hint={tr(
						`in ${profile.matches.played} Matches gegen ${profile.matches.rivals} Konten`,
						`in ${profile.matches.played} matches against ${profile.matches.rivals} accounts`
					)}
					icon="sword"
					tone="emerald"
					i={3}
				/>
				<StatTile
					label={tr('Tage in Folge', 'Days in a row')}
					value={profile.active.current}
					hint={tr(`Bestwert ${profile.active.best}`, `Best ${profile.active.best}`)}
					icon="clock"
					tone="lava"
					i={0}
				/>
				<StatTile
					label={tr('Spiele', 'Games')}
					value={profile.gamesPlayed}
					hint={tr(`von 8 · beste Rätselserie ${profile.streakBest}`, `of 8 · best puzzle streak ${profile.streakBest}`)}
					icon="controller"
					tone="pink"
					i={1}
				/>
			</div>
		</div>
	</section>

	<section id="abzeichen" class="band teeth" aria-labelledby="badges-h">
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="badges-h" class="h-band">{tr('Abzeichen', 'Badges')}</h2>
					<p class="soft">
						{#each rarityCount as r, i (r.rarity)}{i ? ' · ' : ''}{r.n} {rarityName(r.rarity)}{/each}
					</p>
				</div>
			</div>
			{#if earned.length}
				<div class="badge-tabs" role="tablist" aria-label={tr('Abzeichen zeigen', 'Show badges')}>
					<button role="tab" aria-selected={!allBadges} onclick={() => (allBadges = false)}>{tr(`Freigeschaltet · ${earned.length}`, `Unlocked · ${earned.length}`)}</button>
					<button role="tab" aria-selected={allBadges} onclick={() => (allBadges = true)}>{tr(`Alle · ${earned.length + missing.length}`, `All · ${earned.length + missing.length}`)}</button>
				</div>
			{/if}
			<ul class="badges">
				{#each allBadges || !earned.length ? [...earned, ...missing] : earned as q, i (q.id)}
					<li class:off={!q.doneAt} data-tone={RARITY_TONE[q.rarity!]} style:--i={i % 6} use:reveal={false}>
						<Badge icon={q.icon} rarity={q.rarity} size={56} earned={!!q.doneAt} />
						<span class="bname">{pick(q.name)}</span>
						<span class="bdesc">{pick(q.desc)}</span>
						<span class="bmeta">
							{rarityName(q.rarity!)}{q.doneAt ? ` · ${fmtDate(q.doneAt)}` : ''}
						</span>
					</li>
				{/each}
			</ul>
		</div>
	</section>

	{#if close.length}
		<section id="fortschritt" class="band teeth" data-tone="sky" aria-labelledby="progress-h">
			<BandDeco seed={72} count={4} />
			<div class="wrap">
				<div class="band-head" use:reveal>
					<div>
						<h2 id="progress-h" class="h-band">{tr('Fast geschafft', 'Almost there')}</h2>
						<p class="soft">{tr('Die offenen Erfolge, die am nächsten sind', 'The open achievements that are closest')}</p>
					</div>
				</div>
				<div class="grid progress">
					{#each close as quest, i (quest.id)}
						<div use:reveal style:--i={i % 3}><QuestCard {quest} compact before={quest.after ? byId.get(quest.after) : undefined} /></div>
					{/each}
				</div>
			</div>
		</section>
	{/if}

	<section id="verlauf" class="band teeth" data-tone="grass" aria-labelledby="history-h">
		<BandDeco seed={73} count={4} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="history-h" class="h-band">{tr('Verlauf', 'History')}</h2>
					<p class="soft">{tr('Abgeschlossene Erfolge, der neueste zuerst', 'Completed achievements, newest first')}</p>
				</div>
			</div>
			{#if history.length}
				<ol class="box flat timeline">
					{#each history as q (q.id)}
						<li>
							<span class="when">{fmtDate(q.doneAt!)}</span>
							<Badge icon={q.icon} rarity={q.rarity} size={32} />
							<span class="what"><strong>{pick(q.name)}</strong> <span class="muted">· {groupInfo(q.group).name}</span></span>
							<span class="num plus">+{coins(q.coins)}</span>
						</li>
					{/each}
				</ol>
			{:else}
				<div class="box flat"><p>{tr('Noch kein Erfolg. Der erste ist nur ein Spiel entfernt.', 'No achievement yet. The first one is just one game away.')}</p></div>
			{/if}
		</div>
	</section>

	<section id="spiele" class="band teeth" data-tone="amethyst" aria-labelledby="games-h">
		<BandDeco seed={74} count={4} />
		<div class="wrap">
			<div class="band-head" use:reveal>
				<div>
					<h2 id="games-h" class="h-band">{tr('Spiele', 'Games')}</h2>
					<p class="soft">{tr('Die Zahlen je Spiel', 'The figures per game')}</p>
				</div>
			</div>
			<div class="grid games">
				{#each figures(profile) as g, i (g.id)}
					{@const game = GAMES.find((x) => x.id === g.id)}
					{#if game}
						<a class="box lift game" href={gameHref(game.id)} style:--i={i % 4} use:reveal>
							<span class="ghead">
								<span class="ico" data-tone={game.tone}><PixelIcon name={game.icon} size={16} /></span>
								<strong>{game.name}</strong>
							</span>
							<dl>
								{#each g.figures as f (f.label)}
									<div><dt>{f.label}</dt><dd class="num">{f.value}</dd></div>
								{/each}
							</dl>
						</a>
					{/if}
				{/each}
			</div>
		</div>
	</section>
{:else}
	<section class="band teeth" aria-label={tr('Profil', 'Profile')}>
		<div class="wrap"><span class="skeleton block"></span></div>
	</section>
{/if}

<style>
	.showcase {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
		margin-top: 18px;
	}

	.card-id {
		display: flex;
		align-items: center;
		gap: 18px;
	}

	.lvbox p {
		margin: 0;
	}

	.lvnum {
		font-family: var(--font-display);
		font-size: var(--pix-6);
		line-height: 1;
	}

	.bar {
		display: block;
		width: 150px;
		height: 10px;
		margin: 8px 0 6px;
		background: color-mix(in srgb, var(--white) 60%, transparent);
		box-shadow: var(--outline-thin);
	}

	.bar span {
		display: block;
		width: calc(var(--p) * 100%);
		height: 100%;
		background: var(--grass);
	}

	.next {
		font-size: 0.8rem;
		font-weight: 800;
	}

	.tiles {
		--min: 220px;
		gap: 20px;
	}

	.badge-tabs {
		display: inline-flex;
		gap: 2px;
		margin: 2px 2px 16px;
		padding: 4px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.badge-tabs button {
		min-height: 40px;
		padding: 6px 12px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.badge-tabs button[aria-selected='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.badges {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(180px, 100%), 1fr));
		gap: 14px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.badges li {
		display: grid;
		justify-items: center;
		gap: 6px;
		padding: 14px 10px;
		background: var(--white);
		color: var(--ink);
		text-align: center;
		box-shadow: var(--outline-thin);
	}

	.badges li:not(.off) {
		background: color-mix(in srgb, var(--tone) 16%, var(--white));
	}

	.badges li.off {
		opacity: 0.65;
	}

	.bname {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 20px;
		text-transform: uppercase;
	}

	.bdesc {
		font-size: 0.82rem;
	}

	.bmeta {
		color: var(--ink-soft);
		font-size: 0.75rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.progress {
		--min: 320px;
		gap: 10px 16px;
	}

	.timeline {
		display: grid;
		gap: 2px;
		margin: 0;
		padding: 12px;
		list-style: none;
	}

	.timeline li {
		display: grid;
		grid-template-columns: 9ch auto minmax(0, 1fr) auto;
		align-items: center;
		gap: 12px;
		padding: 4px 6px;
	}

	.timeline li:nth-child(odd) {
		background: var(--paper-2);
	}

	.when {
		color: var(--ink-soft);
		font-size: 0.82rem;
		font-weight: 700;
	}

	.what {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.plus {
		font-weight: 800;
	}

	.games {
		--min: 220px;
		gap: 16px 20px;
	}

	.game {
		display: grid;
		gap: 12px;
	}

	.ghead {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.ghead strong {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 20px;
		text-transform: uppercase;
	}

	.ico {
		display: grid;
		place-items: center;
		width: 32px;
		height: 32px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	dl {
		display: flex;
		flex-wrap: wrap;
		gap: 8px 20px;
		margin: 0;
	}

	dt {
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.75;
	}

	dd {
		margin: 2px 0 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
	}

	.skeleton.block {
		display: block;
		height: 300px;
	}

	@media (max-width: 560px) {
		.timeline li {
			grid-template-columns: auto minmax(0, 1fr) auto;
		}

		.when {
			grid-column: 1 / -1;
		}
	}
</style>
