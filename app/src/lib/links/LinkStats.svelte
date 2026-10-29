<script lang="ts">
	import { locale, tr } from '$lib/i18n';
	import { errorText } from '$lib/account.svelte';
	import { linkStats } from './api';
	import { dateText, dayText, fillDays, relative, type Link, type LinkStats } from './logic';

	/** Clicks per day as pixel bars, the referring domains, and what the numbers mean. */
	let { link }: { link: Link } = $props();

	const SPANS = [7, 30, 90];
	let span = $state(30);
	let stats = $state<LinkStats | null>(null);
	let error = $state('');
	let picked = $state<number | null>(null);

	$effect(() => {
		const days = span;
		error = '';
		linkStats(link.id, days)
			.then((res) => (stats = res))
			.catch((err) => (error = errorText(err)));
	});

	const days = $derived(stats ? fillDays(stats.since, stats.today, stats.days) : []);
	const max = $derived(Math.max(1, ...days.map((d) => d.clicks)));
	const total = $derived(days.reduce((sum, d) => sum + d.clicks, 0));
	const best = $derived(days.reduce((top, d, i) => (d.clicks > (days[top]?.clicks ?? 0) ? i : top), 0));
	const shown = $derived(picked !== null ? days[picked] : null);
	const refTotal = $derived(Math.max(1, ...(stats?.referrers.map((r) => r.clicks) ?? [])));
	const label = $derived(
		total
			? tr(
					`Aufrufe pro Tag, letzte ${span} Tage: ${total} insgesamt, am meisten am ${dayText(days[best].day)} (${days[best].clicks}).`,
					`Clicks per day, last ${span} days: ${total} in total, most on ${dayText(days[best].day)} (${days[best].clicks}).`
				)
			: tr(`Aufrufe pro Tag, letzte ${span} Tage: keine.`, `Clicks per day, last ${span} days: none.`)
	);
	const counted = (n: number) => `${n.toLocaleString(locale())} ${n === 1 ? tr('Aufruf', 'click') : tr('Aufrufe', 'clicks')}`;
</script>

<div class="stats" data-tone="diamond">
	<div class="figures">
		<p><span class="num big">{link.clicks.toLocaleString(locale())}</span><span class="lbl">{tr('Aufrufe gesamt', 'clicks in total')}</span></p>
		<p><span class="num big">{link.bots.toLocaleString(locale())}</span><span class="lbl">{tr('von Bots & Vorschauen', 'from bots & previews')}</span></p>
		<p>
			<span class="num big">{link.lastClickAt ? relative(link.lastClickAt) : '–'}</span>
			<span class="lbl" title={link.lastClickAt ? dateText(link.lastClickAt) : undefined}>{tr('letzter Aufruf', 'last click')}</span>
		</p>
	</div>

	<div class="head">
		<p class="readout" aria-live="polite">
			{#if shown}
				<strong>{dayText(shown.day)}</strong>: {counted(shown.clicks)}
			{:else}
				<strong>{tr(`Letzte ${span} Tage`, `Last ${span} days`)}</strong>: {counted(total)}
			{/if}
		</p>
		<div class="spans" role="group" aria-label={tr('Zeitraum', 'Period')}>
			{#each SPANS as s (s)}
				<button class="chip" class:on={span === s} aria-pressed={span === s} onclick={() => (span = s)}>{s} {tr('Tage', 'days')}</button>
			{/each}
		</div>
	</div>

	{#if error}
		<p class="error" role="alert">{error}</p>
	{:else if !stats}
		<div class="skeleton chart-skel"></div>
	{:else}
		<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
		<div class="chart" class:dense={span > 30} role="img" aria-label={label} onpointerleave={() => (picked = null)}>
			{#each days as d, i (d.day)}
				<!-- hover only adds the readout above; the table below has every day for keyboards and screen readers -->
				<!-- svelte-ignore a11y_no_static_element_interactions -->
				<span
					class="col"
					class:best={i === best && d.clicks > 0}
					class:picked={picked === i}
					title="{dayText(d.day)}: {counted(d.clicks)}"
					onpointerenter={() => (picked = i)}
				>
					<span class="bar" style:--h={d.clicks / max} class:zero={!d.clicks}></span>
				</span>
			{/each}
		</div>
		<div class="axis">
			<span>{dayText(days[0].day)}</span><span>{tr('heute', 'today')}</span>
		</div>

		<details class="table">
			<summary>{tr('Als Tabelle', 'As a table')}</summary>
			<table>
				<thead><tr><th>{tr('Tag', 'Day')}</th><th>{tr('Aufrufe', 'Clicks')}</th></tr></thead>
				<tbody>
					{#each days.toReversed() as d (d.day)}
						<tr><td>{dayText(d.day)}</td><td class="n">{d.clicks}</td></tr>
					{/each}
				</tbody>
			</table>
		</details>

		<h4 class="sub">{tr('Woher', 'From where')}</h4>
		{#if stats.referrers.length}
			<ul class="refs">
				{#each stats.referrers as r (r.host)}
					<li>
						<span class="host">{r.host || tr('direkt / unbekannt', 'direct / unknown')}</span>
						<span class="meter"><span style:--w={r.clicks / refTotal}></span></span>
						<span class="n">{r.clicks}</span>
					</li>
				{/each}
			</ul>
		{:else}
			<p class="muted fine">{tr('Noch keine Aufrufe.', 'No clicks yet.')}</p>
		{/if}
	{/if}

	<p class="muted fine note">
		{tr(
			'Gezählt werden Weiterleitungen, keine Personen: bekannte Bots und Link-Vorschauen (Discord, WhatsApp, …) zählen extra, wer denselben Link innerhalb von 30 Sekunden erneut öffnet, zählt einmal. Von der Herkunft bleibt nur die Domain, und nur, wenn der Browser sie mitschickt.',
			'Redirects are counted, not people: known bots and link previews (Discord, WhatsApp, …) count separately, and opening the same link again within 30 seconds counts once. Of the origin only the domain is kept, and only if the browser sends it.'
		)}
	</p>
</div>

<style>
	.stats {
		display: grid;
		gap: 14px;
		min-width: 0;
	}

	.figures {
		display: flex;
		flex-wrap: wrap;
		gap: 12px 28px;
	}

	.figures p {
		display: grid;
		gap: 4px;
		margin: 0;
	}

	.big {
		font-size: var(--pix-3);
		line-height: 28px;
	}

	.lbl {
		font-size: 0.8rem;
		font-weight: 700;
		text-transform: uppercase;
		color: var(--ink-soft);
	}

	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 8px 16px;
	}

	.readout {
		margin: 0;
		min-height: 1.5em;
	}

	.spans {
		display: flex;
		gap: 6px;
	}

	.spans .chip {
		border: 0;
		font: inherit;
		font-size: 0.85rem;
		font-weight: 700;
		cursor: pointer;
	}

	.spans .chip.on {
		background: var(--tone);
		color: var(--tone-fg);
	}

	.chart {
		display: flex;
		align-items: stretch;
		gap: 3px;
		height: 140px;
		padding: 8px 6px 0;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.chart.dense {
		gap: 1px;
	}

	.col {
		flex: 1;
		display: flex;
		align-items: flex-end;
		min-width: 0;
		cursor: default;
	}

	.bar {
		display: block;
		width: 100%;
		height: max(3px, calc(var(--h) * 100%));
		background: var(--tone);
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--tone) 60%, #000);
		transform-origin: bottom;
		animation: grow-up 500ms var(--ease) both;
	}

	.bar.zero {
		background: var(--line);
		opacity: 0.18;
		box-shadow: none;
	}

	.best .bar:not(.zero) {
		background: var(--gold);
	}

	.picked .bar:not(.zero) {
		box-shadow: 0 0 0 2px var(--line);
	}

	.picked .bar.zero {
		opacity: 0.5;
	}

	.axis {
		display: flex;
		justify-content: space-between;
		margin-top: -8px;
		font-size: 0.8rem;
		font-weight: 700;
		color: var(--ink-soft);
	}

	.table summary {
		cursor: pointer;
		font-weight: 700;
		font-size: 0.9rem;
	}

	table {
		margin-top: 8px;
		border-collapse: collapse;
		font-size: 0.9rem;
	}

	th,
	td {
		padding: 3px 16px 3px 0;
		text-align: left;
		border-bottom: 1px solid color-mix(in srgb, var(--line) 15%, transparent);
	}

	.n {
		font-variant-numeric: tabular-nums;
		text-align: right;
	}

	.sub {
		margin: 4px 0 0;
		font-family: var(--font-body);
		font-size: 0.8rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.refs {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.refs li {
		display: grid;
		grid-template-columns: minmax(0, 12rem) minmax(0, 1fr) 3.5rem;
		align-items: center;
		gap: 10px;
		font-size: 0.9rem;
	}

	.host {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-weight: 650;
	}

	.meter {
		height: 10px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.meter span {
		display: block;
		height: 100%;
		width: calc(var(--w) * 100%);
		background: var(--tone);
	}

	.fine {
		margin: 0;
		font-size: 0.85rem;
	}

	.note {
		max-width: 70ch;
	}

	.chart-skel {
		height: 140px;
	}

	.error {
		margin: 0;
		padding: 10px 12px;
		font-weight: 700;
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		box-shadow: inset 4px 0 0 var(--redstone);
	}

	@media (max-width: 560px) {
		.refs li {
			grid-template-columns: minmax(0, 1fr) 4rem 3rem;
		}
	}

	@keyframes grow-up {
		from {
			transform: scaleY(0);
		}
	}
</style>
