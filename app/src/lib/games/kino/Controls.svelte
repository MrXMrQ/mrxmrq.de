<script lang="ts">
	import { tr } from '$lib/i18n';
	import type { KinoConnection } from './connection.svelte';
	import { expectedPosition, timeText } from './sync';

	/**
	 * Time and progress of the room's video for everyone; for the host the controls: start, play
	 * and pause, seeking, ±10 s and a new video. Every button sends one command on the playback
	 * version shown; the room's answer moves all players (also the host's own).
	 */
	let { conn }: { conn: KinoConnection } = $props();

	let now = $state(0);
	let dragging = $state<number | null>(null);
	let url = $state('');
	let urlError = $state<string | null>(null);

	const pb = $derived(conn.playback);
	const video = $derived(pb?.video ?? null);
	const host = $derived(conn.isHost);
	const duration = $derived(video?.duration ?? null);
	const position = $derived(pb && now ? expectedPosition(pb, conn.clock.now()) : 0);
	const waiting = $derived(conn.room?.room.status === 'waiting');

	$effect(() => {
		now = performance.now();
		const timer = setInterval(() => (now = performance.now()), 250);
		return () => clearInterval(timer);
	});

	// a link was sent: the room's new video clears the field, a refusal (an error of the socket) shows at it
	let sentUrl = false;
	let shownVersion = -1;
	$effect(() => {
		const v = pb?.version ?? -1;
		if (v === shownVersion) return;
		shownVersion = v;
		if (sentUrl) {
			sentUrl = false;
			url = '';
			urlError = null;
		}
	});
	$effect(() => {
		const err = conn.error;
		if (err && sentUrl) {
			urlError = err;
			sentUrl = false;
		}
	});

	function setVideo(event: SubmitEvent) {
		event.preventDefault();
		if (!url.trim()) return;
		urlError = null;
		sentUrl = true;
		conn.video(url.trim());
	}

	function skip(seconds: number) {
		const target = Math.max(0, duration ? Math.min(duration, position + seconds) : position + seconds);
		conn.control('seek', target);
	}

	function commitSeek(event: Event) {
		const value = Number((event.currentTarget as HTMLInputElement).value);
		dragging = null;
		conn.control('seek', value);
	}
</script>

<div class="controls" class:host>
	<div class="timeline">
		<span class="time num">{timeText(dragging ?? position)}</span>
		{#if host && duration}
			<input
				class="seek"
				type="range"
				min="0"
				max={duration}
				step="1"
				value={dragging ?? position}
				aria-label={tr('Spulen', 'Seek')}
				disabled={!video}
				oninput={(e) => (dragging = Number(e.currentTarget.value))}
				onchange={commitSeek}
			/>
		{:else}
			<span class="track" aria-hidden="true"><span style:--p={duration ? position / duration : 0}></span></span>
		{/if}
		<span class="time num">{duration ? timeText(duration) : '–:––'}</span>
	</div>

	{#if host}
		<div class="buttons">
			{#if pb?.playing}
				<button class="btn" data-tone="lava" type="button" onclick={() => conn.control('pause')}>Pause</button>
			{:else}
				<button class="btn" data-tone="grass" type="button" disabled={!video} onclick={() => conn.control('play')}>
					{waiting ? tr('Vorstellung starten', 'Start the show') : tr('Abspielen', 'Play')}
				</button>
			{/if}
			<button class="btn small" type="button" disabled={!video} onclick={() => skip(-10)} aria-label={tr('10 Sekunden zurück', '10 seconds back')}>−10 s</button>
			<button class="btn small" type="button" disabled={!video} onclick={() => skip(10)} aria-label={tr('10 Sekunden vor', '10 seconds ahead')}>+10 s</button>
			<button class="btn small" type="button" disabled={!video} onclick={() => conn.control('seek', 0)}>{tr('Von vorn', 'From the start')}</button>
		</div>

		<form class="url" onsubmit={setVideo}>
			<label>
				<span class="visually-hidden">{tr('YouTube-Link', 'YouTube link')}</span>
				<input
					class="input"
					type="text"
					inputmode="url"
					spellcheck="false"
					autocomplete="off"
					maxlength="500"
					placeholder={tr('YouTube-Link, z. B. https://youtu.be/…', 'YouTube link, e.g. https://youtu.be/…')}
					bind:value={url}
					aria-invalid={!!urlError}
				/>
			</label>
			<button class="btn small" type="submit" disabled={!url.trim()}>{video ? tr('Video wechseln', 'Change video') : tr('Video wählen', 'Choose video')}</button>
			{#if urlError}<p class="error" role="alert">{urlError}</p>{/if}
		</form>
	{:else}
		<p class="follow soft">
			{#if !video}
				{tr('Der Host wählt gleich ein Video.', 'The host will choose a video in a moment.')}
			{:else if waiting}
				{tr('Die Vorstellung beginnt, sobald der Host startet.', 'The show begins as soon as the host starts.')}
			{:else}
				{tr('Der Host steuert, dein Player folgt ihm.', 'The host is in control, your player follows.')}
			{/if}
		</p>
	{/if}
</div>

<style>
	.controls {
		display: grid;
		gap: 12px;
		width: min(100%, calc(var(--room, 70vh) * 16 / 9));
		margin: 0 auto;
	}

	.timeline {
		display: flex;
		align-items: center;
		gap: 12px;
	}

	.time {
		min-width: 4.5ch;
	}

	.seek {
		flex: 1;
		accent-color: var(--lava);
	}

	.track {
		flex: 1;
		height: 10px;
		background: var(--white);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.track span {
		display: block;
		height: 100%;
		width: calc(var(--p) * 100%);
		background: var(--lava);
	}

	.buttons,
	.url {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 4px 6px;
	}

	.buttons .btn,
	.url .btn {
		margin-block: 0;
	}

	.btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}

	.url label {
		flex: 1 1 260px;
	}

	.url .input {
		width: calc(100% - var(--px) * 2);
	}

	.input[aria-invalid='true'] {
		box-shadow: var(--outline), 0 0 0 calc(var(--px) + 3px) var(--redstone);
	}

	.error {
		flex-basis: 100%;
		margin: 0;
		padding: 8px 12px;
		font-weight: 700;
		background: color-mix(in srgb, var(--redstone) 18%, var(--white));
		color: var(--ink);
		box-shadow: inset 4px 0 0 var(--redstone);
	}

	.follow {
		margin: 0;
		font-weight: 650;
	}
</style>
