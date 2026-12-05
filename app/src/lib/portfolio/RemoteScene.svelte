<script lang="ts">
	import { tr } from '$lib/i18n';

	/**
	 * Remote Control, still being built: a blueprint. The phone's touchpad on the left, the PC on
	 * the right, between them the two channels of the protocol: mouse motion over UDP (many small
	 * packets), everything else over TLS. A finger circles on the touchpad and the cursor follows.
	 * Sizes are whole multiples of --u.
	 */
</script>

<div class="scene" aria-hidden="true">
	<span class="sticker wip piece" style:--dy="120px" style:--d="0.4" style:--len="0.45">{tr('In Arbeit', 'In progress')}</span>

	<div class="row">
		<div class="phone piece" style:--dy="200px" style:--d="0.1" style:--len="0.55">
			<span class="pad"><span class="finger"></span></span>
		</div>

		<div class="lanes">
			<div class="lane udp piece" style:--dy="160px" style:--d="0.22" style:--len="0.5">
				<span class="lane-label">UDP · {tr('Maus', 'Mouse')}</span>
				<span class="line">
					{#each Array(4) as _, i (i)}<span class="packet" style:--i={i}></span>{/each}
				</span>
			</div>
			<div class="lane tls piece" style:--dy="200px" style:--d="0.26" style:--len="0.5">
				<span class="lane-label">TLS 1.3 · {tr('Befehle', 'Commands')}</span>
				<span class="line">
					<span class="packet slow"></span>
				</span>
			</div>
		</div>

		<div class="pc piece" style:--dy="280px" style:--d="0.14" style:--len="0.55">
			<span class="screen">
				<span class="win-a"></span>
				<span class="win-b"></span>
				<span class="cursor"></span>
			</span>
			<span class="stand"></span>
		</div>
	</div>
</div>

<style>
	.scene {
		--u: 4px;
		--ink-bp: #dff1ff;
		--bp: #1f4f9e;
		position: relative;
		display: grid;
		place-items: center;
		aspect-ratio: 16 / 10;
		padding: calc(var(--u) * 6) calc(var(--u) * 3);
		background: var(--bp);
		color: var(--ink-bp);
	}

	@media (max-width: 520px) {
		.scene {
			--u: 3px;
			aspect-ratio: auto;
			min-height: 220px;
		}
	}

	.wip {
		position: absolute;
		top: 14px;
		right: 14px;
		--tone: var(--gold);
	}

	.row {
		display: flex;
		align-items: center;
		gap: calc(var(--u) * 3);
	}

	/* phone: outline, screen, the touchpad with a finger going round */
	.phone {
		display: grid;
		width: calc(var(--u) * 18);
		height: calc(var(--u) * 34);
		padding: calc(var(--u) * 4) calc(var(--u) * 2);
		box-shadow: inset 0 0 0 3px var(--ink-bp);
	}

	.pad {
		position: relative;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink-bp) 55%, transparent);
	}

	.finger {
		position: absolute;
		left: 50%;
		top: 50%;
		width: calc(var(--u) * 3);
		height: calc(var(--u) * 3);
		margin: calc(var(--u) * -1.5);
		background: var(--sky);
		box-shadow: 0 0 0 2px var(--ink-bp);
		animation: circle-small 3.2s linear infinite;
	}

	/* PC: monitor with two windows and the cursor, on a stand */
	.pc {
		display: grid;
		justify-items: center;
	}

	.screen {
		position: relative;
		width: calc(var(--u) * 46);
		height: calc(var(--u) * 28);
		box-shadow: inset 0 0 0 3px var(--ink-bp);
		background: color-mix(in srgb, var(--ink-bp) 8%, transparent);
	}

	.stand {
		width: calc(var(--u) * 12);
		height: calc(var(--u) * 4);
		border-top: calc(var(--u) * 3) solid var(--ink-bp);
		box-shadow: inset 0 calc(var(--u) * -1) 0 0 var(--ink-bp);
		clip-path: polygon(30% 0, 70% 0, 70% 75%, 100% 75%, 100% 100%, 0 100%, 0 75%, 30% 75%);
	}

	.win-a,
	.win-b {
		position: absolute;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink-bp) 60%, transparent);
	}

	.win-a {
		left: calc(var(--u) * 4);
		top: calc(var(--u) * 4);
		width: calc(var(--u) * 20);
		height: calc(var(--u) * 13);
		background: linear-gradient(color-mix(in srgb, var(--ink-bp) 60%, transparent) 0 0) 0 0 / 100% calc(var(--u) * 2) no-repeat;
	}

	.win-b {
		right: calc(var(--u) * 4);
		bottom: calc(var(--u) * 4);
		width: calc(var(--u) * 16);
		height: calc(var(--u) * 10);
		background: linear-gradient(color-mix(in srgb, var(--ink-bp) 60%, transparent) 0 0) 0 0 / 100% calc(var(--u) * 2) no-repeat;
	}

	/* the cursor: a pixel arrow that follows the finger, twice the size of its circle */
	.cursor {
		position: absolute;
		left: 50%;
		top: 50%;
		width: calc(var(--u) * 4);
		height: calc(var(--u) * 5);
		background: var(--white);
		clip-path: polygon(0 0, 100% 75%, 55% 70%, 75% 100%, 50% 100%, 35% 75%, 0 100%);
		filter: drop-shadow(1px 1px 0 #0c0b10);
		animation: circle-big 3.2s linear infinite;
	}

	@keyframes circle-small {
		0% {
			translate: calc(var(--u) * 3) 0;
		}
		25% {
			translate: 0 calc(var(--u) * 5);
		}
		50% {
			translate: calc(var(--u) * -3) 0;
		}
		75% {
			translate: 0 calc(var(--u) * -5);
		}
		100% {
			translate: calc(var(--u) * 3) 0;
		}
	}

	@keyframes circle-big {
		0% {
			translate: calc(var(--u) * 10) 0;
		}
		25% {
			translate: 0 calc(var(--u) * 7);
		}
		50% {
			translate: calc(var(--u) * -10) 0;
		}
		75% {
			translate: 0 calc(var(--u) * -7);
		}
		100% {
			translate: calc(var(--u) * 10) 0;
		}
	}

	/* the two channels: a label and a dashed line with packets running to the right */
	.lanes {
		display: grid;
		gap: calc(var(--u) * 5);
		width: calc(var(--u) * 34);
	}

	.lane {
		display: grid;
		gap: 6px;
	}

	.lane-label {
		font-size: 0.62rem;
		font-weight: 800;
		letter-spacing: 0.04em;
		text-transform: uppercase;
		white-space: nowrap;
	}

	.line {
		position: relative;
		height: calc(var(--u) * 2);
		overflow: hidden;
		background: repeating-linear-gradient(90deg, color-mix(in srgb, var(--ink-bp) 55%, transparent) 0 calc(var(--u) * 2), transparent 0 calc(var(--u) * 3)) 0 50% / 100% 2px no-repeat;
	}

	.packet {
		position: absolute;
		top: 0;
		left: 0;
		width: calc(var(--u) * 2);
		height: calc(var(--u) * 2);
		background: var(--sky);
		box-shadow: 0 0 0 1px var(--ink-bp);
		animation: send 1.1s linear calc(var(--i, 0) * -0.275s) infinite;
	}

	.tls .packet {
		width: calc(var(--u) * 4);
		background: var(--gold);
	}

	.packet.slow {
		animation-duration: 3.2s;
	}

	@keyframes send {
		from {
			left: calc(var(--u) * -4);
		}
		to {
			left: 100%;
		}
	}

	@media (max-width: 520px) {
		.lanes {
			width: calc(var(--u) * 26);
		}

		.lane-label {
			font-size: 0.56rem;
		}
	}
</style>
