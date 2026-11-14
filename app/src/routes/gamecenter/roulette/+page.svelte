<script lang="ts">
	import { goto } from '$app/navigation';
	import { account, api, errorText } from '$lib/account.svelte';
	import { useFooter } from '$lib/footer.svelte';
	import { tableHref } from '$lib/gamecenter/roulette/connection.svelte';
	import { colorOf } from '$lib/gamecenter/roulette/spots';
	import { coins } from '$lib/gamecenter/texts';
	import type { RlMe, RlPublicTable, RlRules } from '$lib/gamecenter/types';
	import Switch from '$lib/games/Switch.svelte';
	import { locale, tr } from '$lib/i18n';
	import BandDeco from '$lib/minecraft/BandDeco.svelte';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { reveal } from '$lib/minecraft/reveal';

	/**
	 * Pixel-Roulette: open a table (alone against the bank, or with whoever joins), join one by
	 * code or from the list, and the rules for someone who never played (rouletteroutes.py).
	 */
	let rules = $state<RlRules | null>(null);
	let overview = $state<RlMe | null>(null);
	let tables = $state<RlPublicTable[] | null>(null);
	let listed = $state(false);
	let code = $state('');
	let busy = $state(false);
	let error = $state<string | null>(null);

	const mine = $derived(overview?.me ?? null);

	$effect(() => {
		api<{ table: RlRules }>('roulette/table')
			.then((res) => (rules = res.table))
			.catch(() => {});
	});

	$effect(() => {
		void account.user;
		if (!account.ready) return;
		api<RlMe>('roulette/me')
			.then((res) => (overview = res))
			.catch(() => {});
	});

	// open tables, every few seconds while the tab is visible
	$effect(() => {
		let timer: ReturnType<typeof setTimeout>;
		let stopped = false;
		async function poll() {
			if (document.visibilityState === 'visible') {
				try {
					tables = (await api<{ tables: RlPublicTable[] }>('roulette/tables')).tables;
				} catch {
					tables ??= [];
				}
			}
			if (!stopped) timer = setTimeout(poll, 5000);
		}
		poll();
		return () => {
			stopped = true;
			clearTimeout(timer);
		};
	});

	async function openTable(event: SubmitEvent) {
		event.preventDefault();
		busy = true;
		error = null;
		try {
			const res = await api<{ id: string }>('roulette/tables', { public: listed });
			await goto(tableHref(res.id));
		} catch (err) {
			error = errorText(err);
		} finally {
			busy = false;
		}
	}

	function joinCode(event: SubmitEvent) {
		event.preventDefault();
		const value = code.trim().toUpperCase();
		if (value) goto(tableHref(value));
	}

	const pct = (x: number) => `${(x * 100).toLocaleString(locale(), { maximumFractionDigits: 1 })} %`;
	const signed = (n: number) => (n > 0 ? `+${coins(n)}` : n < 0 ? `−${coins(-n)}` : '±0');

	/** the bets, for someone who never played */
	const BETS: { name: () => string; covers: () => string; pays: string; example: string }[] = [
		{ name: () => tr('Eine Zahl', 'A number'), covers: () => tr('genau diese Zahl, auch die 0', 'exactly that number, the 0 too'), pays: '35:1', example: '+350' },
		{ name: () => tr('Rot oder Schwarz', 'Red or black'), covers: () => tr('18 Zahlen einer Farbe', '18 numbers of one colour'), pays: '1:1', example: '+10' },
		{ name: () => tr('Gerade oder Ungerade', 'Even or odd'), covers: () => tr('18 Zahlen', '18 numbers'), pays: '1:1', example: '+10' },
		{ name: () => tr('1–18 oder 19–36', '1–18 or 19–36'), covers: () => tr('die untere oder obere Hälfte', 'the lower or upper half'), pays: '1:1', example: '+10' },
		{ name: () => tr('Dutzend', 'Dozen'), covers: () => tr('1–12, 13–24 oder 25–36', '1–12, 13–24 or 25–36'), pays: '2:1', example: '+20' },
		{ name: () => tr('Kolonne (2:1)', 'Column (2:1)'), covers: () => tr('eine der drei Zahlenreihen', 'one of the three rows of numbers'), pays: '2:1', example: '+20' }
	];

	useFooter(() => ({
		links: [
			{ href: '#tische', label: tr('Tische', 'Tables') },
			{ href: '#regeln', label: tr('So geht’s', 'How to play') },
			{ href: '/gamecenter/blackjack/', label: 'Pixel-Jack' },
			{ href: '/gamecenter/', label: 'Gamecenter' }
		]
	}));
</script>

<svelte:head>
	<title>Pixel-Roulette · Gamecenter · mrxmrq</title>
	<meta
		name="description"
		content={tr(
			'Pixel-Roulette im Gamecenter: Tisch eröffnen und allein gegen die Bank spielen, oder Freunde einladen und gemeinsam auf dieselbe Kugel setzen. Nur Spielgeld.',
			'Pixel-Roulette in the Gamecenter: open a table and play alone against the bank, or invite friends and bet on the same ball together. Play money only.'
		)}
	/>
</svelte:head>

<section id="tische" class="band stage" data-tone="sky" aria-labelledby="rl-title">
	<BandDeco seed={46} count={4} />
	<div class="wrap">
		<header class="stage-head">
			<div>
				<a class="crumb" href="/gamecenter/">← Gamecenter</a>
				<h1 id="rl-title" class="h-band">Pixel-Roulette</h1>
			</div>
			<p class="lead">{tr('Allein gegen die Bank oder mit Freunden an einem Tisch: alle setzen auf dieselbe Kugel.', 'Alone against the bank or with friends at one table: everyone bets on the same ball.')}</p>
		</header>

		<div class="grid-2">
			<div class="col">
				{#if mine?.table}
					<div class="box running" data-tone="gold">
						<p><strong>{tr('Du sitzt an einem Tisch.', 'You are sitting at a table.')}</strong></p>
						<a class="btn small" data-tone="grass" href={tableHref(mine.table)}>{tr('Zurück an den Tisch', 'Back to the table')}</a>
					</div>
				{/if}

				<section class="box mode" aria-labelledby="open-h">
					<h2 id="open-h" class="mode-h"><PixelIcon name="roulette" size={24} />{tr('Tisch eröffnen', 'Open a table')}</h2>
					<p class="soft-p">{tr('Allein spielst du gegen die Bank, die Kugel rollt, wann du willst. Kommen andere dazu, setzt ihr gemeinsam auf dieselbe Kugel.', 'Alone you play against the bank and the ball rolls when you like. When others join, you all bet on the same ball.')}</p>
					{#if account.user}
						<form class="form" onsubmit={openTable}>
							<Switch
								bind:checked={listed}
								label={tr('In der Liste offener Tische zeigen', 'Show in the list of open tables')}
								hint={tr('Dann kann sich jeder dazusetzen. Sonst nur mit Code oder Link.', 'Then anyone can sit down. Otherwise only with the code or link.')}
								on={tr('Sichtbar', 'Visible')}
								off={tr('Privat', 'Private')}
							/>
							<button class="btn" data-tone="gold" disabled={busy}>{tr('Tisch eröffnen', 'Open table')}</button>
							{#if error}<p class="error" role="alert">{error}</p>{/if}
						</form>
					{:else if account.ready}
						<a class="btn" data-tone="gold" href="/account/">{tr('Anmelden zum Spielen', 'Sign in to play')}</a>
					{/if}
				</section>

				<section class="box mode" aria-labelledby="code-h">
					<h2 id="code-h" class="mode-h"><PixelIcon name="link" size={24} />{tr('Mit Code dazusetzen', 'Join with a code')}</h2>
					<form class="code-form" onsubmit={joinCode}>
						<input class="input" bind:value={code} maxlength="6" placeholder="ABC234" aria-label={tr('Code des Tisches', 'The table’s code')} autocomplete="off" />
						<button class="btn" disabled={!code.trim() || !account.user}>{tr('Hinsetzen', 'Sit down')}</button>
					</form>
				</section>
			</div>

			<div class="col">
				<section class="box mode" aria-labelledby="list-h">
					<h2 id="list-h" class="mode-h"><PixelIcon name="controller" size={24} />{tr('Offene Tische', 'Open tables')}</h2>
					{#if tables === null}
						<p class="soft-p">…</p>
					{:else if !tables.length}
						<p class="soft-p">{tr('Gerade ist kein Tisch offen. Eröffne einen und schalte „Sichtbar“ an.', 'No table is open right now. Open one and switch on “Visible”.')}</p>
					{:else}
						<ul class="tables">
							{#each tables as t (t.id)}
								<li>
									<span class="t-host"><strong>{t.host}</strong><span class="soft-s">{t.count}/{t.max} {tr('Plätze', 'seats')}</span></span>
									<span class="t-hist">
										{#each t.history as n, i (i)}<span class="hist" data-color={colorOf(n)}>{n}</span>{/each}
									</span>
									{#if t.status === 'full'}
										<span class="soft-s">{tr('voll', 'full')}</span>
									{:else}
										<a class="btn small" href={tableHref(t.id)}>{tr('Hinsetzen', 'Sit down')}</a>
									{/if}
								</li>
							{/each}
						</ul>
					{/if}
				</section>

				{#if mine}
					<section class="box mode" aria-labelledby="me-h">
						<h2 id="me-h" class="mode-h"><PixelIcon name="star" size={24} />{tr('Deine Zahlen', 'Your figures')}</h2>
						<dl class="figures">
							<div><dt>{tr('Runden', 'Rounds')}</dt><dd class="num">{coins(mine.rounds)}</dd></div>
							<div><dt>{tr('Gewinn insgesamt', 'Total profit')}</dt><dd class="num">{signed(mine.net)}</dd></div>
							<div><dt>{tr('Bester Wurf', 'Best spin')}</dt><dd class="num">{signed(mine.best)}</dd></div>
							<div><dt>{tr('Volltreffer', 'Single numbers hit')}</dt><dd class="num">{coins(mine.straight)}</dd></div>
						</dl>
					</section>
				{/if}
			</div>
		</div>
	</div>
</section>

<section id="regeln" class="band teeth" data-band="night" aria-labelledby="rules-h">
	<BandDeco stars seed={47} count={5} />
	<div class="wrap info">
		<div class="band-head" use:reveal>
			<div>
				<h2 id="rules-h" class="h-band">{tr('So geht Roulette', 'How roulette works')}</h2>
				<p class="soft">{tr('Noch nie gespielt? Eine Kugel, 37 Zahlen, und du sagst vorher, wo sie landet.', 'Never played? One ball, 37 numbers, and you say beforehand where it lands.')}</p>
			</div>
		</div>

		<div class="rules-grid">
			<section class="box flat part" aria-labelledby="r1" use:reveal>
				<h3 id="r1" class="part-h"><span class="no">1</span>{tr('Ziel des Spiels', 'The goal')}</h3>
				<ul class="dots">
					<li>{tr('Der Kessel hat die Zahlen 0 bis 36. Die 0 ist grün, die anderen rot oder schwarz.', 'The wheel has the numbers 0 to 36. The 0 is green, the others red or black.')}</li>
					<li>{tr('Du legst Chips auf Felder: eine einzelne Zahl oder eine Gruppe von Zahlen.', 'You put chips on spots: a single number or a group of numbers.')}</li>
					<li>{tr('Landet die Kugel auf einer deiner Zahlen, gewinnst du. Je weniger Zahlen ein Feld abdeckt, desto mehr zahlt es.', 'If the ball lands on one of your numbers, you win. The fewer numbers a spot covers, the more it pays.')}</li>
				</ul>
			</section>

			<section class="box flat part" aria-labelledby="r2" use:reveal>
				<h3 id="r2" class="part-h"><span class="no">2</span>{tr('Spielablauf', 'How a round goes')}</h3>
				<ol class="steps">
					<li>{tr('Wähl unten am Tisch einen Chip und klick auf die Felder. Ein Rechtsklick nimmt einen Chip zurück.', 'Pick a chip at the bottom of the table and click the spots. A right click takes a chip back.')}</li>
					<li>{tr('Allein: „Drehen“ – die Kugel rollt sofort. Mit anderen: Sobald der erste Chip liegt, läuft ein Countdown; drücken alle „Fertig“, rollt sie früher.', 'Alone: “Spin” and the ball rolls at once. With others: once the first chip lies a countdown runs; if everyone presses “Ready”, it rolls earlier.')}</li>
					<li>{tr('„Nichts geht mehr“: Die Kugel läuft aus und fällt in eine Tasche. Gewinne werden sofort gutgeschrieben.', '“No more bets”: the ball runs out and drops into a pocket. Wins are paid at once.')}</li>
					<li>{tr('Danach beginnt die nächste Runde. „Wiederholen“ legt deine Chips der letzten Runde noch einmal.', 'Then the next round begins. “Repeat” lays your chips of the last round again.')}</li>
				</ol>
			</section>

			<section class="box flat part wide" aria-labelledby="r3" use:reveal>
				<h3 id="r3" class="part-h"><span class="no">3</span>{tr('Deine Wetten', 'Your bets')}</h3>
				<div class="bets-table" role="table" aria-label={tr('Wetten und Auszahlungen', 'Bets and payouts')}>
					<div class="row head" role="row">
						<span role="columnheader">{tr('Feld', 'Spot')}</span>
						<span role="columnheader">{tr('Gewinnt bei', 'Wins on')}</span>
						<span role="columnheader">{tr('Zahlt', 'Pays')}</span>
						<span role="columnheader">{tr('Bei 10 Einsatz', 'Bet 10')}</span>
					</div>
					{#each BETS as b (b.pays + b.example + b.name())}
						<div class="row" role="row">
							<span role="cell"><strong>{b.name()}</strong></span>
							<span role="cell">{b.covers()}</span>
							<span role="cell" class="pays num">{b.pays}</span>
							<span role="cell" class="ex">{b.example}</span>
						</div>
					{/each}
				</div>
				<p class="fine">{tr('Fällt die 0, verlieren alle Wetten auf Farben, Gerade/Ungerade, Hälften, Dutzende und Kolonnen. Nur wer auf die 0 selbst gesetzt hat, gewinnt.', 'If the 0 comes, every bet on colours, even/odd, halves, dozens and columns loses. Only a chip on the 0 itself wins.')}</p>
			</section>

			<section class="box flat part" aria-labelledby="r4" use:reveal>
				<h3 id="r4" class="part-h"><span class="no">4</span>{tr('Mit anderen am Tisch', 'With others at the table')}</h3>
				<ul class="dots">
					<li>{tr('Bis zu 6 Spieler setzen auf dieselbe Kugel. Jeder spielt gegen die Bank, niemand verliert Coins an die anderen.', 'Up to 6 players bet on the same ball. Everyone plays against the bank, nobody loses coins to the others.')}</li>
					<li>{tr('Die Tischwertung zählt, was jeder seit dem Hinsetzen gewonnen oder verloren hat: wer liegt vorn?', 'The table standing counts what each player won or lost since sitting down: who is ahead?')}</li>
					<li>{tr('Die Chips der anderen siehst du als kleine farbige Marken auf den Feldern.', 'You see the others’ chips as small coloured marks on the spots.')}</li>
				</ul>
			</section>

			<section class="box flat part" aria-labelledby="r5" use:reveal>
				<h3 id="r5" class="part-h"><span class="no">5</span>{tr('Der Tisch', 'The table')}</h3>
				<dl class="facts">
					<div><dt>{tr('Kessel', 'Wheel')}</dt><dd>{tr('europäisch, eine 0', 'European, one 0')}</dd></div>
					<div><dt>{tr('Einsatz pro Runde', 'Bet per round')}</dt><dd>{rules ? tr(`bis ${coins(rules.max)} Coins`, `up to ${coins(rules.max)} coins`) : '…'}</dd></div>
					<div><dt>{tr('Chips', 'Chips')}</dt><dd>{rules ? rules.chips.map(coins).join(' · ') : '…'}</dd></div>
					<div><dt>{tr('Hausvorteil', 'House edge')}</dt><dd>{rules ? pct(rules.edge) : '…'}</dd></div>
				</dl>
				<p class="fine">{tr('Coins sind reines Spielgeld: Man kann sie weder kaufen noch auszahlen.', 'Coins are play money only: they can’t be bought or cashed out.')}</p>
			</section>
		</div>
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
		gap: 8px 32px;
		margin-bottom: 18px;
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

	.lead {
		max-width: 46ch;
		margin: 0;
		font-weight: 700;
	}

	.grid-2 {
		position: relative;
		z-index: 1;
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 20px;
		align-items: start;
	}

	@media (max-width: 860px) {
		.grid-2 {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.col {
		display: grid;
		gap: 20px;
	}

	.mode {
		display: grid;
		gap: 12px;
	}

	.mode-h {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 18px;
		text-transform: uppercase;
	}

	.soft-p {
		margin: 0;
		color: var(--ink-soft);
	}

	.form {
		display: grid;
		justify-items: start;
		gap: 12px;
	}

	.form .btn,
	.code-form .btn {
		margin-block: 0;
	}

	.error {
		margin: 0;
		font-weight: 800;
	}

	.code-form {
		display: flex;
		flex-wrap: wrap;
		gap: 10px;
	}

	.code-form .input {
		width: 160px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		text-transform: uppercase;
	}

	.running {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: space-between;
		gap: 10px;
	}

	.running p {
		margin: 0;
	}

	.tables {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.tables li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto auto;
		align-items: center;
		gap: 12px;
		padding: 6px 8px;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.tables .btn {
		margin-block: 0;
	}

	.t-host {
		display: grid;
		min-width: 0;
	}

	.soft-s {
		color: var(--ink-soft);
		font-size: 0.8rem;
		font-weight: 700;
	}

	.t-hist {
		display: flex;
		gap: 2px;
	}

	.hist {
		display: grid;
		place-items: center;
		min-width: 24px;
		height: 22px;
		background: #1d1a17;
		color: #fff6e0;
		font-size: 0.75rem;
		font-weight: 800;
	}

	.hist[data-color='red'] {
		background: #c92f27;
	}

	.hist[data-color='green'] {
		background: #17803d;
	}

	.figures,
	.facts {
		display: grid;
		margin: 0;
	}

	.figures div,
	.facts div {
		display: flex;
		justify-content: space-between;
		gap: 16px;
		padding: 7px 0;
		border-bottom: 2px solid color-mix(in srgb, var(--ink) 12%, transparent);
	}

	.figures dd,
	.facts dd {
		margin: 0;
		font-weight: 800;
		text-align: right;
	}

	.info {
		max-width: calc(1060px + 2 * var(--gutter));
	}

	.rules-grid {
		position: relative;
		z-index: 1;
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 20px;
		align-items: start;
	}

	.wide {
		grid-column: 1 / -1;
	}

	@media (max-width: 860px) {
		.rules-grid {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	.part {
		display: grid;
		gap: 12px;
	}

	.part-h {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400;
		line-height: 18px;
		text-transform: uppercase;
	}

	.no {
		display: grid;
		place-items: center;
		width: 30px;
		height: 30px;
		background: var(--sky);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.dots,
	.steps {
		display: grid;
		gap: 8px;
		margin: 0;
		padding-left: 22px;
	}

	.steps li::marker {
		font-weight: 800;
	}

	.bets-table {
		display: grid;
		gap: 4px;
	}

	.row {
		display: grid;
		grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.6fr) 64px 96px;
		align-items: center;
		gap: 12px;
		padding: 6px 8px;
		background: var(--paper-2);
	}

	.row.head {
		background: none;
		color: var(--ink-soft);
		font-size: 0.78rem;
		font-weight: 800;
		text-transform: uppercase;
		letter-spacing: 0.04em;
	}

	.pays {
		text-align: center;
	}

	.ex {
		font-weight: 800;
		text-align: right;
	}

	@media (max-width: 560px) {
		.row {
			grid-template-columns: minmax(0, 1fr) 56px 64px;
		}

		.row > :nth-child(2) {
			display: none;
		}
	}

	.fine {
		margin: 0;
		color: var(--ink-soft);
		font-size: 0.85rem;
	}
</style>
