<script lang="ts">
	import { tr } from '$lib/i18n';

	/**
	 * LED Controller: a strip that lights up LED by LED while the picture is put together (--a from
	 * Stage), then runs a slow chase; below it the ESP8266 and the desktop app's animation choice.
	 * Sizes are whole multiples of --u, so the pixels stay even.
	 */
	const LEDS = 14;
	const leds = Array.from({ length: LEDS }, (_, i) => ({ hue: Math.round(i * (330 / LEDS)), at: (0.42 + i * 0.03).toFixed(2) }));

	const modes = $derived([
		tr('Regenbogen', 'Rainbow'),
		tr('Puls', 'Pulse'),
		tr('Lauflicht', 'Chase'),
		tr('Kaminfeuer', 'Fireplace')
	]);
</script>

<div class="scene" aria-hidden="true">
	<div class="strip piece" style:--dy="140px" style:--d="0.1" style:--len="0.45">
		{#each leds as led, i (i)}
			<span class="led" style:--h={led.hue} style:--at={led.at} style:--i={i}></span>
		{/each}
	</div>

	<div class="lower">
		<div class="board piece" style:--dy="220px" style:--d="0.16" style:--len="0.55">
			<span class="wire"></span>
			<span class="soc"></span>
			<span class="antenna"></span>
			<span class="label">ESP8266</span>
		</div>

		<div class="app piece" style:--dy="300px" style:--d="0.2" style:--len="0.55">
			<span class="app-title">{tr('Animation', 'Animation')}</span>
			<span class="modes">
				{#each modes as mode, i (i)}
					<span class="mode" class:on={i === 0}>{mode}</span>
				{/each}
			</span>
		</div>
	</div>
</div>

<style>
	.scene {
		--u: 4px;
		container-type: inline-size;
		display: grid;
		align-content: center;
		justify-items: center;
		gap: calc(var(--u) * 7);
		aspect-ratio: 16 / 10;
		padding: calc(var(--u) * 5) calc(var(--u) * 4);
		background: var(--night);
		color: var(--night-fg);
		overflow: visible;
	}

	@media (max-width: 520px) {
		.scene {
			--u: 3px;
			aspect-ratio: auto;
			min-height: 220px;
		}
	}

	.strip {
		display: flex;
		gap: calc(var(--u) * 2);
		padding: calc(var(--u) * 2);
		background: #24212c;
		box-shadow:
			0 0 0 3px #0c0b10,
			inset 0 calc(var(--u) * -1) 0 0 rgb(0 0 0 / 0.35);
	}

	/* off: dark; lit from --at on, in its rainbow colour with a glow; then a slow chase */
	.led {
		--on: clamp(0, (var(--a, 1) - var(--at)) * 30, 1);
		--c: oklch(0.82 0.17 calc(var(--h) * 1deg));
		width: calc(var(--u) * 4);
		height: calc(var(--u) * 4);
		background: color-mix(in oklab, var(--c) calc(var(--on) * 100%), #3b3745);
		box-shadow:
			inset 0 calc(var(--u) * -1) 0 0 rgb(0 0 0 / 0.25),
			0 0 calc(var(--on) * var(--u) * 4) calc(var(--on) * var(--u)) color-mix(in srgb, var(--c) calc(var(--on) * 55%), transparent);
		animation: chase 2.8s ease-in-out calc(var(--i) * 0.16s) infinite;
	}

	@keyframes chase {
		0%,
		70%,
		100% {
			filter: brightness(1);
		}
		35% {
			filter: brightness(1.35) saturate(1.2);
		}
	}

	.lower {
		display: flex;
		flex-wrap: wrap;
		align-items: flex-start;
		justify-content: center;
		gap: calc(var(--u) * 6);
	}

	/* the ESP8266: a little green board with the chip, the antenna and a row of pins */
	.board {
		position: relative;
		width: calc(var(--u) * 26);
		height: calc(var(--u) * 18);
		background: #2f7d4a;
		box-shadow:
			0 0 0 3px #0c0b10,
			inset 0 calc(var(--u) * -2) 0 0 rgb(0 0 0 / 0.22);
	}

	.board::after {
		content: '';
		position: absolute;
		inset: auto calc(var(--u) * 2) calc(var(--u) * 3);
		height: var(--u);
		background: repeating-linear-gradient(90deg, var(--gold) 0 var(--u), transparent 0 calc(var(--u) * 2));
	}

	.soc {
		position: absolute;
		top: calc(var(--u) * 3);
		left: calc(var(--u) * 3);
		width: calc(var(--u) * 9);
		height: calc(var(--u) * 6);
		background: #c9ced8;
		box-shadow: inset 0 calc(var(--u) * -1) 0 0 #8d93a1;
	}

	.antenna {
		position: absolute;
		top: calc(var(--u) * 3);
		right: calc(var(--u) * 3);
		width: calc(var(--u) * 8);
		height: calc(var(--u) * 4);
		background:
			linear-gradient(var(--gold) 0 0) 0 0 / 100% var(--u) no-repeat,
			linear-gradient(var(--gold) 0 0) 0 0 / var(--u) 100% no-repeat,
			linear-gradient(var(--gold) 0 0) 50% 100% / var(--u) 100% no-repeat,
			linear-gradient(var(--gold) 0 0) 100% 0 / var(--u) 100% no-repeat;
	}

	.label {
		position: absolute;
		left: calc(var(--u) * 3);
		top: calc(var(--u) * 10);
		line-height: 1;
		font-size: 0.62rem;
		font-weight: 800;
		letter-spacing: 0.06em;
		color: rgb(255 255 255 / 0.75);
	}

	/* the wire from the board up to the strip */
	.wire {
		position: absolute;
		bottom: 100%;
		left: calc(var(--u) * 5);
		width: var(--u);
		height: calc(var(--u) * 7 + 3px);
		background: var(--redstone);
	}

	/* the desktop app's animation choice */
	.app {
		display: grid;
		gap: calc(var(--u) * 2);
		padding: calc(var(--u) * 2) calc(var(--u) * 3);
		background: #1f1d26;
		box-shadow: 0 0 0 3px #0c0b10;
	}

	.app-title {
		font-size: 0.68rem;
		font-weight: 800;
		letter-spacing: 0.06em;
		text-transform: uppercase;
		opacity: 0.7;
	}

	.modes {
		display: flex;
		flex-wrap: wrap;
		gap: calc(var(--u) * 1.5);
		max-width: calc(var(--u) * 50);
	}

	.mode {
		padding: 3px 7px;
		background: #2d2a36;
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.mode.on {
		background: linear-gradient(90deg, #ff7a8a, #ffd36e, #7ee08a, #6cc6ff, #c79bff);
		color: var(--on-tone);
	}
</style>
