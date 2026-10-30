<script lang="ts">
	import { onMount } from 'svelte';
	import { SCENE_VERSION, type Hooks, type Rect, type SceneEvent, type Spot, type World } from './world';
	import { GameSocket } from '$lib/games/socket.svelte';
	import { tr } from '$lib/i18n';

	// A little secret: no link leads to these pages, on purpose. See docs/aio.md.
	let { name, make }: { name: string; make: (canvas: HTMLCanvasElement, hooks: Hooks) => World } = $props();

	let canvas: HTMLCanvasElement;
	let socket: GameSocket;
	let spots = $state<Spot[]>([]);

	onMount(() => {
		const stage = make(canvas, {
			spots: (next) => (spots = next),
			calm: matchMedia('(prefers-reduced-motion: reduce)').matches
		});
		socket = new GameSocket(`/api/aio/ws/${name}`);
		socket.onMessage = (msg) => {
			if (msg.type === 'state') {
				if (msg.scene !== SCENE_VERSION) setTimeout(() => location.reload(), 3000);
				stage.setState({ fire: Number(msg.fire), burn: Number(msg.burn), snow: !!msg.snow });
			} else if (msg.type === 'event') {
				stage.event(msg as unknown as SceneEvent);
			}
		};
		socket.connect();
		stage.start();
		const resize = () => stage.resize();
		addEventListener('resize', resize);
		return () => {
			removeEventListener('resize', resize);
			stage.stop();
			socket.disconnect();
		};
	});

	const place = (rect: Rect) => `left:${rect.x}%;top:${rect.y}%;width:${rect.w}%;height:${rect.h}%`;
	const share = (at: number) => Math.round(Math.min(1, Math.max(0, at)) * 1000) / 1000;

	/** A spot with `at` sends where the click was; a key press has no place, so somewhere. */
	function click(spot: Spot, event: MouseEvent) {
		if (!spot.at) {
			socket.send(spot.message);
			return;
		}
		const keyboard = event.detail === 0;
		socket.send({
			...spot.message,
			x: share(keyboard ? Math.random() : event.clientX / innerWidth),
			y: share(keyboard ? Math.random() : event.clientY / innerHeight)
		});
	}
</script>

<svelte:head>
	<title>mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="scene">
	<canvas bind:this={canvas}></canvas>
	{#each spots as spot (spot.key)}
		<button class:at={spot.at} style={place(spot.rect)} aria-label={tr(spot.label[0], spot.label[1])} onclick={(event) => click(spot, event)}></button>
	{/each}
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
		cursor: pointer;
		-webkit-tap-highlight-color: transparent;
	}

	button.at {
		cursor: default;
	}

	button:focus-visible {
		outline: 2px solid #ffc65c;
		outline-offset: -2px;
	}
</style>
