<script lang="ts">
	import { secondsLeft } from './flow';

	/**
	 * The host's countdown, the same on every screen: the server sends the milliseconds left with
	 * every state (also after a reconnect), this counts them down locally. The server ends it.
	 */
	let {
		seconds,
		remaining,
		ontick
	}: {
		seconds: number;
		/** milliseconds left when the state arrived */
		remaining: number;
		/** each of the last three seconds */
		ontick?: () => void;
	} = $props();

	let left = $state(0);

	$effect(() => {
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

	const whole = $derived(secondsLeft(left));
</script>

<div class="countdown" class:last={whole <= 3} role="timer" aria-label="Countdown: noch {whole} Sekunden">
	<span class="num left" aria-hidden="true">{whole}</span>
	<span class="track" aria-hidden="true"><span class="bar" style:width="{(left / (seconds * 1000)) * 100}%"></span></span>
</div>

<style>
	.countdown {
		display: flex;
		align-items: center;
		gap: 12px;
		width: min(100%, 420px);
		justify-self: center;
	}

	.left {
		min-width: 2ch;
		font-family: var(--font-display);
		font-size: var(--pix-4);
		line-height: 36px;
		text-align: right;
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

	.last .left {
		color: var(--redstone);
		animation: blink 1s steps(2, jump-none) infinite;
	}

	.last .bar {
		background: var(--redstone);
	}
</style>
