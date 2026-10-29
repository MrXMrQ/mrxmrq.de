<script lang="ts">
	import { tr } from '$lib/i18n';
	import { clock, secondsLeft, TIMER_LABELS } from './flow';
	import type { QuizTimer } from './types';

	/**
	 * The countdown of the current right to answer, the same on every screen: the server sends its
	 * status and the milliseconds left with every state (also after a reconnect); while it runs this
	 * counts them down locally. Only the server ends it, and running out changes nothing in the game.
	 */
	let {
		timer,
		name,
		big = false,
		ontick
	}: {
		timer: QuizTimer;
		/** who answers */
		name: string;
		/** the host's panel */
		big?: boolean;
		/** each of the last three seconds */
		ontick?: () => void;
	} = $props();

	let left = $state(0);

	$effect(() => {
		const { status, remaining } = timer;
		if (status !== 'running') {
			left = remaining;
			return;
		}
		const ends = performance.now() + remaining;
		let shown = secondsLeft(remaining);
		let frame = 0;
		// only writes `left`: reading it here would make this effect start over every frame
		const step = () => {
			const ms = Math.max(0, ends - performance.now());
			left = ms;
			const now = secondsLeft(ms);
			if (now !== shown) {
				shown = now;
				if (now > 0 && now <= 3) ontick?.();
			}
			if (ms > 0) frame = requestAnimationFrame(step);
		};
		step();
		return () => cancelAnimationFrame(frame);
	});

	const running = $derived(timer.status === 'running');
	// at 0 it looks run out at once; the server's state follows a moment later
	const status = $derived(running && left <= 0 ? 'expired' : timer.status);
	const last = $derived(running && left > 0 && secondsLeft(left) <= 3);
	const kind = $derived(timer.kind === 'answer' ? tr('Antwortzeit', 'Answer time') : tr('Buzzer-Zeit', 'Buzzer time'));
</script>

<div
	class="countdown {status}"
	class:big
	class:last
	role="timer"
	aria-label={`${kind} ${tr('für', 'for')} ${name}: ${status === 'cancelled' ? tr('abgebrochen', 'cancelled') : `${clock(left)}, ${TIMER_LABELS[status]}`}`}
>
	<div class="top" aria-hidden="true">
		<span class="who">{kind} · {name}</span>
		<span class="chip">{TIMER_LABELS[status]}</span>
	</div>
	<div class="line" aria-hidden="true">
		<span class="num left">{status === 'cancelled' ? '--:--' : clock(left)}</span>
		<span class="track"><span class="bar" style:width="{status === 'cancelled' ? 0 : (left / (timer.seconds * 1000)) * 100}%"></span></span>
	</div>
</div>

<style>
	.countdown {
		display: grid;
		gap: 4px;
		width: min(100%, 420px);
		justify-self: center;
	}

	.big {
		width: 100%;
	}

	.top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
		font-size: 0.8rem;
		font-weight: 800;
	}

	.who {
		min-width: 0;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		color: var(--ink-soft);
	}

	.chip {
		flex: none;
		padding: 1px 8px;
		background: var(--grass);
		color: var(--on-tone);
		box-shadow: var(--outline-thin);
		text-transform: uppercase;
	}

	.paused .chip,
	.ready .chip {
		background: var(--gold);
	}

	.expired .chip {
		background: var(--redstone);
	}

	.cancelled .chip {
		background: var(--paper-2);
		color: var(--ink);
	}

	.line {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.left {
		min-width: 5ch;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-align: right;
	}

	.big .left {
		font-size: var(--pix-5);
		line-height: 46px;
	}

	.track {
		flex: 1;
		height: 16px;
		background: color-mix(in srgb, var(--ink) 12%, transparent);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.bar {
		display: block;
		height: 100%;
		background: var(--diamond);
	}

	.paused .bar,
	.ready .bar {
		background: var(--gold);
	}

	.last .left,
	.expired .left {
		color: var(--redstone);
	}

	.last .left {
		animation: blink 1s steps(2, jump-none) infinite;
	}

	.last .bar {
		background: var(--redstone);
	}

	.paused .left,
	.cancelled .left {
		opacity: 0.6;
	}
</style>
