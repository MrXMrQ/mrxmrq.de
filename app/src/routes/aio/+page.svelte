<script lang="ts">
	import { onMount } from 'svelte';
	import { AioScene, type Rect, type SceneEvent, type Spots } from '$lib/aio/scene';
	import { GameSocket } from '$lib/games/socket.svelte';
	import { tr } from '$lib/i18n';

	// A little secret: no link leads here, on purpose. See docs/aio.md.
	let canvas: HTMLCanvasElement;
	let scene: AioScene;
	let socket: GameSocket;
	let spots = $state<Spots | null>(null);

	onMount(() => {
		const calm = matchMedia('(prefers-reduced-motion: reduce)').matches;
		scene = new AioScene(canvas, (next) => (spots = next), calm);
		socket = new GameSocket('/api/aio/ws/scene');
		socket.onMessage = (msg) => {
			if (msg.type === 'state') scene.setState(Number(msg.fire), Number(msg.burn), !!msg.snow);
			else if (msg.type === 'event') scene.event(msg as unknown as SceneEvent);
		};
		socket.connect();
		scene.start();
		const resize = () => scene.resize();
		addEventListener('resize', resize);
		return () => {
			removeEventListener('resize', resize);
			scene.stop();
			socket.disconnect();
		};
	});

	const place = (rect: Rect) => `left:${rect.x}%;top:${rect.y}%;width:${rect.w}%;height:${rect.h}%`;

	/** The whole sky is a button: the lantern rises where the click was (a key press: anywhere). */
	function lantern(event: MouseEvent) {
		const x = event.detail === 0 ? Math.random() : event.clientX / innerWidth;
		socket.send({ type: 'lantern', x: Math.min(1, Math.max(0, x)) });
	}
</script>

<svelte:head>
	<title>mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="scene">
	<canvas bind:this={canvas}></canvas>
	<button class="sky" aria-label={tr('Laterne steigen lassen', 'Release a lantern')} onclick={lantern}></button>
	{#if spots}
		<button class="spot" style={place(spots.moon)} aria-label={tr('Schnee an oder aus', 'Snow on or off')} onclick={() => socket.send({ type: 'snow' })}></button>
		<button class="spot" style={place(spots.fire)} aria-label={tr('Holz nachlegen', 'Add wood to the fire')} onclick={() => socket.send({ type: 'log' })}></button>
		<button class="spot" style={place(spots.cat)} aria-label={tr('Katze streicheln', 'Pet the cat')} onclick={() => socket.send({ type: 'pet' })}></button>
	{/if}
</div>

<style>
	.scene {
		position: fixed;
		inset: 0;
		overflow: hidden;
		background: #090c22;
		touch-action: manipulation;
		user-select: none;
	}

	canvas {
		display: block;
		image-rendering: pixelated;
	}

	button {
		all: unset;
		position: absolute;
		-webkit-tap-highlight-color: transparent;
	}

	.sky {
		inset: 0;
	}

	.spot {
		cursor: pointer;
	}

	button:focus-visible {
		outline: 2px solid #ffc65c;
		outline-offset: -2px;
	}
</style>
