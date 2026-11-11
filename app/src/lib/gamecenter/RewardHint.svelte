<script lang="ts">
	import { account } from '$lib/account.svelte';
	import { DIFFICULTY_NAMES } from '$lib/games/format';
	import { tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { loadCatalog } from './store.svelte';
	import { coins } from './texts';
	import type { ModeReward } from './types';

	/**
	 * What a game pays, before it starts: a coin chip next to the game's title, opened the rules
	 * behind the number (from the API's reward table, rewards.py). Nothing for games without coins.
	 */
	let { game }: { game: string } = $props();

	let modes = $state<Record<string, ModeReward> | null>(null);
	let late = $state(0.2);
	let open = $state(false);
	let root = $state<HTMLElement>();

	$effect(() => {
		loadCatalog()
			.then((c) => {
				modes = c.rewards.games[game] ?? null;
				late = c.rewards.lateRate;
			})
			.catch(() => (modes = null));
	});

	const span = $derived.by(() => {
		if (!modes) return null;
		const all = Object.values(modes);
		return { min: Math.min(...all.map((m) => m.min)), max: Math.max(...all.map((m) => m.max)) };
	});

	const MODE_NAMES: Record<string, () => string> = {
		daily: () => tr('Tagesrätsel', 'Daily puzzle'),
		free: () => tr('Freies Spiel', 'Free game'),
		endless: () => tr('Je Runde', 'Per round'),
		match: () => tr('Je Match', 'Per match')
	};

	const pct = (x: number) => `${Math.round(x * 100)} %`;

	function rules(mode: string, m: ModeReward): string[] {
		const out: string[] = [];
		if (m.tries) out.push(tr('+3 für jeden Versuch, der übrig bleibt', '+3 for every guess left over'));
		if (m.speed) out.push(tr('Tempo-Bonus: bis +50 %, je schneller, desto mehr', 'Speed bonus: up to +50 %, the faster the more'));
		if (m.clean) out.push(tr('+25 % ohne Fehler und ohne Hilfe', '+25 % with no mistakes and no help'));
		if (m.loss) out.push(tr(`Nicht gelöst, aber zu Ende gespielt: ${m.loss} Coins`, `Not solved but played to the end: ${m.loss} coins`));
		if (m.per) out.push(tr(`1 Coin je ${m.per} Punkte, ab ${m.per * 2} Punkten`, `1 coin per ${m.per} points, from ${m.per * 2} points`));
		if (m.best) out.push(tr(`Neuer persönlicher Rekord: +${m.best}`, `New personal best: +${m.best}`));
		if (mode === 'match') {
			out.push(tr(`${m.play} fürs Spielen, +${m.win} für einen Sieg`, `${m.play} for playing, +${m.win} for a win`));
			if (m.draw) out.push(tr(`Remis: +${m.draw}`, `Draw: +${m.draw}`));
			if (m.modes?.ranked) out.push(tr(`Gewertet und im Turnier × 1,5`, `Ranked and in tournaments × 1.5`));
			if (m.tournament) out.push(tr(`Turniersieg: ${m.tournament['1']}, Platz 2: ${m.tournament['2']}`, `Tournament win: ${m.tournament['1']}, 2nd place: ${m.tournament['2']}`));
			out.push(tr('Nur für Matches, die wirklich gespielt wurden; wer geht, bekommt nichts', 'Only for matches really played; leaving gets you nothing'));
		}
		if (m.limit) out.push(tr(`${m.limit} Spiele am Tag zahlen voll, danach ${pct(late)}`, `${m.limit} games a day pay in full, then ${pct(late)}`));
		return out;
	}

	function onPointerdown(event: PointerEvent) {
		if (open && root && !root.contains(event.target as Node)) open = false;
	}
</script>

<svelte:window onpointerdown={onPointerdown} onkeydown={(e) => e.key === 'Escape' && (open = false)} />

{#if modes && span}
	<span class="hint" bind:this={root}>
		<button class="chip" aria-expanded={open} onclick={() => (open = !open)} title={tr('Was du hier verdienen kannst', 'What you can earn here')}>
			<PixelIcon name="coin" size={16} />
			<span class="num">{coins(span.min)}–{coins(span.max)} Coins</span>
		</button>
		{#if open}
			<div class="pop" role="dialog" aria-label={tr('Coins in diesem Spiel', 'Coins in this game')}>
				{#each Object.entries(modes) as [mode, m] (mode)}
					<section>
						<p class="row">
							<strong>{MODE_NAMES[mode]?.() ?? mode}</strong>
							<span class="num">{coins(m.min)}–{coins(m.max)}</span>
						</p>
						{#if m.levels}
							<ul class="levels">
								{#each Object.entries(m.levels) as [level, s] (level)}
									<li><span>{DIFFICULTY_NAMES[level] ?? level}</span><span class="num">{coins(s.min)}–{coins(s.max)}</span></li>
								{/each}
							</ul>
						{/if}
						<ul class="rules">
							{#each rules(mode, m) as rule (rule)}<li>{rule}</li>{/each}
						</ul>
					</section>
				{/each}
				<p class="foot">
					{#if account.user}
						<a href="/gamecenter/quests/">{tr('Quests bringen noch mehr →', 'Quests bring even more →')}</a>
					{:else}
						<a href="/account/">{tr('Coins gibt es mit Konto →', 'Coins come with an account →')}</a>
					{/if}
				</p>
			</div>
		{/if}
	</span>
{/if}

<style>
	.hint {
		position: relative;
		display: inline-block;
	}

	.chip {
		border: 0;
		font: inherit;
		font-weight: 800;
		cursor: pointer;
		background: color-mix(in srgb, var(--gold) 35%, var(--white));
		transition: transform var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.chip:hover {
			transform: translateY(-2px);
		}
	}

	.pop {
		position: absolute;
		top: calc(100% + 8px);
		left: 0;
		z-index: 15;
		display: grid;
		gap: 12px;
		width: min(340px, calc(100vw - 32px));
		padding: 14px 16px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		font-size: 0.85rem;
		font-weight: 600;
		white-space: normal;
		animation: rise var(--fast) var(--ease) both;
	}

	section {
		display: grid;
		gap: 6px;
	}

	.row,
	.levels li {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		margin: 0;
	}

	.row strong {
		font-weight: 800;
	}

	.levels,
	.rules {
		display: grid;
		gap: 2px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.levels li {
		padding: 2px 8px;
		background: var(--paper-2);
	}

	.rules li {
		padding-left: 14px;
		text-indent: -14px;
		color: var(--ink-soft);
	}

	.rules li::before {
		content: '▪ ';
		color: var(--gold);
	}

	.foot {
		margin: 0;
	}

	.foot a {
		font-weight: 800;
	}
</style>
