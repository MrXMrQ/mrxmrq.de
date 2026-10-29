<script lang="ts">
	import { tr } from '$lib/i18n';
	import { BOXES, LOWER, OUT_TEXT, UPPER, UPPER_BONUS_AT } from './sheet';
	import type { Box, LastEvent, PlayerView } from './types';

	/**
	 * The score sheet with one column per player. In the column of the player to move the free
	 * boxes show what the dice would give (the server's `options`): buttons for that player, faint
	 * numbers for everyone else. Striking a box (0 points) needs a second click.
	 */
	let {
		players,
		turn,
		you,
		options,
		canScore = false,
		last = null,
		onscore
	}: {
		players: PlayerView[];
		turn: number | null;
		you: number | null;
		options: Partial<Record<Box, number>> | null;
		canScore?: boolean;
		/** the box entered last, briefly marked */
		last?: LastEvent | null;
		onscore?: (box: Box) => void;
	} = $props();

	let confirm = $state<Box | null>(null);

	// a new roll or turn: no half-confirmed strike stays
	$effect(() => {
		void options;
		void turn;
		confirm = null;
	});

	function pick(box: Box) {
		if (!onscore || !options || options[box] === undefined) return;
		if (options[box] === 0 && confirm !== box) {
			confirm = box;
			return;
		}
		confirm = null;
		onscore(box);
	}

	const flash = (p: PlayerView, box: Box) => !!last && last.seat === p.seat && last.box === box;
</script>

<div class="wrap-sheet">
	<table class="sheet" style:--cols={players.length}>
		<caption class="visually-hidden">{tr('Spielzettel', 'Score sheet')}</caption>
		<thead>
			<tr>
				<th scope="col" class="label-col">{tr('Feld', 'Box')}</th>
				{#each players as p (p.seat)}
					<th scope="col" class="player" class:turn={p.seat === turn} class:me={p.seat === you} class:out={!!p.out}>
						<span class="who">
							<span class="dot" class:on={p.connected} title={p.connected ? tr('Verbunden', 'Connected') : tr('Nicht verbunden', 'Not connected')}></span>
							<span class="pname" title={p.name}>{p.name}</span>
						</span>
						{#if p.seat === turn}<span class="tag">{tr('am Zug', 'on turn')}</span>{:else if p.out}<span class="tag out-tag" title={OUT_TEXT[p.out]}>{tr('raus', 'out')}</span>{:else if p.seat === you}<span class="tag you">{tr('du', 'you')}</span>{/if}
					</th>
				{/each}
			</tr>
		</thead>
		<tbody>
			{#each UPPER as box (box)}{@render row(box)}{/each}
			<tr class="sum">
				<th scope="row">{tr('Summe oben', 'Upper total')}</th>
				{#each players as p (p.seat)}<td class="num" class:turn={p.seat === turn}>{p.upper}</td>{/each}
			</tr>
			<tr class="sum bonus">
				<th scope="row">Bonus <span class="hint">{tr('ab', 'from')} {UPPER_BONUS_AT}: +35</span></th>
				{#each players as p (p.seat)}
					<td class="num" class:turn={p.seat === turn} class:got={p.bonus > 0}>
						{#if p.bonus}+{p.bonus}{:else}<span class="need" title={tr(`noch ${Math.max(0, UPPER_BONUS_AT - p.upper)} bis zum Bonus`, `${Math.max(0, UPPER_BONUS_AT - p.upper)} more to the bonus`)}>{p.upper}/{UPPER_BONUS_AT}</span>{/if}
					</td>
				{/each}
			</tr>
			{#each LOWER as box (box)}{@render row(box)}{/each}
			<tr class="sum">
				<th scope="row">{tr('Fünferpasch-Bonus', 'Five of a kind bonus')} <span class="hint">{tr('je weiterer +50', '+50 each further one')}</span></th>
				{#each players as p (p.seat)}<td class="num" class:turn={p.seat === turn}>{p.fiveKindBonus ? `+${p.fiveKindBonus}` : '–'}</td>{/each}
			</tr>
			<tr class="total">
				<th scope="row">{tr('Gesamt', 'Total')}</th>
				{#each players as p (p.seat)}<td class="num" class:turn={p.seat === turn}>{p.total}</td>{/each}
			</tr>
		</tbody>
	</table>
</div>

{#snippet row(box: Box)}
	<tr>
		<th scope="row">
			<span class="bname">{BOXES[box].name}</span>
			{#if BOXES[box].hint}<span class="hint">{BOXES[box].hint}</span>{/if}
		</th>
		{#each players as p (p.seat)}
			{@const filled = p.sheet[box]}
			{@const option = p.seat === turn && options ? options[box] : undefined}
			<td class="cell num" class:turn={p.seat === turn} class:flash={flash(p, box)}>
				{#if filled !== undefined}
					<span class:zero={filled === 0} aria-label={filled === 0 ? 'gestrichen' : undefined}>{filled}</span>
				{:else if option !== undefined && canScore && p.seat === you}
					<button
						type="button"
						class="pick"
						class:zero={option === 0}
						class:confirm={confirm === box}
						aria-label={`${BOXES[box].name}: ${
									option === 0
										? confirm === box
											? tr('wirklich streichen? Nochmal tippen', 'really cross out? Tap again')
											: tr('streichen', 'cross out')
										: tr(`${option} Punkte eintragen`, `score ${option} points`)
								}`}
						onclick={() => pick(box)}
					>
						{confirm === box ? tr('Sicher?', 'Sure?') : option}
					</button>
				{:else if option !== undefined}
					<span class="maybe" title={tr(`wäre ${option}`, `would be ${option}`)}>{option}</span>
				{/if}
			</td>
		{/each}
	</tr>
{/snippet}

<style>
	.wrap-sheet {
		overflow-x: auto;
		background: var(--white);
		box-shadow: var(--outline), var(--drop);
		margin: 4px 12px 12px 4px;
	}

	.sheet {
		width: 100%;
		border-collapse: collapse;
		table-layout: fixed;
	}

	.label-col {
		width: 44%;
	}

	th,
	td {
		padding: 3px 8px;
		border-top: 2px solid color-mix(in srgb, var(--ink) 10%, transparent);
		text-align: left;
	}

	thead th {
		border-top: 0;
		padding-block: 8px;
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		vertical-align: bottom;
	}

	tbody th {
		font-weight: 700;
		line-height: 1.15;
	}

	.hint {
		margin-left: 6px;
		font-size: 0.72rem;
		font-weight: 600;
		white-space: nowrap;
		opacity: 0.65;
	}

	@media (max-width: 560px) {
		.label-col {
			width: 38%;
		}

		.hint {
			display: none;
		}

		th,
		td {
			padding-inline: 5px;
		}
	}

	.player {
		text-align: center;
	}

	.who {
		display: flex;
		align-items: center;
		justify-content: center;
		gap: 5px;
		min-width: 0;
	}

	.pname {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.player.me .pname {
		text-decoration: underline 2px;
		text-underline-offset: 3px;
	}

	.player.out {
		opacity: 0.55;
	}

	.dot {
		flex: none;
		width: 8px;
		height: 8px;
		background: var(--ink-soft);
		opacity: 0.4;
	}

	.dot.on {
		background: var(--grass);
		opacity: 1;
	}

	.tag {
		display: inline-block;
		margin-top: 4px;
		padding: 2px 6px;
		background: var(--grass);
		color: var(--on-tone);
		font-size: 0.68rem;
	}

	.tag.you {
		background: var(--paper-2);
		color: var(--ink);
	}

	.tag.out-tag {
		background: var(--redstone);
	}

	/* the column of the player to move */
	.turn {
		background: color-mix(in srgb, var(--grass) 16%, transparent);
	}

	td {
		text-align: center;
		font-size: var(--pix-2);
		line-height: 1;
		height: 32px;
	}

	/* short desktop screens: the whole sheet still fits */
	@media (min-width: 900px) and (max-height: 820px) {
		td {
			height: 26px;
		}

		th,
		td {
			padding-block: 1px;
		}

		.pick {
			min-height: 24px;
			padding-block: 2px;
		}
	}

	.zero {
		opacity: 0.45;
	}

	.maybe {
		opacity: 0.4;
	}

	.pick {
		width: 100%;
		min-height: 28px;
		padding: 4px 2px;
		border: 0;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow:
			inset 0 0 0 2px color-mix(in srgb, var(--ink) 35%, transparent);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
		transition:
			translate var(--fast) var(--ease),
			background var(--fast) var(--ease);
	}

	.pick:not(.zero) {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.pick.confirm {
		background: var(--redstone);
		color: var(--on-tone);
		font-family: var(--font-body);
		font-size: 0.72rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	/* the play page pins the dice above the sheet on narrow screens: focus stays visible below them */
	@media (max-width: 899px) {
		.pick {
			scroll-margin-top: calc(var(--header-h) + 200px);
		}
	}

	.pick:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	@media (hover: hover) {
		.pick:hover {
			translate: 0 -2px;
		}
	}

	.sum th,
	.sum td {
		background: color-mix(in srgb, var(--ink) 5%, transparent);
		font-size: 0.85rem;
	}

	.sum td {
		font-size: var(--pix-2);
	}

	.sum td.turn {
		background: color-mix(in srgb, var(--grass) 20%, transparent);
	}

	.bonus .got {
		color: var(--on-tone);
		background: var(--grass);
	}

	.need {
		font-family: var(--font-body);
		font-size: 0.78rem;
		font-weight: 800;
		opacity: 0.7;
	}

	.total th,
	.total td {
		border-top: 4px solid var(--line);
		font-weight: 800;
		text-transform: uppercase;
	}

	.total td {
		font-size: var(--pix-3);
		line-height: 28px;
	}

	@media (max-width: 560px) {
		.total td {
			font-size: var(--pix-2);
			line-height: 1;
		}
	}

	.flash {
		animation: flash 1.4s var(--ease);
	}

	@keyframes flash {
		0%,
		40% {
			background: var(--gold);
			color: var(--on-tone);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.flash {
			animation: none;
			box-shadow: inset 0 0 0 3px var(--gold);
		}
	}
</style>
