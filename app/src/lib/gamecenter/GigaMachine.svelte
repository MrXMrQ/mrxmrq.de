<script lang="ts">
	import { untrack } from 'svelte';
	import { account, api, errorText } from '$lib/account.svelte';
	import { locale, tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { Beeper, unlockAudio } from '$lib/games/beep';
	import MediaToggle from '$lib/games/MediaToggle.svelte';
	import { gc, holdNews, setBalance } from './store.svelte';
	import { ago, coins, coinsShort } from './texts';
	import type { GigaAnswer, GigaRound, GigaSpin, GigaTable, GigaWin } from './types';

	/**
	 * The Giga-Slots: a 10 × 10 grid. The server draws and pays the whole spin at once (giga.py),
	 * with its tumble and free spins; this only plays it back: columns drop in, clusters light up
	 * with their patterns, pop, the rest falls, orbs multiply, big wins and big losses get a show.
	 * Space or a click on the grid fast-forwards; nothing here changes what was won.
	 */
	let { table, spins = $bindable([]) }: { table: GigaTable; spins?: GigaSpin[] } = $props();

	const N = 100;
	const COLS = 10;
	const HISTORY = 10;

	const TONES: Record<string, string> = {
		heart: 'redstone',
		bell: 'lava',
		star: 'sky',
		emerald: 'emerald',
		diamond: 'diamond',
		totem: 'grass',
		crown: 'gold',
		skull: 'dirt',
		orb: 'pink'
	};
	const NAMES: Record<string, () => string> = {
		heart: () => tr('Herz', 'Heart'),
		bell: () => tr('Glocke', 'Bell'),
		star: () => tr('Stern', 'Star'),
		emerald: () => tr('Smaragd', 'Emerald'),
		diamond: () => tr('Diamant', 'Diamond'),
		totem: () => tr('Joker', 'Joker'),
		crown: () => tr('Krone', 'Crown'),
		skull: () => tr('Schädel', 'Skull'),
		orb: () => 'Orb'
	};
	// line and block: patterns of the first version, still in older spins of the list
	const PATTERN_NAMES: Record<string, () => string> = {
		cross: () => tr('Kreuz', 'Cross'),
		star: () => tr('Stern', 'Star'),
		fullline: () => tr('Volle Linie', 'Full line'),
		line: () => tr('Linie', 'Line'),
		block: () => 'Block'
	};
	const PATTERN_TONES: Record<string, string> = { cross: 'sky', star: 'gold', fullline: 'amethyst', line: 'sky', block: 'gold' };

	const reduced = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches;
	const kind = (s: string) => (s.startsWith('orb:') ? 'orb' : s);
	const orbValue = (s: string) => Number(s.slice(4));

	// ---------- the grid on screen ----------
	interface Cell {
		key: string;
		sym: string;
		/** rows it falls from (0: stays) */
		from: number;
		/** ms before it starts falling */
		delay: number;
	}

	let gen = 0;
	function cellsOf(grid: string[], from: (i: number) => number = () => 0, delay: (i: number) => number = () => 0): Cell[] {
		gen++;
		return grid.map((sym, i) => ({ key: `${gen}:${i}`, sym, from: from(i), delay: delay(i) }));
	}

	/** a first grid before any spin: always the same mix (a small fixed random sequence) */
	function idleGrid(): string[] {
		const pool = ['skull', 'skull', 'skull', 'heart', 'bell', 'star', 'emerald', 'diamond', 'skull', 'heart', 'bell', 'star', 'totem', 'crown'];
		let x = 12345;
		return Array.from({ length: N }, () => {
			x = (x * 1103515245 + 12345) % 2147483648;
			return pool[Math.floor(x / 65536) % pool.length];
		});
	}

	let cells = $state<Cell[]>(cellsOf(idleGrid()));
	// while the reels turn: one strip of symbols per column (the new ones on top) and whether it moves
	let reels = $state<string[][] | null>(null);
	let reelsMoving = $state(false);
	let reelMs = $state<number[]>([]);
	// the winning lines drawn over the grid
	let lines = $state<{ id: number; from: number; to: number; tone: string }[]>([]);
	let winCells = $state(new Set<number>());
	let winTone = $state<Record<number, string>>({});
	let patCells = $state(new Set<number>());
	let popping = $state(false);
	let hotOrbs = $state(new Set<number>());
	let hotCrowns = $state(false);
	let dimmed = $state(false);
	let grey = $state(false);
	let shake = $state<'' | 'soft' | 'hard'>('');
	let floats = $state<{ id: number; x: number; y: number; text: string; tone: string }[]>([]);
	let banner = $state<{ id: number; text: string; tone: string } | null>(null);
	let multiBadge = $state<number | null>(null);

	// ---------- figures on the display ----------
	let shown = $state(0); // coins won in this spin so far
	let freeHud = $state<{ at: number; count: number; multi: number } | null>(null);
	let overlay = $state<{ kind: string; title: string; sub?: string; amount?: number; tone: string } | null>(null);
	let overlayAmount = $state(0);
	let result = $state<{ tone: string | null; big: string; small: string } | null>(null);
	let problem = $state<string | null>(null);

	// ---------- state of play ----------
	let bet = $state(untrack(() => table.bets[2] ?? table.bets[0]));
	let busy = $state(false);
	// the balance on the display stays at "minus the bet" while a spin plays, even when the
	// header's polling already knows the result
	let frozen = $state(0);
	const balanceView = $derived(busy ? frozen : gc.balance);
	let fast = $state(false); // fast-forward of the current spin
	let turbo = $state(false);
	let alive = true;
	$effect(() => () => {
		alive = false;
		autoLeft = 0;
		holdNews(false);
	});

	const speed = () => (reduced ? 0 : fast ? 0.12 : turbo ? 0.45 : 1);
	const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
	const wait = (ms: number) => {
		const k = speed();
		return k ? sleep(ms * k) : Promise.resolve();
	};

	function tweenTo(set: (n: number) => void, from: number, to: number, ms: number, ticks = false): Promise<void> {
		const dur = ms * speed();
		// coins counting up: a quick run of little blips
		if (ticks && to > from && !fast && dur > 150) {
			const n = Math.min(14, Math.floor(dur / 60));
			for (let i = 0; i < n; i++) beeper.tone(1400 + i * 45, 0.025, (i * dur) / n / 1000, 'square', 0.022);
		}
		if (dur < 20 || typeof requestAnimationFrame === 'undefined') {
			set(to);
			return Promise.resolve();
		}
		return new Promise((done) => {
			const start = performance.now();
			const step = (t: number) => {
				// fast-forward cuts it short
				const k = fast ? 1 : Math.min(1, (t - start) / dur);
				set(Math.round(from + (to - from) * (1 - (1 - k) ** 3)));
				if (k < 1 && alive) requestAnimationFrame(step);
				else {
					set(to);
					done();
				}
			};
			requestAnimationFrame(step);
		});
	}

	// ---------- sounds (games/beep.ts), muting remembered as giga:muted ----------
	const beeper = new Beeper('giga:muted');
	let soundOn = $state(!beeper.muted);
	function toggleSound() {
		beeper.setMuted(soundOn);
		soundOn = !beeper.muted;
		if (soundOn) {
			unlockAudio();
			beeper.tone(880, 0.08);
		}
	}
	const notes = (list: number[], step: number, len = 0.12, type: OscillatorType = 'square', vol = 0.05) => {
		if (fast) return;
		list.forEach((f, i) => beeper.tone(f, len, i * step, type, vol));
	};
	const RANK: Record<string, number> = { heart: 0, bell: 1, star: 2, emerald: 3, diamond: 4 };

	// ---------- the phases of a round ----------

	// ---------- the reels ----------
	const REEL_MS = (c: number) => 650 + c * 150; // reel c stops after this long
	const FILL = 12; // symbols that pass before the result

	const randomSymbol = () => {
		const pool = ['skull', 'skull', 'skull', 'heart', 'heart', 'bell', 'bell', 'star', 'emerald', 'diamond', 'totem', 'crown'];
		return pool[Math.floor(Math.random() * pool.length)];
	};
	const column = (grid: string[], c: number) => Array.from({ length: COLS }, (_, r) => grid[r * COLS + c]);

	/** All ten reels spin and stop one after the other, left to right, on the new grid. */
	async function spinReels(grid: string[]) {
		if (reduced) {
			cells = cellsOf(grid);
			return;
		}
		const k = speed();
		const old = cells.map((c) => c.sym);
		// the new symbols on top, filler in between, the old ones at the bottom: moving the strip
		// down rolls the old ones out and the new ones in, like a real reel
		reels = Array.from({ length: COLS }, (_, c) => [...column(grid, c), ...Array.from({ length: FILL + c * 2 }, randomSymbol), ...column(old, c)]);
		reelMs = Array.from({ length: COLS }, (_, c) => REEL_MS(c) * k);
		reelsMoving = false;
		await sleep(30);
		reelsMoving = true;
		if (!fast) {
			beeper.tone(220, 0.06, 0, 'square', 0.05);
			beeper.tone(1320, 0.05, 0.05, 'square', 0.04);
			const end = (REEL_MS(COLS - 1) * k) / 1000;
			for (let t = 0.1, gap = 0.045; t < end - 0.04; t += gap, gap *= 1.02) {
				const left = Array.from({ length: COLS }, (_, c) => c).filter((c) => (REEL_MS(c) * k) / 1000 > t).length;
				if (left) beeper.tone(260 + left * 45, 0.018, t, 'square', 0.02);
			}
			for (let c = 0; c < COLS; c++) {
				const at = (REEL_MS(c) * k) / 1000;
				beeper.tone(130 + c * 14, 0.1, at, 'square', 0.06);
				// a crown on this reel: a bright ding, more of them, higher (the free spins come closer)
				const crownsSoFar = grid.filter((sym, i) => sym === 'crown' && i % COLS <= c).length;
				if (column(grid, c).includes('crown')) beeper.tone(880 + crownsSoFar * 180, 0.16, at + 0.02, 'triangle', 0.06);
			}
		}
		await wait(REEL_MS(COLS - 1) + 160);
		cells = cellsOf(grid);
		reels = null;
		reelsMoving = false;
	}

	/** the grid point (0–100) in the middle of a cell */
	const point = (i: number) => ({ x: ((i % COLS) + 0.5) * 10, y: (Math.floor(i / COLS) + 0.5) * 10 });

	function centre(list: number[]) {
		const x = list.reduce((s, i) => s + (i % COLS), 0) / list.length;
		const y = list.reduce((s, i) => s + Math.floor(i / COLS), 0) / list.length;
		return { x: (x + 0.5) * 10, y: (y + 0.5) * 10 };
	}

	let floatId = 0;
	// a major scale to climb with every winning line of a step
	const SCALE = [523, 587, 659, 698, 784, 880, 988, 1047, 1175, 1319, 1397, 1568, 1760, 1976, 2093];

	async function showWins(wins: GigaWin[], step: number) {
		const tones: Record<number, string> = {};
		const pats = new Set<number>();
		winCells = new Set();
		lines = [];
		floats = [];
		dimmed = true;
		// one line after the other: drawn, lit, its amount, a jingle a step higher each time
		const order = [...wins].sort((a, b) => a.coins - b.coins);
		const gap = order.length > 6 ? 140 : 260;
		for (const [n, w] of order.entries()) {
			const tone = TONES[w.symbol];
			for (const i of w.cells) tones[i] = tone;
			winTone = { ...tones };
			winCells = new Set([...winCells, ...w.cells]);
			lines = [...lines, { id: ++floatId, from: w.cells[0], to: w.cells[w.cells.length - 1], tone }];
			floats = [...floats, { id: ++floatId, ...centre(w.cells), text: `+${coins(w.coins)}`, tone }];
			const f = SCALE[Math.min(SCALE.length - 1, n + step * 2)];
			notes([f, f * 1.25, f * 1.5], 0.05, 0.12, 'triangle', 0.06);
			if (!fast) beeper.tone(f * 2, 0.08, 0.13, 'square', 0.025);
			await wait(gap);
		}
		for (const w of wins) for (const p of w.patterns) p.cells.forEach((i) => pats.add(i));
		patCells = pats;
		// the rarest pattern of the step gets a banner
		const found = wins.flatMap((w) => w.patterns.map((p) => p.id));
		const top = (['fullline', 'star', 'cross'] as const).find((id) => found.includes(id));
		if (top) {
			banner = { id: ++floatId, text: `${PATTERN_NAMES[top]()} ×${table.patterns[top]}`, tone: PATTERN_TONES[top] };
			notes(top === 'fullline' ? [784, 988, 1175, 1568, 1976, 2349] : top === 'star' ? [659, 880, 1047, 1319] : [659, 880, 1047], 0.08, 0.14, 'square', 0.05);
		}
		await wait(top ? 950 : 520);
	}

	async function popWins() {
		popping = true;
		if (!fast) {
			beeper.tone(990, 0.05, 0, 'square', 0.04);
			beeper.tone(660, 0.06, 0.05, 'square', 0.035);
		}
		await wait(260);
		popping = false;
		winCells = new Set();
		patCells = new Set();
		lines = [];
		dimmed = false;
		banner = null;
	}

	/** what is left falls down, new cells fill the top */
	async function tumbleTo(gone: Set<number>, next: string[]) {
		const from = new Array<number>(N).fill(0);
		for (let c = 0; c < COLS; c++) {
			const kept: number[] = [];
			for (let r = 0; r < COLS; r++) if (!gone.has(r * COLS + c)) kept.push(r);
			const fresh = COLS - kept.length;
			for (let r = 0; r < fresh; r++) from[r * COLS + c] = fresh;
			kept.forEach((r0, j) => (from[(fresh + j) * COLS + c] = fresh + j - r0));
		}
		const k = speed();
		cells = cellsOf(
			next,
			(i) => from[i],
			(i) => (i % COLS) * 18 * k
		);
		if (!fast) beeper.tone(170, 0.06, 0.25 * k, 'square', 0.04);
		await wait(COLS * 18 + 380);
	}

	/** the orbs light up one after the other and multiply the round's win */
	async function orbPhase(round: GigaRound, multi: number, label: string) {
		const list = round.orbs;
		multiBadge = 0;
		let sum = 0;
		for (const [n, o] of list.entries()) {
			hotOrbs = new Set([...hotOrbs, o.cell]);
			sum += o.value;
			multiBadge = sum;
			if (!fast) beeper.tone(660 + n * 120, 0.09, 0, 'square', 0.05);
			await wait(320);
		}
		multiBadge = multi;
		banner = { id: ++floatId, text: label, tone: 'pink' };
		notes([784, 1047, 1319, 1568], 0.07, 0.16);
		await wait(700);
	}

	function clearOrbs() {
		hotOrbs = new Set();
		multiBadge = null;
		banner = null;
	}

	/** One round (the base spin or a free spin) from dropping in to the last tumble. */
	async function playRound(round: GigaRound, before: number, freeMulti: number | null) {
		await spinReels(round.grid);
		let won = 0;
		for (const [n, step] of round.steps.entries()) {
			if (!alive) return;
			await showWins(step.wins, n);
			won += step.coins;
			// the win counts up while the lines pop
			const counting = tweenTo((v) => (shown = v), shown, before + won, 420, true);
			const gone = new Set(step.wins.flatMap((w) => w.cells));
			await popWins();
			await counting;
			await tumbleTo(gone, step.grid);
		}
		if (freeMulti !== null) {
			// a free spin: its orbs go into the multiplier that stays for the round
			if (round.orbs.length) {
				await orbPhase(round, freeMulti, `Multi ×${freeMulti}`);
				if (freeHud) freeHud = { ...freeHud, multi: freeMulti };
				clearOrbs();
			}
			if (round.coins > won && round.multi > 1) {
				banner = { id: ++floatId, text: `×${round.multi}`, tone: 'pink' };
				notes([523, 784, 1047], 0.06);
				await tweenTo((v) => (shown = v), shown, before + round.coins, 650, true);
				await wait(350);
				banner = null;
			}
		} else if (round.coins > round.base && round.orbs.length) {
			await orbPhase(round, round.multi, `×${round.multi}!`);
			await tweenTo((v) => (shown = v), shown, before + round.coins, 800, true);
			await wait(300);
			clearOrbs();
		} else if (round.orbs.length && !round.base) {
			// orbs without a win: they flicker and fade
			hotOrbs = new Set(round.orbs.map((o) => o.cell));
			await wait(250);
			hotOrbs = new Set();
		}
	}

	// ---------- the whole spin ----------
	const TIERS: Record<'big' | 'mega' | 'giga', { title: () => string; tone: string; ms: number }> = {
		big: { title: () => tr('Großer Gewinn!', 'Big win!'), tone: 'grass', ms: 2200 },
		mega: { title: () => tr('Mega-Gewinn!', 'Mega win!'), tone: 'diamond', ms: 3800 },
		giga: { title: () => tr('Giga-Gewinn!!!', 'Giga win!!!'), tone: 'gold', ms: 6000 }
	};

	let skipOverlay: (() => void) | null = null;
	function overlayWait(ms: number) {
		return new Promise<void>((done) => {
			const timer = setTimeout(finish, ms * Math.max(speed(), fast ? 0.3 : 0));
			function finish() {
				clearTimeout(timer);
				skipOverlay = null;
				done();
			}
			skipOverlay = finish;
		});
	}

	async function bigWin(tier: 'big' | 'mega' | 'giga', amount: number) {
		const t = TIERS[tier];
		overlay = { kind: tier, title: t.title(), tone: t.tone, amount };
		overlayAmount = 0;
		shake = tier === 'giga' ? 'hard' : 'soft';
		const steps = tier === 'giga' ? 28 : tier === 'mega' ? 18 : 10;
		if (!fast)
			for (let i = 0; i < steps; i++) beeper.tone(600 + i * 40, 0.04, (i * t.ms * 0.6) / steps / 1000, 'square', 0.03);
		const fanfare =
			tier === 'giga'
				? [523, 659, 784, 1047, 784, 1047, 1319, 1568, 1319, 1568, 2093]
				: tier === 'mega'
					? [523, 659, 784, 1047, 1319, 1568]
					: [523, 659, 784, 1047];
		setTimeout(() => notes(fanfare, 0.11, 0.16), t.ms * 0.6 * speed());
		const counting = tweenTo((v) => (overlayAmount = v), 0, amount, t.ms * 0.6);
		await overlayWait(t.ms);
		await counting;
		overlayAmount = amount;
		shake = '';
		overlay = null;
	}

	async function lossShow(amount: number, giga: boolean) {
		dimmed = true;
		if (giga) {
			grey = true;
			shake = 'hard';
			overlay = { kind: 'loss', title: tr('Giga-Verlust', 'Giga loss'), sub: tr('Die Bank gewinnt.', 'The house wins.'), tone: 'redstone', amount };
			notes([392, 349, 311, 262, 196, 147, 98], 0.18, 0.3, 'sawtooth', 0.05);
			await overlayWait(2600);
			overlay = null;
			shake = '';
			grey = false;
		} else {
			shake = 'soft';
			if (!fast) beeper.tone(150, 0.16, 0, 'triangle', 0.05);
			await wait(380);
			shake = '';
		}
		dimmed = false;
	}

	let gamble = $state<{ spin: GigaSpin; flipping: boolean; face: string | null; last: 'won' | 'lost' | null } | null>(null);

	type Answer = GigaAnswer;
	// the server refuses spins closer than gapMs; with Turbo or fast-forward the show can be
	// shorter than that, so a spin waits for the rest (and a little more for the network)
	let lastStart = 0;

	/** One spin with its show; the answer, or null if it didn't happen. */
	async function spin(): Promise<Answer | null> {
		if (busy || !account.user || tooPoor) return null;
		unlockAudio();
		problem = null;
		result = null;
		gamble = null;
		fast = false;
		busy = true;
		const balanceBefore = gc.balance;
		holdNews(true);
		const early = lastStart + table.gapMs + 150 - performance.now();
		if (early > 0) await sleep(early);
		lastStart = performance.now();
		const request = api<Answer>('gc/giga/spin', { bet });
		setBalance(Math.max(0, gc.balance - bet));
		frozen = gc.balance;
		let res: Answer;
		try {
			res = await request;
		} catch (err) {
			problem = errorText(err);
			busy = false;
			holdNews(false);
			setBalance(gc.balance + bet);
			return null;
		}
		shown = 0;
		freeHud = null;
		await playRound(res.base, 0, null);

		if (res.free) {
			hotCrowns = true;
			overlay = {
				kind: 'free',
				title: tr('Freispiele!', 'Free spins!'),
				sub: tr(`${res.free.count - res.free.extra} Freispiele, jeder Orb zählt bis zum Schluss`, `${res.free.count - res.free.extra} free spins, every orb counts till the end`),
				tone: 'gold'
			};
			notes([523, 659, 784, 1047, 1319, 1047, 1319, 1568], 0.1, 0.16);
			await overlayWait(2200);
			overlay = null;
			hotCrowns = false;
			let count = res.free.count - res.free.extra;
			let multi = 0;
			freeHud = { at: 0, count, multi };
			for (const [n, round] of res.free.rounds.entries()) {
				if (!alive) break;
				const before = multi;
				multi += round.orbs.reduce((s, o) => s + o.value, 0);
				freeHud = { at: n + 1, count, multi: before };
				await playRound(round, shown, multi);
				freeHud = { at: n + 1, count, multi };
				if (round.more) {
					count += round.more;
					freeHud = { at: n + 1, count, multi };
					banner = { id: ++floatId, text: `+${round.more} ${tr('Freispiele', 'free spins')}`, tone: 'gold' };
					notes([784, 1047, 1319], 0.08);
					await wait(900);
					banner = null;
				}
				await wait(250);
			}
			freeHud = null;
		}

		shown = res.spin.win;
		const tier = res.spin.label;
		if (res.capped) {
			banner = { id: ++floatId, text: tr(`Höchstgewinn ${table.cap}×`, `Max win ${table.cap}×`), tone: 'gold' };
			await wait(1200);
			banner = null;
		}
		if (tier === 'big' || tier === 'mega' || tier === 'giga') await bigWin(tier, res.spin.win);
		else if (!res.spin.win) await lossShow(bet, bet >= 1000 || bet >= balanceBefore * 0.25);
		else notes(tier === 'win' ? [659, 784, 1047] : [659, 880], 0.08);

		result = message(res.spin);
		setBalance(res.balance);
		spins = [res.spin, ...spins].slice(0, HISTORY);
		if (res.spin.open && !autoLeft) gamble = { spin: res.spin, flipping: false, face: null, last: null };
		busy = false;
		fast = false;
		holdNews(false);
		dispatchEvent(new CustomEvent('gc:refresh'));
		return res;
	}

	function message(s: GigaSpin): { tone: string | null; big: string; small: string } {
		const x = s.times.toLocaleString(locale(), { maximumFractionDigits: 2 });
		if (s.label === 'giga') return { tone: 'gold', big: `GIGA +${coins(s.win)}`, small: tr(`${x}× Einsatz`, `${x}× the bet`) };
		if (s.label === 'mega') return { tone: 'diamond', big: `Mega +${coins(s.win)}`, small: tr(`${x}× Einsatz`, `${x}× the bet`) };
		if (s.label === 'big' || s.label === 'win') return { tone: 'grass', big: `+${coins(s.win)}`, small: tr(`${x}× Einsatz`, `${x}× the bet`) };
		if (s.label === 'part')
			return { tone: 'sky', big: tr(`Teilgewinn +${coins(s.win)}`, `Part win +${coins(s.win)}`), small: tr(`${x}× Einsatz, ${coins(s.bet - s.win)} weg`, `${x}× the bet, ${coins(s.bet - s.win)} lost`) };
		return { tone: null, big: tr(`−${coins(s.bet)}`, `−${coins(s.bet)}`), small: tr('Nichts getroffen.', 'Nothing hit.') };
	}

	// ---------- double or nothing ----------
	async function risk(pick: 'diamond' | 'skull') {
		if (!gamble || gamble.flipping || busy) return;
		unlockAudio();
		problem = null;
		const g = gamble;
		g.flipping = true;
		g.last = null;
		const request = api<{ side: string; won: boolean; spin: GigaSpin; balance: number }>('gc/giga/gamble', { spin: g.spin.id, pick });
		// the coin turns over and over while the answer comes
		const faces = ['diamond', 'skull'];
		let n = 0;
		const started = performance.now();
		const flip = setInterval(() => {
			g.face = faces[n++ % 2];
			if (!reduced) beeper.tone(n % 2 ? 900 : 700, 0.03, 0, 'square', 0.03);
		}, 110);
		let res: Awaited<typeof request>;
		try {
			res = await request;
			await sleep(Math.max(0, (reduced ? 0 : 1300) - (performance.now() - started)));
		} catch (err) {
			clearInterval(flip);
			problem = errorText(err);
			gamble = null;
			return;
		}
		clearInterval(flip);
		g.face = res.side;
		g.flipping = false;
		g.spin = res.spin;
		g.last = res.won ? 'won' : 'lost';
		setBalance(res.balance);
		spins = spins.map((s) => (s.id === res.spin.id ? res.spin : s));
		if (res.won) {
			notes([659, 784, 1047, 1319], 0.08);
			result = { tone: 'gold', big: tr(`Verdoppelt! ${coins(res.spin.payout)}`, `Doubled! ${coins(res.spin.payout)}`), small: tr(`Runde ${res.spin.gamble} von ${table.gambleMax}`, `Round ${res.spin.gamble} of ${table.gambleMax}`) };
			shown = res.spin.payout;
		} else {
			notes([392, 311, 233, 175], 0.14, 0.2, 'sawtooth');
			shake = 'soft';
			setTimeout(() => (shake = ''), 400);
			result = { tone: 'redstone', big: tr('Alles weg!', 'All gone!'), small: tr(`Der Schädel nimmt ${coins(res.spin.win * 2 ** (res.spin.gamble - 1))}.`, `The skull takes ${coins(res.spin.win * 2 ** (res.spin.gamble - 1))}.`) };
			shown = 0;
		}
		if (!res.spin.open) {
			const keep = gamble;
			setTimeout(() => {
				if (gamble === keep) gamble = null;
			}, 1400);
		}
	}

	function collect() {
		gamble = null;
		notes([1047, 1319], 0.06);
	}

	// ---------- keys: Space spins, fast-forwards, or stops autospin ----------
	let cabinet = $state<HTMLElement>();
	let inView = $state(false);
	$effect(() => {
		if (!cabinet) return;
		const observer = new IntersectionObserver(([entry]) => (inView = entry.isIntersecting), { threshold: 0.3 });
		observer.observe(cabinet);
		return () => observer.disconnect();
	});

	function skip() {
		if (skipOverlay) skipOverlay();
		if (busy) fast = true;
	}

	function onKeydown(event: KeyboardEvent) {
		if (event.key !== ' ' || event.ctrlKey || event.metaKey || event.altKey || !inView || !account.user) return;
		const target = event.target as HTMLElement | null;
		if (target?.closest('input, textarea, select, [contenteditable], a')) return;
		if (target?.closest('button') && !target.closest('.spin')) return;
		event.preventDefault();
		if (event.repeat) return;
		if (autoLeft) return stopAuto(tr('Angehalten.', 'Stopped.'));
		if (busy) return skip();
		if (target?.closest('.spin')) return;
		spin();
	}

	const tooPoor = $derived(gc.ready && gc.balance < bet);

	// ---------- autospin ----------
	const AUTO_COUNTS = [10, 25, 50, 100, 250];
	const BIG = 100;
	let autoCount = $state(25);
	let autoLeft = $state(0);
	let stopOnBig = $state(true);
	let autoNote = $state<string | null>(null);

	function stopAuto(note: string | null = null) {
		autoLeft = 0;
		autoNote = note;
	}

	async function autoSpin() {
		if (autoLeft || busy || !account.user) return;
		if (tooPoor) return stopAuto(tr('Zu wenig Coins für diesen Einsatz.', 'Not enough coins for this bet.'));
		unlockAudio();
		autoNote = null;
		gamble = null;
		autoLeft = autoCount;
		while (autoLeft > 0 && alive) {
			if (document.hidden) return stopAuto(tr('Angehalten: der Tab war im Hintergrund.', 'Stopped: the tab went to the background.'));
			if (tooPoor) return stopAuto(tr('Angehalten: zu wenig Coins für den Einsatz.', 'Stopped: not enough coins for the bet.'));
			const started = performance.now();
			const res = await spin();
			if (!autoLeft) return;
			if (!res) return stopAuto(tr('Angehalten.', 'Stopped.'));
			autoLeft--;
			if (stopOnBig && res.spin.times >= BIG) return stopAuto(tr('Angehalten: riesiger Gewinn!', 'Stopped: huge win!'));
			if (!autoLeft) return stopAuto(tr(`${autoCount} Drehungen fertig.`, `${autoCount} spins done.`));
			await sleep(Math.max(res.spin.win ? 700 : 300, table.gapMs - (performance.now() - started)));
		}
	}

	// ---------- texts ----------
	const short = (n: number) =>
		n >= 1000 ? `${(n / 1000).toLocaleString(locale(), { maximumFractionDigits: 1 })}k` : String(n);
	const oneIn = (p: number) => `1 ${tr('zu', 'in')} ${Math.round(1 / p).toLocaleString(locale())}`;
	const pct = (x: number) => `${(x * 100).toLocaleString(locale(), { maximumFractionDigits: 1 })} %`;
	const times = (x: number) => `${x.toLocaleString(locale(), { maximumFractionDigits: 2 })}×`;
	// the pay table shows these line lengths
	const SHOW_SIZES = [4, 5, 6, 7, 8, 10];
	const payAt = (symbol: string, size: number) => {
		let out = 0;
		table.lengths.forEach((at, i) => size >= at && (out = table.pays[symbol][i]));
		return out;
	};
	const labelName = (l: string | null) =>
		l === 'giga' ? 'GIGA' : l === 'mega' ? 'MEGA' : l === 'big' ? tr('GROSS', 'BIG') : l === 'part' ? tr('TEIL', 'PART') : '';
</script>

<svelte:window onkeydown={onKeydown} />

<div class="machine">
	<div class="cabinet box" data-tone="amethyst" class:shake-soft={shake === 'soft'} class:shake-hard={shake === 'hard'} bind:this={cabinet}>
		<div class="top">
			<p class="marquee">
				<PixelIcon name="crown" size={16} /> Giga Pixel-Bandit <PixelIcon name="crown" size={16} />
			</p>
			<span class="sound"><MediaToggle kind="sound" on={soundOn} onclick={toggleSound} /></span>
		</div>

		<div class="display" aria-hidden="true">
			<span class="cell-l">
				<span class="lbl">{tr('Einsatz', 'Bet')}</span>
				<span class="num">{coins(bet)}</span>
			</span>
			<span class="cell-m" class:hot={shown > 0}>
				<span class="lbl">{freeHud ? tr(`Freispiel ${freeHud.at} / ${freeHud.count}`, `Free spin ${freeHud.at} / ${freeHud.count}`) : tr('Gewinn', 'Win')}</span>
				<span class="num big-num">{coins(shown)}</span>
			</span>
			<span class="cell-r">
				<span class="lbl">{freeHud ? 'Multi' : tr('Guthaben', 'Balance')}</span>
				<span class="num" title={coins(balanceView)}>
					{#if freeHud}×{Math.max(1, freeHud.multi)}{:else if gc.ready}<span class="full">{coins(balanceView)}</span><span class="short">{coinsShort(balanceView)}</span>{:else}…{/if}
				</span>
			</span>
		</div>

		<!-- Space does the same as the click (onKeydown) -->
		<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
		<div class="window" class:grey onclick={skip} role="group" aria-label={tr('Spielfeld, 10 mal 10', 'Grid, 10 by 10')} style:--k={reduced ? 0 : fast ? 0.12 : turbo ? 0.45 : 1}>
			<div class="field" class:dimmed class:popping>
				{#each cells as cell, i (cell.key)}
					{@const k = kind(cell.sym)}
					<!-- the outer box falls, the inner one lights up and pops: two animations that never restart each other -->
					<span class="cell" class:falls={cell.from > 0} style:--from={cell.from} style:--delay="{cell.delay}ms" style:--col={i % COLS} style:--dur="{220 + cell.from * 32}ms">
						<span
							class="face"
							class:win={winCells.has(i)}
							class:pat={patCells.has(i)}
							class:hot={hotOrbs.has(i) || (hotCrowns && k === 'crown')}
							class:special={k === 'orb' || k === 'crown' || k === 'totem'}
							data-kind={k}
							data-tone={winCells.has(i) ? winTone[i] : TONES[k]}
						>
							{#if k === 'orb'}
								<span class="orb">×{orbValue(cell.sym)}</span>
							{:else}
								<PixelIcon name={k} size={32} />
							{/if}
						</span>
					</span>
				{/each}
			</div>

			{#if reels}
				<!-- ten reels over the grid while they turn; when they stop, the grid takes over -->
				<div class="reels" aria-hidden="true">
					{#each reels as strip, c (c)}
						<div class="reel">
							<div class="strip" class:moving={reelsMoving} style:--len={strip.length} style:transition-duration="{reelsMoving ? reelMs[c] : 0}ms">
								{#each strip as sym, j (j)}
									{@const k = kind(sym)}
									<span class="face" class:special={k === 'orb' || k === 'crown' || k === 'totem'} data-kind={k} data-tone={TONES[k]}>
										{#if k === 'orb'}
											<span class="orb">×{orbValue(sym)}</span>
										{:else}
											<PixelIcon name={k} size={32} />
										{/if}
									</span>
								{/each}
							</div>
						</div>
					{/each}
				</div>
			{/if}

			<svg class="lines" class:popping viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
				{#each lines as l (l.id)}
					{@const a = point(l.from)}
					{@const b = point(l.to)}
					<g data-tone={l.tone}>
						<line class="under" x1={a.x} y1={a.y} x2={b.x} y2={b.y} pathLength="1" />
						<line class="over" x1={a.x} y1={a.y} x2={b.x} y2={b.y} pathLength="1" />
						<line class="core" x1={a.x} y1={a.y} x2={b.x} y2={b.y} pathLength="1" />
					</g>
				{/each}
			</svg>

			<div class="layer" aria-hidden="true">
				{#each floats as f (f.id)}
					<span class="float" data-tone={f.tone} style:left="{f.x}%" style:top="{f.y}%">{f.text}</span>
				{/each}
				{#if banner}
					{#key banner.id}
						<span class="banner" data-tone={banner.tone}>{banner.text}</span>
					{/key}
				{/if}
				{#if multiBadge !== null && multiBadge > 0}
					<span class="multi num">×{multiBadge}</span>
				{/if}
			</div>

			{#if overlay}
				<div class="overlay" data-kind={overlay.kind} data-tone={overlay.tone}>
					{#if overlay.kind !== 'free'}
						<span class="rain" aria-hidden="true">
							{#each Array.from({ length: overlay.kind === 'giga' ? 36 : overlay.kind === 'loss' ? 22 : 18 }, (_, n) => n) as n (n)}
								<span class="drop" style:--x="{(n * 37) % 100}%" style:--d="{(n * 173) % 1400}ms" style:--s="{0.9 + ((n * 7) % 5) / 10}">
									<PixelIcon name={overlay.kind === 'loss' ? 'skull' : n % 5 === 0 ? 'diamond' : 'coin'} size={24} />
								</span>
							{/each}
						</span>
					{/if}
					<p class="o-title">{overlay.title}</p>
					{#if overlay.amount !== undefined}
						<p class="o-amount num">{overlay.kind === 'loss' ? '−' : '+'}{coins(overlay.kind === 'loss' ? overlay.amount : overlayAmount)}</p>
					{/if}
					{#if overlay.sub}<p class="o-sub">{overlay.sub}</p>{/if}
					<p class="o-skip">{tr('Klick oder Leertaste: weiter', 'Click or Space: skip')}</p>
				</div>
			{/if}
		</div>

		<div class="result" aria-live="polite">
			{#if gamble}
				<div class="gamble" data-tone="gold">
					<span class="coin" class:flipping={gamble.flipping} data-face={gamble.face ?? 'diamond'}>
						<PixelIcon name={gamble.face ?? 'diamond'} size={32} />
					</span>
					<span class="g-text">
						{#if gamble.last === 'lost'}
							<strong>{tr('Weg!', 'Gone!')}</strong>
						{:else}
							<strong>{tr('Doppelt oder nichts?', 'Double or nothing?')}</strong>
							<span class="num">{coins(gamble.spin.payout)} → {coins(gamble.spin.payout * 2)}</span>
						{/if}
					</span>
					{#if gamble.spin.open}
						<span class="g-btns">
							<button class="btn small" data-tone="diamond" aria-disabled={gamble.flipping} onclick={() => risk('diamond')}>
								<PixelIcon name="diamond" size={16} />{tr('Diamant', 'Diamond')}
							</button>
							<button class="btn small" data-tone="redstone" aria-disabled={gamble.flipping} onclick={() => risk('skull')}>
								<PixelIcon name="skull" size={16} />{tr('Schädel', 'Skull')}
							</button>
							<button class="btn small" aria-disabled={gamble.flipping} onclick={collect}>{tr('Behalten', 'Keep')}</button>
						</span>
					{/if}
				</div>
			{:else if result}
				<p class="big" data-tone={result.tone}>{result.big}</p>
				<p class="small">{result.small}</p>
			{:else if busy}
				<p class="small">{tr('Leertaste oder Klick ins Feld: schneller', 'Space or a click on the grid: faster')}</p>
			{:else}
				<p class="small">{tr(`${table.minRun} gleiche in einer Reihe, Spalte oder Diagonale gewinnen. Kronen bringen Freispiele.`, `${table.minRun} of a kind in a row, column or diagonal win. Crowns bring free spins.`)}</p>
				{#if account.user}<p class="key">{tr('Leertaste: drehen', 'Space: spin')}</p>{/if}
			{/if}
		</div>

		<div class="controls">
			<div class="bets" role="radiogroup" aria-label={tr('Einsatz', 'Bet')}>
				{#each table.bets as b (b)}
					<button
						class="bet num"
						role="radio"
						aria-checked={bet === b}
						aria-disabled={busy || autoLeft > 0}
						class:giga-bet={b >= 5000}
						title={coins(b)}
						onclick={() => !busy && !autoLeft && (bet = b)}
					>
						{short(b)}
					</button>
				{/each}
			</div>
			{#if account.user}
				<button class="btn spin" data-tone="gold" aria-disabled={tooPoor || autoLeft > 0} onclick={() => (autoLeft ? null : busy ? skip() : spin())}>
					{busy ? tr('Schneller ≫', 'Faster ≫') : tr(`Drehen · ${coins(bet)}`, `Spin · ${coins(bet)}`)}
				</button>
			{:else}
				<a class="btn spin" data-tone="gold" href="/account/">{tr('Anmelden zum Spielen', 'Sign in to play')}</a>
			{/if}
		</div>

		{#if account.user}
			<div class="auto">
				{#if autoLeft}
					<button class="btn small stop" data-tone="redstone" onclick={() => stopAuto(tr('Angehalten.', 'Stopped.'))}>
						{tr(`Stopp · noch ${autoLeft}`, `Stop · ${autoLeft} left`)}
					</button>
				{:else}
					<div class="counts" role="radiogroup" aria-label={tr('Autospin: Anzahl', 'Autospin: count')}>
						{#each AUTO_COUNTS as n (n)}
							<button class="count" role="radio" aria-checked={autoCount === n} onclick={() => (autoCount = n)}>{n}×</button>
						{/each}
					</div>
					<button class="btn small" data-tone="lava" aria-disabled={busy || tooPoor} onclick={autoSpin}>Auto</button>
				{/if}
				<label class="check">
					<input type="checkbox" bind:checked={turbo} />
					<span>Turbo</span>
				</label>
				<label class="check">
					<input type="checkbox" bind:checked={stopOnBig} />
					<span>{tr(`Stopp ab ${BIG}×`, `Stop at ${BIG}×`)}</span>
				</label>
				{#if autoNote}<p class="auto-note" role="status">{autoNote}</p>{/if}
			</div>
			{#if tooPoor && !busy}
				<p class="poor">{tr('Zu wenig Coins für diesen Einsatz.', 'Not enough coins for this bet.')}</p>
			{/if}
		{/if}
		{#if problem}<p class="problem" role="alert">{problem}</p>{/if}
	</div>

	<div class="side">
		<section class="box flat pays" aria-labelledby="gpays-h">
			<h3 id="gpays-h" class="eyebrow">{tr('Gewinnplan', 'Paytable')}</h3>
			<div class="pay-scroll">
				<table class="pay">
					<thead>
						<tr>
							<th scope="col"><span class="visually-hidden">{tr('Symbol', 'Symbol')}</span></th>
							{#each SHOW_SIZES as size (size)}<th scope="col">{size}</th>{/each}
						</tr>
					</thead>
					<tbody>
						{#each [...table.symbols].reverse() as symbol (symbol)}
							<tr>
								<th scope="row"><span class="mini" data-tone={TONES[symbol]}><PixelIcon name={symbol} size={16} /></span><span class="visually-hidden">{NAMES[symbol]()}</span></th>
								{#each SHOW_SIZES as size (size)}<td>{times(payAt(symbol, size))}</td>{/each}
							</tr>
						{/each}
					</tbody>
				</table>
			</div>
			<p class="fine">{tr('Gezahlt wird das Vielfache des Einsatzes, nach Länge der Linie: waagerecht, senkrecht oder diagonal.', 'Pays times the bet, by the length of the line: across, down or diagonal.')}</p>

			<h4 class="eyebrow sub">{tr('Muster', 'Patterns')}</h4>
			<ul class="rules">
				<li>
					<svg class="pat-ico" data-tone="sky" viewBox="0 0 5 5" width="25" height="25" aria-hidden="true"><path d="M0 2h5v1H0zM2 0h1v2H2zM2 3h1v2H2z" /></svg>
					{tr('Kreuz: zwei Gewinnlinien kreuzen sich', 'Cross: two winning lines cross')} <strong class="num">×{table.patterns.cross}</strong>
				</li>
				<li>
					<svg class="pat-ico" data-tone="gold" viewBox="0 0 5 5" width="25" height="25" aria-hidden="true"><path d="M0 2h5v1H0zM2 0h1v2H2zM2 3h1v2H2zM0 0h1v1H0zM1 1h1v1H1zM3 3h1v1H3zM4 4h1v1H4z" /></svg>
					{tr('Stern: drei Linien durch ein Feld', 'Star: three lines through one cell')} <strong class="num">×{table.patterns.star}</strong>
				</li>
				<li>
					<svg class="pat-ico" data-tone="amethyst" viewBox="0 0 10 5" width="30" height="15" aria-hidden="true"><path d="M0 2h10v1H0z" /></svg>
					{tr('Volle Linie: alle 10', 'Full line: all 10')} <strong class="num">×{table.patterns.fullline}</strong>
				</li>
			</ul>
			<p class="fine">{tr('Muster vervielfachen die Linie und multiplizieren sich.', 'Patterns multiply the line, and each other.')}</p>

			<h4 class="eyebrow sub">{tr('Spezial', 'Specials')}</h4>
			<ul class="rules">
				<li><span class="mini" data-tone="grass"><PixelIcon name="totem" size={16} /></span>{tr('Joker: passt in jeden Cluster', 'Joker: joins any cluster')}</li>
				<li><span class="mini" data-tone="dirt"><PixelIcon name="skull" size={16} /></span>{tr('Schädel: nichts, steht nur im Weg', 'Skull: nothing, just in the way')}</li>
				<li><span class="mini orb-mini" data-tone="pink">×5</span>{tr(`Orbs ×${table.orbs[0]} bis ×${table.orbs[table.orbs.length - 1]}: zusammen mal den Gewinn`, `Orbs ×${table.orbs[0]} to ×${table.orbs[table.orbs.length - 1]}: together times the win`)}</li>
				<li><span class="mini" data-tone="gold"><PixelIcon name="crown" size={16} /></span>{tr(`4 Kronen: ${table.freeSpins['4']} Freispiele (5: ${table.freeSpins['5']}, 6+: ${table.freeSpins['6']}); Orbs bleiben dort stehen`, `4 crowns: ${table.freeSpins['4']} free spins (5: ${table.freeSpins['5']}, 6+: ${table.freeSpins['6']}); orbs stay there`)}</li>
			</ul>
			<p class="fine">
				{tr(
					`Gewinne fallen weg, Neues rutscht nach und kann wieder gewinnen. Nach einem Gewinn: Doppelt oder nichts, bis zu ${table.gambleMax}-mal. Höchstens ${coins(table.cap)}× Einsatz pro Drehung.`,
					`Wins vanish, new symbols drop in and can win again. After a win: double or nothing, up to ${table.gambleMax} times. At most ${coins(table.cap)}× the bet per spin.`
				)}
			</p>
			<p class="fine">
				{tr(
					`Auf lange Sicht kommen ${pct(table.rtp)} der Einsätze zurück. ${pct(table.hitRate)} der Drehungen treffen etwas, die meisten weniger als den Einsatz. Freispiele ${oneIn(table.freeChance)}, 20× oder mehr ${oneIn(table.bigChance)}, 500× oder mehr ${oneIn(table.gigaChance)}.`,
					`In the long run ${pct(table.rtp)} of the bets come back. ${pct(table.hitRate)} of spins hit something, most of them less than the bet. Free spins ${oneIn(table.freeChance)}, 20× or more ${oneIn(table.bigChance)}, 500× or more ${oneIn(table.gigaChance)}.`
				)}
			</p>
			<p class="fine">{tr('Nur Spielgeld: Coins kann man weder kaufen noch auszahlen.', 'Play money only: coins can’t be bought or cashed out.')}</p>
		</section>

		{#if account.user}
			<section class="box flat history" aria-labelledby="ghist-h">
				<h3 id="ghist-h" class="eyebrow">{tr('Letzte Drehungen', 'Recent spins')}</h3>
				<ol>
					{#each spins.slice(0, HISTORY) as s (s.id)}
						<li class:won={s.payout > s.bet} class:part={s.payout > 0 && s.payout <= s.bet}>
							<span class="h-bet num">{short(s.bet)}</span>
							<span class="h-tags">
								{#if s.label && s.label !== 'win'}<span class="tag" data-tone={s.label === 'giga' ? 'gold' : s.label === 'mega' ? 'diamond' : s.label === 'big' ? 'grass' : 'sky'}>{labelName(s.label)}</span>{/if}
								{#if s.free}<span class="tag" data-tone="gold"><PixelIcon name="crown" size={16} />{s.free}</span>{/if}
								{#if s.pattern}<span class="tag" data-tone={PATTERN_TONES[s.pattern]}>{PATTERN_NAMES[s.pattern]()}</span>{/if}
								{#if s.gamble}<span class="tag" data-tone={s.payout ? 'gold' : 'redstone'}>{s.payout ? `×${2 ** s.gamble}` : tr('riskiert', 'risked')}</span>{/if}
							</span>
							<span class="num delta">{s.payout - s.bet >= 0 ? '+' : '−'}{coins(Math.abs(s.payout - s.bet))}</span>
							<span class="when">{ago(s.at)}</span>
						</li>
					{:else}
						<li class="fine">{tr('Noch keine Drehung.', 'No spins yet.')}</li>
					{/each}
				</ol>
			</section>
		{/if}
	</div>
</div>

<style>
	.machine {
		display: grid;
		grid-template-columns: minmax(0, 1.45fr) minmax(0, 1fr);
		gap: 24px;
		align-items: start;
	}

	@media (max-width: 980px) {
		.machine {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	/* minmax(0, 1fr): the column never grows with its content, so the grid fits a phone */
	.cabinet {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		justify-items: center;
		gap: 14px;
		text-align: center;
	}

	.top {
		position: relative;
		display: flex;
		align-items: center;
		justify-content: center;
		width: 100%;
	}

	.marquee {
		display: flex;
		align-items: center;
		gap: 10px;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
		text-transform: uppercase;
	}

	.sound {
		position: absolute;
		right: 0;
	}

	@media (max-width: 520px) {
		.top {
			flex-direction: column;
			gap: 8px;
		}

		.sound {
			position: static;
		}

		.marquee {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	/* the display above the grid: bet, win (or free spin), balance (or multiplier) */
	.display {
		display: grid;
		grid-template-columns: 1fr 1.4fr 1fr;
		gap: 6px;
		width: min(100%, 560px);
		padding: 8px;
		background: var(--night);
		color: var(--night-fg);
		box-shadow: var(--outline-thin);
	}

	.display > span {
		display: grid;
		gap: 2px;
		padding: 4px 6px;
		background: rgb(255 255 255 / 0.06);
		min-width: 0;
	}

	.lbl {
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
		opacity: 0.75;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.display .num {
		font-weight: 800;
		white-space: nowrap;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.big-num {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		font-weight: 400 !important;
		line-height: 20px;
		color: var(--gold);
	}

	.short {
		display: none;
	}

	@media (max-width: 600px) {
		.full {
			display: none;
		}

		.short {
			display: inline;
		}
	}

	.cell-m.hot {
		background: color-mix(in srgb, var(--gold) 22%, transparent);
	}

	/* ----- the grid ----- */
	.window {
		position: relative;
		width: min(100%, 560px);
		padding: 8px;
		background: var(--night);
		box-shadow: var(--outline), inset 0 0 0 4px rgb(0 0 0 / 0.25);
		cursor: default;
	}

	/* a big loss drains the colour from the grid (not from the overlay above it) */
	.window.grey .field {
		filter: grayscale(0.85) brightness(0.8);
	}

	.field {
		transition: filter var(--slow) var(--ease);
	}

	.field {
		display: grid;
		grid-template-columns: repeat(10, minmax(0, 1fr));
		aspect-ratio: 1;
		overflow: hidden;
		background: color-mix(in srgb, var(--white) 92%, var(--night));
	}

	.cell {
		display: grid;
		aspect-ratio: 1;
		min-width: 0;
	}

	.face {
		position: relative;
		display: grid;
		place-items: center;
		min-width: 0;
		color: var(--tone);
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--night) 10%, transparent);
		filter: drop-shadow(2px 2px 0 color-mix(in srgb, var(--tone) 40%, #000));
		transition:
			opacity var(--fast) var(--ease),
			transform var(--fast) var(--ease);
	}

	.cell :global(svg),
	.reel :global(svg) {
		width: 32px;
		height: 32px;
	}

	@media (max-width: 600px) {
		.cell :global(svg),
		.reel :global(svg) {
			width: 24px;
			height: 24px;
		}
	}

	@media (max-width: 380px) {
		.cell :global(svg),
		.reel :global(svg) {
			width: 16px;
			height: 16px;
		}
	}

	.face[data-kind='skull'] {
		color: color-mix(in srgb, var(--ink) 35%, transparent);
		filter: none;
	}

	.face.special {
		background: color-mix(in srgb, var(--tone) 20%, transparent);
	}

	.orb {
		display: grid;
		place-items: center;
		width: 82%;
		height: 82%;
		background: var(--pink);
		color: var(--on-tone);
		font-weight: 900;
		font-size: 0.8rem;
		line-height: 1;
		box-shadow: var(--bevel), 0 0 0 2px color-mix(in srgb, var(--pink) 50%, #000);
		clip-path: polygon(20% 0, 80% 0, 100% 20%, 100% 80%, 80% 100%, 20% 100%, 0 80%, 0 20%);
	}

	@media (max-width: 600px) {
		.orb {
			font-size: 0.62rem;
		}
	}

	/* falling in: from --from rows above, the time grows with the distance */
	.cell.falls {
		animation: drop calc(var(--dur) * var(--k)) cubic-bezier(0.45, 0, 0.75, 1) var(--delay) both;
	}

	@keyframes drop {
		from {
			transform: translateY(calc(var(--from) * -100%));
		}
		82% {
			transform: translateY(6%);
		}
		to {
			transform: none;
		}
	}

	/* ----- the reels: a strip per column, the new symbols on top; moving down rolls them in ----- */
	.reels {
		position: absolute;
		inset: 8px;
		z-index: 1;
		display: grid;
		grid-template-columns: repeat(10, minmax(0, 1fr));
		overflow: hidden;
		background: color-mix(in srgb, var(--white) 92%, var(--night));
	}

	.reel {
		min-width: 0;
		overflow: hidden;
		box-shadow: inset -1px 0 0 color-mix(in srgb, var(--night) 18%, transparent);
	}

	.strip {
		display: grid;
		grid-template-rows: repeat(var(--len), minmax(0, 1fr));
		height: calc(var(--len) * 10%);
		transform: translateY(calc(-100% * (var(--len) - 10) / var(--len)));
		transition-property: transform;
		transition-timing-function: cubic-bezier(0.3, 0.1, 0.25, 1);
	}

	.strip.moving {
		transform: none;
		will-change: transform;
	}

	/* ----- winning lines, drawn from end to end ----- */
	.lines {
		position: absolute;
		inset: 8px;
		z-index: 2;
		width: calc(100% - 16px);
		height: calc(100% - 16px);
		overflow: visible;
		pointer-events: none;
		transition: opacity calc(200ms * var(--k));
	}

	.lines.popping {
		opacity: 0;
	}

	.lines line {
		stroke-linecap: square;
		stroke-dasharray: 1;
		stroke-dashoffset: 1;
		vector-effect: non-scaling-stroke;
		animation: draw calc(240ms * var(--k)) ease-out forwards;
	}

	.lines .under {
		stroke: var(--night);
		stroke-width: 12px;
	}

	.lines .over {
		stroke: var(--tone);
		stroke-width: 7px;
	}

	.lines .core {
		stroke: #fff;
		stroke-width: 2px;
		opacity: 0.85;
	}

	@media (max-width: 600px) {
		.lines .under {
			stroke-width: 8px;
		}

		.lines .over {
			stroke-width: 4px;
		}

		.lines .core {
			stroke-width: 1px;
		}
	}

	@keyframes draw {
		to {
			stroke-dashoffset: 0;
		}
	}

	.field.dimmed .face:not(.win):not(.hot) {
		opacity: 0.32;
	}

	.face.win {
		z-index: 1;
		background: color-mix(in srgb, var(--tone) 38%, var(--white));
		box-shadow: inset 0 0 0 3px var(--tone);
		animation: pulse calc(420ms * var(--k)) steps(2) infinite;
	}

	.face.win.pat {
		box-shadow:
			inset 0 0 0 3px var(--gold),
			inset 0 0 0 5px var(--night);
	}

	@keyframes pulse {
		50% {
			transform: scale(1.12);
		}
	}

	.field.popping .face.win {
		animation: pop calc(260ms * var(--k)) ease-in both;
	}

	@keyframes pop {
		30% {
			transform: scale(1.35);
			background: var(--white);
		}
		to {
			transform: scale(0);
			opacity: 0;
		}
	}

	.face.hot {
		z-index: 1;
		animation: glow calc(300ms * var(--k)) steps(2) infinite;
	}

	@keyframes glow {
		50% {
			transform: scale(1.22);
			filter: drop-shadow(0 0 6px var(--tone)) brightness(1.3);
		}
	}

	/* floating amounts, banners and the multiplier over the grid */
	.layer {
		position: absolute;
		inset: 8px;
		pointer-events: none;
		overflow: hidden;
	}

	.float {
		position: absolute;
		z-index: 2;
		padding: 2px 6px;
		background: var(--tone);
		color: var(--on-tone);
		font-weight: 900;
		font-size: 0.9rem;
		white-space: nowrap;
		box-shadow: var(--bevel), var(--outline-thin);
		transform: translate(-50%, -50%);
		animation: rise calc(1100ms * var(--k)) var(--ease) both;
	}

	@keyframes rise {
		from {
			opacity: 0;
			transform: translate(-50%, -20%);
		}
		20% {
			opacity: 1;
		}
		80% {
			opacity: 1;
		}
		to {
			opacity: 0;
			transform: translate(-50%, -160%);
		}
	}

	.banner {
		position: absolute;
		top: 50%;
		left: 50%;
		z-index: 3;
		padding: 10px 18px;
		background: var(--tone);
		color: var(--on-tone);
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
		text-transform: uppercase;
		white-space: nowrap;
		box-shadow: var(--bevel), var(--outline), 6px 6px 0 var(--hard);
		transform: translate(-50%, -50%);
		animation: slam calc(380ms * var(--k)) cubic-bezier(0.2, 1.6, 0.4, 1) both;
	}

	@media (max-width: 600px) {
		.banner {
			font-size: var(--pix-2);
			line-height: 20px;
			padding: 8px 12px;
		}
	}

	@keyframes slam {
		from {
			opacity: 0;
			transform: translate(-50%, -50%) scale(2.4);
		}
		to {
			opacity: 1;
			transform: translate(-50%, -50%) scale(1);
		}
	}

	.multi {
		position: absolute;
		top: 8px;
		right: 8px;
		z-index: 3;
		padding: 6px 10px;
		background: var(--pink);
		color: var(--on-tone);
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		box-shadow: var(--bevel), var(--outline-thin);
		animation: slam-flow calc(200ms * var(--k)) ease-out both;
	}

	/* ----- big wins, free spins and big losses take over the grid ----- */
	.overlay {
		position: absolute;
		inset: 0;
		z-index: 5;
		display: grid;
		align-content: center;
		justify-items: center;
		gap: 10px;
		padding: 16px;
		overflow: hidden;
		background: color-mix(in srgb, var(--night) 82%, transparent);
		color: var(--night-fg);
		cursor: pointer;
		animation: fade-in calc(200ms * var(--k)) ease-out both;
	}

	.overlay[data-kind='giga'] {
		animation:
			fade-in calc(200ms * var(--k)) ease-out both,
			giga-flash 0.6s steps(3) infinite;
	}

	@keyframes giga-flash {
		0% {
			background: color-mix(in srgb, var(--night) 80%, var(--gold));
		}
		33% {
			background: color-mix(in srgb, var(--night) 75%, var(--pink));
		}
		66% {
			background: color-mix(in srgb, var(--night) 75%, var(--diamond));
		}
	}

	.overlay[data-kind='loss'] {
		background: color-mix(in srgb, #1a0000 82%, var(--redstone));
	}

	@keyframes fade-in {
		from {
			opacity: 0;
		}
	}

	.o-title {
		position: relative;
		z-index: 1;
		margin: 0;
		padding: 10px 16px;
		background: var(--tone);
		color: var(--on-tone);
		font-family: var(--font-display);
		font-size: var(--pix-5);
		line-height: 46px;
		text-transform: uppercase;
		box-shadow: var(--bevel), var(--outline), 6px 6px 0 #000;
		animation: slam-flow calc(420ms * var(--k)) cubic-bezier(0.2, 1.6, 0.4, 1) both;
	}

	.overlay[data-kind='giga'] .o-title {
		font-size: var(--pix-6);
		line-height: 54px;
	}

	@media (max-width: 600px) {
		.o-title,
		.overlay[data-kind='giga'] .o-title {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	@keyframes slam-flow {
		from {
			opacity: 0;
			transform: scale(2.2);
		}
		to {
			opacity: 1;
			transform: none;
		}
	}

	.o-amount {
		position: relative;
		z-index: 1;
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-5);
		line-height: 46px;
		color: var(--gold);
		text-shadow: 3px 3px 0 #000;
	}

	.overlay[data-kind='loss'] .o-amount {
		color: var(--redstone);
	}

	@media (max-width: 600px) {
		.o-amount {
			font-size: var(--pix-3);
			line-height: 28px;
		}
	}

	.o-sub {
		position: relative;
		z-index: 1;
		margin: 0;
		font-weight: 800;
	}

	.o-skip {
		position: relative;
		z-index: 1;
		margin: 0;
		font-size: 0.75rem;
		font-weight: 700;
		opacity: 0.7;
	}

	.rain {
		position: absolute;
		inset: 0;
	}

	.drop {
		position: absolute;
		top: -40px;
		left: var(--x);
		color: var(--gold);
		filter: drop-shadow(2px 2px 0 #000);
		scale: var(--s);
		animation: rain 1.5s linear var(--d) infinite;
	}

	.overlay[data-kind='loss'] .drop {
		color: var(--redstone);
		animation-duration: 2.1s;
	}

	@keyframes rain {
		to {
			transform: translateY(640px);
		}
	}

	/* shaking without any turn: the cabinet only moves sideways and up and down */
	.shake-soft {
		animation: shake 0.3s steps(4) 1;
	}

	.shake-hard {
		animation: shake-hard 0.25s steps(4) infinite;
	}

	@keyframes shake {
		25% {
			translate: -4px 0;
		}
		50% {
			translate: 4px 2px;
		}
		75% {
			translate: -2px -2px;
		}
	}

	@keyframes shake-hard {
		25% {
			translate: -8px 3px;
		}
		50% {
			translate: 7px -4px;
		}
		75% {
			translate: -5px -3px;
		}
	}

	/* ----- result line, double or nothing ----- */
	.result {
		display: grid;
		align-content: center;
		justify-items: center;
		min-height: 92px;
		width: 100%;
	}

	.big {
		margin: 0;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-transform: uppercase;
	}

	.big[data-tone] {
		display: inline-block;
		padding: 6px 12px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
		animation: slam-flow var(--fast) var(--ease) both;
	}

	.small:not(.btn) {
		margin: 6px 0 0;
		font-weight: 700;
	}

	.key {
		margin: 6px 0 0;
		font-size: 0.8rem;
		font-weight: 700;
		opacity: 0.75;
	}

	@media (hover: none) {
		.key {
			display: none;
		}
	}

	.gamble {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 10px 14px;
		padding: 8px 12px;
		background: var(--tone);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.coin {
		display: grid;
		place-items: center;
		width: 48px;
		height: 48px;
		background: var(--night);
		color: var(--diamond);
		box-shadow: var(--outline-thin);
	}

	.coin[data-face='skull'] {
		color: var(--redstone);
	}

	/* the coin flips: it squeezes flat and opens again (no turning) */
	.coin.flipping {
		animation: flip 0.22s steps(4) infinite;
	}

	@keyframes flip {
		50% {
			transform: scaleX(0.1);
		}
	}

	.g-text {
		display: grid;
		text-align: left;
		font-weight: 800;
	}

	.g-btns {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}

	.g-btns .btn {
		display: inline-flex;
		align-items: center;
		gap: 6px;
		margin: 0;
	}

	.g-btns .btn[aria-disabled='true'] {
		opacity: 0.6;
		cursor: default;
	}

	/* ----- controls ----- */
	.controls {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 12px;
	}

	.bets {
		display: grid;
		grid-template-columns: repeat(5, minmax(0, 1fr));
		gap: 2px;
		padding: 4px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.bet {
		min-width: 52px;
		min-height: 36px;
		border: 0;
		background: none;
		color: inherit;
		font-weight: 900;
		cursor: pointer;
	}

	.bet.giga-bet {
		color: color-mix(in srgb, var(--redstone) 75%, var(--ink));
	}

	.bet[aria-checked='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.bet[aria-checked='true'].giga-bet {
		background: var(--redstone);
	}

	.bet[aria-disabled='true'] {
		cursor: default;
	}

	.spin {
		min-width: 190px;
	}

	.spin[aria-disabled='true'] {
		opacity: 0.6;
		cursor: default;
		transform: none;
	}

	.auto {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		justify-content: center;
		gap: 8px 12px;
		font-size: 0.88rem;
		font-weight: 700;
	}

	.counts {
		display: flex;
		gap: 2px;
		padding: 3px;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
	}

	.count {
		min-width: 40px;
		min-height: 32px;
		border: 0;
		background: none;
		color: inherit;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		cursor: pointer;
	}

	.count[aria-checked='true'] {
		background: var(--lava);
		color: var(--on-tone);
		box-shadow: var(--bevel);
	}

	.auto .btn {
		margin-block: 0;
	}

	.auto .btn[aria-disabled='true'] {
		opacity: 0.6;
		cursor: default;
		transform: none;
	}

	.auto-note {
		flex-basis: 100%;
		margin: 0;
	}

	.poor,
	.problem {
		margin: 0;
		font-weight: 800;
	}

	/* ----- the side: pay table, rules, recent spins ----- */
	.side {
		display: grid;
		grid-template-columns: minmax(0, 1fr);
		gap: 16px;
	}

	.pay-scroll {
		overflow-x: auto;
	}

	.pay {
		width: 100%;
		margin: 10px 0 0;
		border-collapse: collapse;
		font-size: 0.85rem;
	}

	.pay th,
	.pay td {
		padding: 3px 4px;
		text-align: right;
		white-space: nowrap;
	}

	.pay thead th {
		font-size: 0.72rem;
		color: var(--ink-soft);
	}

	.pay tbody th {
		text-align: left;
	}

	.pay tbody tr:nth-child(odd) {
		background: var(--paper-2);
	}

	.pay td {
		font-weight: 800;
		font-variant-numeric: tabular-nums;
	}

	.sub {
		margin: 16px 0 0;
	}

	.rules {
		display: grid;
		gap: 6px;
		margin: 10px 0 0;
		padding: 0;
		list-style: none;
		font-size: 0.88rem;
		font-weight: 600;
	}

	.rules li {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.rules strong {
		margin-left: auto;
	}

	.mini {
		display: inline-grid;
		place-items: center;
		flex: none;
		width: 26px;
		height: 26px;
		background: var(--paper-2);
		color: var(--tone);
		box-shadow: var(--outline-thin);
	}

	.mini[data-tone='dirt'] {
		color: var(--ink);
	}

	.orb-mini {
		background: var(--pink);
		color: var(--on-tone);
		font-size: 0.68rem;
		font-weight: 900;
	}

	.pat-ico {
		flex: none;
		fill: var(--tone);
		filter: drop-shadow(1px 1px 0 color-mix(in srgb, var(--tone) 40%, #000));
		shape-rendering: crispEdges;
	}

	.fine {
		margin: 8px 0 0;
		color: var(--ink-soft);
		font-size: 0.82rem;
	}

	.history ol {
		display: grid;
		align-content: start;
		gap: 2px;
		height: calc(10 * 34px);
		margin: 10px 0 0;
		padding: 0;
		overflow: hidden;
		list-style: none;
	}

	.history li {
		display: grid;
		grid-template-columns: 4.5ch minmax(0, 1fr) auto 8ch;
		align-items: center;
		gap: 8px;
		min-height: 32px;
		padding: 2px 4px;
	}

	.history li.won {
		background: color-mix(in srgb, var(--grass) 22%, transparent);
	}

	.history li.part {
		background: color-mix(in srgb, var(--sky) 18%, transparent);
	}

	.h-bet {
		font-weight: 800;
		color: var(--ink-soft);
	}

	.h-tags {
		display: flex;
		flex-wrap: wrap;
		gap: 3px;
		min-width: 0;
	}

	.tag {
		display: inline-flex;
		align-items: center;
		gap: 3px;
		padding: 1px 5px;
		background: var(--tone);
		color: var(--on-tone);
		font-size: 0.68rem;
		font-weight: 900;
	}

	.tag :global(svg) {
		width: 10px;
		height: 10px;
	}

	.delta {
		font-weight: 800;
		text-align: right;
	}

	.when {
		color: var(--ink-soft);
		font-size: 0.8rem;
		text-align: right;
	}

	@media (prefers-reduced-motion: reduce) {
		.cell.falls,
		.lines line,
		.face.win,
		.face.hot,
		.float,
		.banner,
		.multi,
		.overlay,
		.o-title,
		.drop,
		.shake-soft,
		.shake-hard,
		.coin.flipping {
			animation: none !important;
		}

		.lines line {
			stroke-dashoffset: 0;
		}

		.drop {
			display: none;
		}
	}
</style>
