<script lang="ts">
	import { parallax } from '$lib/minecraft/parallax';

	/**
	 * A few floating pixel blocks on the right of a page header, in three depths: big ones close
	 * up rush by, small ones lag behind, two faint far ones barely move. Behind them sits the
	 * Sky; the header text stays above both (never put text in a parallax layer).
	 */
</script>

<div class="deco" aria-hidden="true">
	<!-- far away: small, faint, flat -->
	<span class="layer far" style:--x="58%" style:--y="70%" use:parallax={0.92}><span class="blk emerald" style:--d="-3s" style:--s="0.3"></span></span>
	<span class="layer far" style:--x="18%" style:--y="40%" use:parallax={0.9}><span class="blk" style:--d="-1.6s" style:--s="0.26"></span></span>
	<!-- middle -->
	<span class="layer" style:--x="2%" style:--y="74%" use:parallax={0.55}><span class="blk gold" style:--d="-2.1s" style:--s="0.55"></span></span>
	<span class="layer" style:--x="34%" style:--y="10%" use:parallax={0.8}><span class="blk redstone" style:--d="-0.6s" style:--s="0.45"></span></span>
	<!-- close up -->
	<span class="layer" style:--x="8%" style:--y="18%" use:parallax={-0.9}><span class="blk grass" style:--d="0s"></span></span>
	<span class="layer" style:--x="26%" style:--y="62%" use:parallax={-0.45}><span class="blk diamond" style:--d="-1.2s" style:--s="0.7"></span></span>
</div>

<style>
	.deco {
		position: absolute;
		inset: 0 0 0 auto;
		width: min(44%, 520px);
		pointer-events: none;
	}

	.layer {
		position: absolute;
		left: var(--x);
		top: var(--y);
	}

	.blk {
		--size: calc(76px * var(--s, 1));
		--stone: #8b8b8b;
		position: relative;
		display: block;
		width: var(--size);
		height: var(--size);
		box-shadow: var(--outline), var(--drop);
		background-color: var(--stone);
		background-size: 100% 100%;
		image-rendering: pixelated;
		animation: bob 5s ease-in-out var(--d) infinite;
		opacity: 0.95;
	}

	.blk::after {
		content: '';
		position: absolute;
		inset: 0;
		background: linear-gradient(135deg, rgb(255 255 255 / 0.18), transparent 45%, rgb(0 0 0 / 0.16));
	}

	/* distance: no drop shadow, thin outline, mostly see-through */
	.far .blk {
		box-shadow: var(--outline-thin);
		opacity: 0.45;
		animation-duration: 7s;
	}

	/* ore: stone with coloured specks */
	.diamond,
	.gold,
	.redstone,
	.emerald {
		background-image:
			linear-gradient(var(--ore) 0 0), linear-gradient(var(--ore) 0 0), linear-gradient(var(--ore) 0 0),
			linear-gradient(var(--ore) 0 0), linear-gradient(var(--ore) 0 0),
			linear-gradient(#777 0 0), linear-gradient(#9c9c9c 0 0);
		background-size: 18% 18%, 12% 12%, 18% 12%, 12% 18%, 12% 12%, 25% 12%, 12% 25%;
		background-position: 18% 22%, 70% 18%, 60% 62%, 22% 75%, 85% 85%, 40% 45%, 85% 40%;
		background-repeat: no-repeat;
	}

	.diamond {
		--ore: var(--diamond);
	}

	.gold {
		--ore: var(--gold);
	}

	.redstone {
		--ore: var(--redstone);
	}

	.emerald {
		--ore: var(--emerald);
	}

	/* grass block: green top, dirt below */
	.grass {
		background-image:
			linear-gradient(var(--grass) 0 0), linear-gradient(var(--grass) 0 0), linear-gradient(var(--grass) 0 0),
			linear-gradient(#6b4329 0 0), linear-gradient(#a3714c 0 0), linear-gradient(#6b4329 0 0);
		background-size: 100% 28%, 14% 14%, 14% 22%, 12% 12%, 12% 12%, 14% 12%;
		background-position: 0 0, 14% 38%, 72% 40%, 30% 68%, 76% 80%, 52% 56%;
		background-repeat: no-repeat;
		background-color: #8a5a3b;
	}

	@media (max-width: 760px) {
		.deco {
			width: 50%;
			opacity: 0.5;
		}

		.blk {
			--size: calc(48px * var(--s, 1));
		}

		.far {
			display: none;
		}
	}

	/* phones: the headline needs the whole width */
	@media (max-width: 560px) {
		.deco {
			display: none;
		}
	}
</style>
