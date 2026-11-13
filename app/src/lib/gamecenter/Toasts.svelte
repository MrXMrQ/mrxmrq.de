<script lang="ts">
	import { fly } from 'svelte/transition';
	import { GAMES } from '$lib/games';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import Badge from './Badge.svelte';
	import { dismiss, gc, hold } from './store.svelte';
	import { coinsLabel, pick, rarityName } from './texts';
	import type { Note } from './types';

	/**
	 * Achievement toasts in the corner (bottom right; on phones at the top), like on Steam: they
	 * slide in, stay a few seconds (longer while the pointer rests on them) and never take the
	 * game's clicks or keys (no focus, the corner only).
	 */

	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;

	function gameName(id: string) {
		return GAMES.find((g) => g.id === id)?.name ?? id;
	}

	function view(note: Note) {
		const d = note.data;
		if (note.kind === 'quest' && d.rarity) {
			return { eyebrow: tr('Erfolg freigeschaltet!', 'Achievement unlocked!'), title: pick(d.name), sub: rarityName(d.rarity), href: '/gamecenter/quests/' };
		}
		if (note.kind === 'quest') {
			const bonus = d.id === 'd-all';
			return { eyebrow: bonus ? tr('Tagesbonus!', 'Daily bonus!') : tr('Tages-Quest geschafft', 'Daily quest done'), title: pick(d.name), sub: '', href: '/gamecenter/quests/' };
		}
		if (note.kind === 'welcome') {
			return {
				eyebrow: tr('Willkommen im Gamecenter', 'Welcome to the Gamecenter'),
				title: tr(`${d.quests} Quests aus deinen bisherigen Spielen`, `${d.quests} quests from your games so far`),
				sub: tr(`${d.badges} Abzeichen`, `${d.badges} badges`),
				href: '/gamecenter/quests/'
			};
		}
		if (d.pot) return { eyebrow: tr('Pot gewonnen!', 'Pot won!'), title: gameName(d.game), sub: '', href: '/gamecenter/#buchungen' };
		if (d.pasch) return { eyebrow: tr('Pixel-Pasch!', 'Pixel-Pasch!'), title: tr('Fünf gleiche gewürfelt', 'Five of a kind rolled'), sub: '', href: '/gamecenter/#buchungen' };
		const outcome = d.tournament
			? tr(`Turnier, Platz ${d.place}`, `Tournament, place ${d.place}`)
			: d.outcome === 'win'
				? tr('Sieg', 'Win')
				: d.outcome === 'draw'
					? tr('Remis', 'Draw')
					: tr('Gespielt', 'Played');
		return { eyebrow: tr('Coins erhalten', 'Coins received'), title: `${gameName(d.game)}: ${outcome}`, sub: '', href: '/gamecenter/' };
	}
</script>

<div class="toasts" aria-live="polite" aria-relevant="additions">
	{#each gc.toasts as toast (toast.key)}
		{@const v = view(toast.note)}
		{@const d = toast.note.data}
		<a
			class="toast"
			class:legendary={d.rarity === 'legendary'}
			href={v.href}
			tabindex="-1"
			in:fly={{ x: 380, duration: reduced ? 0 : 420, opacity: 1 }}
			out:fly={{ x: 380, duration: reduced ? 0 : 260 }}
			onpointerenter={() => hold(toast.key, true)}
			onpointerleave={() => hold(toast.key, false)}
			onclick={() => dismiss(toast.key)}
		>
			{#if toast.note.kind === 'quest' && d.rarity}
				<Badge icon={d.icon} rarity={d.rarity} size={48} />
			{:else}
				<span class="ico" data-tone={toast.note.kind === 'quest' ? 'gold' : 'emerald'}>
					<PixelIcon name={toast.note.kind === 'quest' ? d.icon : 'coin'} size={24} />
				</span>
			{/if}
			<span class="txt">
				<span class="eyebrow">{v.eyebrow}</span>
				<strong class="title">{v.title}</strong>
				<span class="sub">
					{#if d.coins}<span class="coins"><PixelIcon name="coin" size={16} />+{coinsLabel(d.coins)}</span>{/if}
					{#if v.sub}<span>{v.sub}</span>{/if}
				</span>
			</span>
			<span class="time" aria-hidden="true"></span>
		</a>
	{/each}
</div>

<style>
	.toasts {
		position: fixed;
		right: 16px;
		bottom: 16px;
		z-index: 40;
		display: flex;
		flex-direction: column;
		align-items: flex-end;
		gap: 10px;
		width: min(380px, calc(100vw - 32px));
		pointer-events: none;
	}

	/* phones: at the top, away from the game's touch controls */
	@media (max-width: 760px) {
		.toasts {
			top: 12px;
			bottom: auto;
			flex-direction: column-reverse;
		}
	}

	.toast {
		position: relative;
		display: flex;
		align-items: center;
		gap: 14px;
		width: 100%;
		padding: 12px 16px 14px 12px;
		overflow: hidden;
		background: var(--night);
		color: var(--night-fg);
		box-shadow: var(--outline), var(--drop);
		text-decoration: none;
		pointer-events: auto;
	}

	.toast.legendary {
		box-shadow:
			0 0 0 3px var(--gold),
			var(--outline),
			var(--drop);
	}

	.ico {
		display: grid;
		place-items: center;
		flex: none;
		width: 48px;
		height: 48px;
		margin: 3px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.txt {
		display: flex;
		flex-direction: column;
		gap: 4px;
		min-width: 0;
	}

	/* smaller than the pixel font allows: the body font, like every small label */
	.eyebrow {
		margin: 0;
		color: var(--gold);
		font-family: var(--font-body);
		font-size: 0.72rem;
		font-weight: 800;
		line-height: 1.2;
		letter-spacing: 0.08em;
	}

	.title {
		overflow: hidden;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 1;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.sub {
		display: flex;
		flex-wrap: wrap;
		gap: 4px 12px;
		font-size: 0.85rem;
		font-weight: 700;
		opacity: 0.9;
	}

	.coins {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		color: var(--gold);
	}

	/* how long it stays: a line that runs out */
	.time {
		position: absolute;
		inset: auto 0 0;
		height: 3px;
		background: var(--gold);
		transform-origin: left;
		animation: run-out 6.5s linear both;
	}

	.toast:hover .time {
		animation-play-state: paused;
	}

	@keyframes run-out {
		to {
			transform: scaleX(0);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.time {
			animation: none;
		}
	}
</style>
