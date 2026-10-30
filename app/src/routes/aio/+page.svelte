<script lang="ts">
	import { onMount } from 'svelte';
	import { Campfire } from '$lib/aio/campfire';
	import { Ships } from '$lib/aio/ships';
	import { Space } from '$lib/aio/space';
	import { cheatCode, SCENE_VERSION, type Hooks, type Message, type Rect, type SceneEvent, type SceneState, type Spot, type World, type WorldName } from '$lib/aio/world';
	import { GameSocket } from '$lib/games/socket.svelte';
	import { tr } from '$lib/i18n';

	const MOVE_MS = 100;
	const FLASH_MS = 350;

	// A little secret: no link leads here, on purpose. See docs/aio.md.
	let canvas: HTMLCanvasElement;
	let stage: World;
	let shown: WorldName = 'space';
	let scene: SceneState = { fire: 45, burn: 0, snow: false, world: 'space' };
	let socket: GameSocket;
	let moved = 0;
	const ships = new Ships();
	let spots = $state<Spot[]>([]);
	let flash = $state(false);

	function enter(world: WorldName, hooks: Hooks) {
		stage?.stop();
		stage = world === 'space' ? new Space(canvas, hooks) : new Campfire(canvas, hooks);
		shown = world;
		stage.setState(scene);
		stage.start();
	}

	onMount(() => {
		const hooks: Hooks = {
			spots: (next) => (spots = next),
			send: (message) => socket.send(message),
			ships,
			calm: matchMedia('(prefers-reduced-motion: reduce)').matches
		};
		let travelling = false;

		function travel(world: WorldName) {
			if (travelling || world === shown) return;
			travelling = true;
			setTimeout(() => {
				flash = true;
				setTimeout(() => {
					enter(world, hooks);
					flash = false;
					travelling = false;
					travel(scene.world);
				}, FLASH_MS);
			}, stage.leave());
		}

		socket = new GameSocket('/api/aio/ws/scene');
		socket.onMessage = (msg) => {
			if (msg.type === 'state') {
				if (msg.scene !== SCENE_VERSION) setTimeout(() => location.reload(), 3000);
				if (typeof msg.you === 'number') ships.you = msg.you;
				scene = { fire: Number(msg.fire), burn: Number(msg.burn), snow: !!msg.snow, world: msg.world === 'campfire' ? 'campfire' : 'space' };
				stage.setState(scene);
				travel(scene.world);
			} else if (msg.type === 'event') {
				stage.event(msg as unknown as SceneEvent);
			} else if (msg.type === 'ships') {
				ships.receive(msg.ships as [number, number, number][]);
			}
		};
		enter('space', hooks);
		socket.connect();

		const resize = () => stage.resize();
		const cheat = cheatCode();
		const key = (event: KeyboardEvent) => {
			if (cheat(event.key)) socket.send({ type: 'rainbow' });
		};
		addEventListener('resize', resize);
		addEventListener('pointermove', move);
		addEventListener('pointerdown', move);
		addEventListener('keydown', key);
		return () => {
			removeEventListener('resize', resize);
			removeEventListener('pointermove', move);
			removeEventListener('pointerdown', move);
			removeEventListener('keydown', key);
			stage.stop();
			socket.disconnect();
		};
	});

	/** Your ship follows the pointer at once, the others get to see it ten times a second. */
	function move(event: PointerEvent) {
		const x = Math.min(1, Math.max(0, event.clientX / innerWidth));
		const y = Math.min(1, Math.max(0, event.clientY / innerHeight));
		ships.own(x, y);
		const now = performance.now();
		if (now - moved < MOVE_MS) return;
		moved = now;
		socket.send({ type: 'move', x: Math.round(x * 1000) / 1000, y: Math.round(y * 1000) / 1000 });
	}

	const place = (rect: Rect) => `left:${rect.x}%;top:${rect.y}%;width:${rect.w}%;height:${rect.h}%`;

	/** Everything that isn't a spot: the world decides. A key press has no place, so somewhere. */
	function click(event: MouseEvent) {
		const keyboard = event.detail === 0;
		const message: Message = stage.pick(keyboard ? Math.random() : event.clientX / innerWidth, keyboard ? Math.random() : event.clientY / innerHeight);
		socket.send(message);
	}
</script>

<svelte:head>
	<title>mrxmrq</title>
	<meta name="robots" content="noindex" />
</svelte:head>

<div class="scene">
	<canvas bind:this={canvas}></canvas>
	<button class="sky" aria-label={tr('Etwas in den Himmel schicken', 'Send something into the sky')} onclick={click}></button>
	{#each spots as spot (spot.key)}
		<button class="spot" style={place(spot.rect)} aria-label={tr(spot.label[0], spot.label[1])} onclick={() => socket.send(spot.message)}></button>
	{/each}
	<div class="flash" class:on={flash}></div>
</div>

<style>
	.scene {
		position: fixed;
		inset: 0;
		overflow: hidden;
		background: #04050d;
		touch-action: none;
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
		cursor: none;
	}

	.spot {
		cursor: none;
	}

	button:focus-visible {
		outline: 2px solid #ffc65c;
		outline-offset: -2px;
	}

	.flash {
		position: absolute;
		inset: 0;
		background: #fff;
		opacity: 0;
		pointer-events: none;
		transition: opacity 0.35s ease-out;
	}

	.flash.on {
		opacity: 1;
	}
</style>
