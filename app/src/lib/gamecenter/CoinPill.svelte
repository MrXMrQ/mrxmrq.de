<script lang="ts">
	import DailyCoins from './DailyCoins.svelte';
	import { account } from '$lib/account.svelte';
	import { GAMES } from '$lib/games';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import Badge from './Badge.svelte';
	import { gc, markSeen } from './store.svelte';
	import { ago, coins, coinsLabel, coinsShort, pick, rarityName } from './texts';
	import type { Note } from './types';

	/**
	 * The coins in the header and, opened, the notification center: balance, level, the latest
	 * notifications and the ways into the Gamecenter. Only for accounts.
	 */
	let open = $state(false);
	let root = $state<HTMLElement>();
	let bumped = $state(false);

	$effect(() => {
		void gc.bump;
		bumped = true;
		const t = setTimeout(() => (bumped = false), 450);
		return () => clearTimeout(t);
	});

	function toggle() {
		open = !open;
		if (open) markSeen();
	}

	function onPointerdown(event: PointerEvent) {
		if (open && root && !root.contains(event.target as Node)) open = false;
	}

	function onKeydown(event: KeyboardEvent) {
		if (open && event.key === 'Escape') {
			open = false;
			root?.querySelector<HTMLElement>('.pill')?.focus();
		}
	}

	function line(note: Note): { title: string; sub: string } {
		const d = note.data;
		if (note.kind === 'quest') {
			return {
				title: pick(d.name),
				sub: d.rarity ? `${tr('Erfolg', 'Achievement')} · ${rarityName(d.rarity)}` : d.id === 'd-all' ? tr('Tagesbonus', 'Daily bonus') : tr('Tages-Quest', 'Daily quest')
			};
		}
		if (note.kind === 'welcome') {
			return { title: tr('Willkommen im Gamecenter', 'Welcome to the Gamecenter'), sub: tr(`${d.quests} Quests nachgeholt`, `${d.quests} quests caught up`) };
		}
		const game = GAMES.find((g) => g.id === d.game)?.name ?? d.game;
		if (d.pot) return { title: tr(`${game}: Pot gewonnen`, `${game}: pot won`), sub: tr('Der Einsatz aller', 'Everyone’s stake') };
		if (d.pasch) return { title: tr('Pixel-Pasch gewürfelt', 'Pixel-Pasch rolled'), sub: tr('Fünf gleiche', 'Five of a kind') };
		const what = d.tournament ? tr(`Turnier, Platz ${d.place}`, `tournament, place ${d.place}`) : d.outcome === 'win' ? tr('Sieg', 'win') : d.outcome === 'draw' ? tr('Remis', 'draw') : tr('gespielt', 'played');
		return { title: `${game}: ${what}`, sub: tr('Coins für ein Match', 'Coins for a match') };
	}

	const notes = $derived([...gc.notes].reverse().slice(0, 20));
	const now = $derived(open ? Date.now() : 0);
</script>

<svelte:window onpointerdown={onPointerdown} onkeydown={onKeydown} />

{#if account.user}
	<div class="center" bind:this={root}>
		<button
			class="pill"
			class:bump={bumped && gc.ready}
			aria-expanded={open}
			aria-controls="gc-center"
			aria-label={tr(`${coinsLabel(gc.balance)}, Benachrichtigungen`, `${coinsLabel(gc.balance)}, notifications`) + (gc.unseen ? tr(` (${gc.unseen} neu)`, ` (${gc.unseen} new)`) : '') + (gc.daily && !gc.daily.claimed ? tr(', Daily Coins abholbereit', ', Daily Coins ready') : '')}
			title={tr(`${coinsLabel(gc.balance)} · Benachrichtigungen`, `${coinsLabel(gc.balance)} · notifications`)}
			onclick={toggle}
		>
			<span class="coin"><PixelIcon name="coin" size={16} /></span>
			<span class="num">{gc.ready ? coinsShort(gc.balance) : '…'}</span>
			{#if gc.unseen}<span class="dot" aria-hidden="true"></span>
			{:else if gc.daily && !gc.daily.claimed}<span class="dot daily" aria-hidden="true"></span>{/if}
		</button>

		{#if open}
			<div class="panel" id="gc-center" role="dialog" aria-label={tr('Gamecenter', 'Gamecenter')}>
				<div class="top">
					<div>
						<p class="eyebrow">{tr('Dein Guthaben', 'Your balance')}</p>
						<p class="balance num"><PixelIcon name="coin" size={24} />{coins(gc.balance)}</p>
					</div>
					{#if gc.level}
						<div class="level">
							<span class="lv">{tr('Level', 'Level')} <strong class="num">{gc.level.level}</strong></span>
							<span class="bar" style:--p={gc.level.progress}><span></span></span>
							<span class="next">{tr(`noch ${coins(gc.level.to - gc.earned)} bis Level ${gc.level.level + 1}`, `${coins(gc.level.to - gc.earned)} to level ${gc.level.level + 1}`)}</span>
						</div>
					{/if}
				</div>

				<DailyCoins compact />

				<nav class="links" aria-label="Gamecenter">
					<a href="/gamecenter/#automat" onclick={() => (open = false)}><PixelIcon name="diamond" size={16} />{tr('Automaten', 'Slot machines')}</a>
					<a href="/gamecenter/quests/" onclick={() => (open = false)}><PixelIcon name="check" size={16} />Quests</a>
					<a href="/gamecenter/spieler/" onclick={() => (open = false)}><PixelIcon name="user" size={16} />{tr('Spieler', 'Players')}</a>
					<a href="/gamecenter/profil/?name={encodeURIComponent(account.user.name)}" onclick={() => (open = false)}><PixelIcon name="shield" size={16} />{tr('Profil', 'Profile')}</a>
				</nav>

				<p class="eyebrow list-head">{tr('Benachrichtigungen', 'Notifications')}</p>
				{#if notes.length}
					<ul class="notes">
						{#each notes as note (note.id)}
							{@const l = line(note)}
							<li class:new={!note.seen}>
								{#if note.kind === 'quest' && note.data.rarity}
									<Badge icon={note.data.icon} rarity={note.data.rarity} size={32} />
								{:else}
									<span class="mini" data-tone={note.kind === 'quest' ? 'gold' : 'emerald'}>
										<PixelIcon name={note.kind === 'quest' ? note.data.icon : 'coin'} size={16} />
									</span>
								{/if}
								<span class="what">
									<span class="t">{l.title}</span>
									<span class="s">{l.sub} · {ago(note.at, now)}</span>
								</span>
								{#if note.data.coins}<span class="plus num">+{coins(note.data.coins)}</span>{/if}
							</li>
						{/each}
					</ul>
				{:else}
					<p class="empty">{tr('Noch nichts. Spiel eine Runde, schließ eine Quest ab, dann steht es hier.', 'Nothing yet. Play a round or complete a quest and it shows up here.')}</p>
				{/if}
			</div>
		{/if}
	</div>
{/if}

<style>
	.center {
		position: relative;
	}

	.pill {
		position: relative;
		display: inline-flex;
		align-items: center;
		gap: 6px;
		height: 40px;
		padding: 0 6px 0 8px;
		border: 0;
		background: none;
		color: var(--ink);
		cursor: pointer;
		transition: background var(--fast) var(--ease);
	}

	/* flat like the header's buttons: a soft wash under the pointer and while the panel is open */
	@media (hover: hover) {
		.pill:hover {
			background: color-mix(in srgb, var(--ink) 7%, transparent);
		}
	}

	.pill[aria-expanded='true'] {
		background: color-mix(in srgb, var(--gold) 22%, transparent);
	}

	.pill.bump .coin {
		animation: bump 0.45s var(--ease);
	}

	@keyframes bump {
		40% {
			translate: 0 -4px;
		}
	}

	.coin {
		display: grid;
		place-items: center;
		width: 28px;
		height: 28px;
		background: var(--gold);
		color: var(--on-tone);
	}

	/* always as wide as five characters (coinsShort never gives more), so a growing balance
	   never moves the header's tabs (Header.svelte measures with this width) */
	/* the number before the coin, right-aligned: the room kept for longer balances stays on the
	   left, so the pill reads "1.234 (coin)" right next to the avatar, without a gap */
	.pill .num {
		order: -1;
		width: 5.2ch;
		font-size: 0.95rem;
		font-weight: 800;
		font-variant-numeric: tabular-nums;
		text-align: right;
		white-space: nowrap;
	}

	.dot {
		position: absolute;
		top: -3px;
		right: -3px;
		width: 10px;
		height: 10px;
		background: var(--redstone);
		box-shadow: 0 0 0 2px var(--paper);
	}

	/* Daily Coins waiting: a gold dot instead of the red one of news */
	.dot.daily {
		background: var(--gold);
	}

	.panel {
		position: absolute;
		top: calc(100% + 10px);
		right: 0;
		z-index: 20;
		width: min(380px, calc(100vw - 24px));
		max-height: min(560px, calc(100vh - 100px));
		overflow-y: auto;
		padding: 16px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		animation: rise var(--fast) var(--ease) both;
	}

	.top {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-end;
		justify-content: space-between;
		gap: 12px;
	}

	.balance {
		display: flex;
		align-items: center;
		gap: 8px;
		margin: 6px 0 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 1;
	}

	.balance :global(svg) {
		color: var(--gold);
	}

	.level {
		display: grid;
		gap: 4px;
		min-width: 150px;
		font-size: 0.8rem;
		font-weight: 700;
	}

	.lv strong {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
	}

	.bar {
		display: block;
		height: 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
	}

	.bar span {
		display: block;
		width: calc(var(--p) * 100%);
		height: 100%;
		background: var(--gold);
	}

	.next {
		color: var(--ink-soft);
	}

	.links {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 6px;
		margin: 16px 0;
	}

	.links a {
		display: flex;
		align-items: center;
		gap: 8px;
		padding: 8px 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		font-weight: 700;
		text-decoration: none;
		transition: background var(--fast) var(--ease);
	}

	.links a:hover {
		background: color-mix(in srgb, var(--gold) 30%, var(--white));
	}

	.list-head {
		margin: 0 0 8px;
	}

	.notes {
		display: grid;
		gap: 2px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.notes li {
		display: flex;
		align-items: center;
		gap: 10px;
		padding: 6px;
	}

	.notes li.new {
		background: color-mix(in srgb, var(--gold) 16%, transparent);
	}

	.mini {
		display: grid;
		place-items: center;
		flex: none;
		width: 32px;
		height: 32px;
		margin: 3px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.what {
		display: grid;
		flex: 1;
		min-width: 0;
	}

	.t {
		overflow: hidden;
		font-weight: 800;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.s {
		color: var(--ink-soft);
		font-size: 0.8rem;
	}

	.plus {
		font-weight: 800;
	}

	.empty {
		margin: 0;
		color: var(--ink-soft);
	}

	/* where the header gets tight (Header.svelte), the coin alone; the number is in the panel */
	@media (max-width: 1350px) and (min-width: 761px) {
		.pill {
			padding-right: 6px;
		}

		.pill .num {
			display: none;
		}
	}

	/* phones: the header (not sticky there) holds the panel across its whole width */
	@media (max-width: 760px) {
		.center {
			position: static;
		}

		.panel {
			top: calc(100% + 6px);
			right: 12px;
			left: 12px;
			width: auto;
		}
	}
</style>
