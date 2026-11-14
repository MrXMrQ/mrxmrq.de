<script lang="ts">
	import { tr } from '$lib/i18n';
	import MediaToggle from '../MediaToggle.svelte';
	import type { KinoConnection } from './connection.svelte';
	import { expectedPosition, needsSeek, PAUSED_TOLERANCE, syncText } from './sync';
	import type { PlayerState } from './types';
	import { createPlayer, errorText, loadYouTube, storeConsent, storedConsent, YT_STATE, type YTPlayer } from './youtube';

	/**
	 * The room's video. Nothing comes from YouTube before the visitor agrees. Then the player
	 * follows the room's playback state: it only ever *applies* the state (play, pause, seek), it
	 * never sends a command from its own events, so corrections can't loop back as host commands.
	 * Only the end of the video is passed on by the host's player (the room pauses there).
	 */
	let { conn }: { conn: KinoConnection } = $props();

	let consent = $state(false);
	let remember = $state(false);
	let phase = $state<'consent' | 'loading' | 'ready' | 'failed'>('consent');
	let error = $state<string | null>(null);
	let box = $state<HTMLDivElement>();
	let mount = $state<HTMLDivElement>();
	let player: YTPlayer | null = null;
	let ytState = $state<number>(YT_STATE.UNSTARTED);
	let drift = $state<number | null>(null);
	/** the browser refused to start with sound: playing muted, a button turns the sound on */
	let mutedByBrowser = $state(false);
	/** not even muted: a click on the video starts it */
	let needsClick = $state(false);
	let muted = $state(false);
	let volume = $state(100);

	let currentId = '';
	let cuedAt = 0;
	let lastSeek = 0;
	let playTried = 0;
	let described = '';
	let endedVersion = -1;
	let lastReport = { key: '', at: 0 };

	const pb = $derived(conn.playback);
	const video = $derived(pb?.video ?? null);
	const host = $derived(conn.isHost);
	/** the room plays but this player stands (starting, refused, ended early) */
	const standing = $derived(!!pb?.playing && ytState !== YT_STATE.PLAYING && ytState !== YT_STATE.BUFFERING);
	const sync = $derived(standing ? { text: needsClick ? tr('wartet auf Klick', 'waiting for a click') : tr('startet …', 'starting …'), tone: 'gold' } : syncText(reportState(), drift, true));

	$effect(() => {
		consent = storedConsent();
	});

	function agree() {
		consent = true;
		if (remember) storeConsent(true);
	}

	function withdraw() {
		storeConsent(false);
		consent = false;
		player?.destroy();
		player = null;
		currentId = '';
		phase = 'consent';
	}

	// the player is created once consent and a video are there
	$effect(() => {
		if (!consent || !video || player || !mount) return;
		const target = mount;
		const first = video.id;
		phase = 'loading';
		error = null;
		loadYouTube()
			.then((YT) => {
				if (!consent || player) return;
				const el = document.createElement('div');
				target.replaceChildren(el);
				player = createPlayer(YT, el, first, {
					onReady: () => {
						phase = 'ready';
						currentId = '';
						apply();
					},
					onStateChange: (event) => {
						ytState = event.data;
						if (event.data === YT_STATE.PLAYING) needsClick = false;
						describe();
						endOfVideo();
						report(true);
					},
					onError: (event) => {
						error = errorText(event.data);
						report(true, String(event.data));
					}
				});
			})
			.catch(() => {
				phase = 'failed';
				error = errorText('script');
				report(true, 'script');
			});
	});

	// every new state at once, and once a second against drift
	$effect(() => {
		void pb;
		apply();
	});

	$effect(() => {
		const timer = setInterval(() => {
			apply();
			report(false);
		}, 1000);
		return () => clearInterval(timer);
	});

	$effect(() => () => player?.destroy());

	function apply() {
		const state = conn.playback;
		if (!player || phase !== 'ready' || !state?.video) return;
		const now = performance.now();
		const expected = expectedPosition(state, conn.clock.now());
		if (currentId !== state.video.id) {
			currentId = state.video.id;
			error = null;
			mutedByBrowser = needsClick = false;
			cuedAt = expected;
			player.cueVideoById({ videoId: currentId, startSeconds: expected });
			lastSeek = now;
			return;
		}
		if (error) return;
		const st = player.getPlayerState();
		const actual = player.getCurrentTime();
		const duration = player.getDuration();
		const atEnd = duration > 0 && expected >= duration - 0.5;

		if (state.playing && !atEnd) {
			if (st !== YT_STATE.PLAYING && st !== YT_STATE.BUFFERING) {
				if (needsClick) return;
				if (playTried) {
					// it had its chance: the browser refuses, try muted, then by hand
					if (now - playTried >= 2500) autoplayCheck(now);
					return;
				}
				if (Math.abs(actual - expected) > PAUSED_TOLERANCE) player.seekTo(expected, true);
				player.playVideo();
				lastSeek = playTried = now;
				return;
			}
			playTried = 0;
			const d = needsSeek({ expected, actual, playing: true, buffering: st === YT_STATE.BUFFERING, sinceSeek: now - lastSeek });
			drift = d.drift;
			if (d.seek) {
				player.seekTo(expected, true);
				lastSeek = now;
			}
			return;
		}

		playTried = 0;
		if (st === YT_STATE.PLAYING || st === YT_STATE.BUFFERING) player.pauseVideo();
		if (st === YT_STATE.CUED || st === YT_STATE.UNSTARTED) {
			// seeking a cued video would start it: cue it again at the right place instead
			if (Math.abs(cuedAt - expected) > PAUSED_TOLERANCE) {
				cuedAt = expected;
				player.cueVideoById({ videoId: currentId, startSeconds: expected });
			}
			drift = 0;
			return;
		}
		const d = needsSeek({ expected, actual, playing: false, buffering: false, sinceSeek: now - lastSeek });
		drift = d.drift;
		if (d.seek && st !== YT_STATE.ENDED) {
			player.seekTo(expected, true);
			lastSeek = now;
		}
	}

	/** Browsers may refuse to start a video with sound before a click: then muted, then by hand. */
	function autoplayCheck(now: number) {
		if (!player) return;
		if (!player.isMuted()) {
			player.mute();
			mutedByBrowser = true;
			player.playVideo();
			playTried = now;
		} else {
			needsClick = true;
		}
	}

	function startByHand() {
		needsClick = false;
		playTried = 0;
		apply();
	}

	function soundOn() {
		player?.unMute();
		mutedByBrowser = false;
		muted = false;
	}

	function toggleMute() {
		if (!player) return;
		muted = !muted;
		if (muted) player.mute();
		else soundOn();
	}

	function setVolume(event: Event) {
		volume = Number((event.currentTarget as HTMLInputElement).value);
		player?.setVolume(volume);
		if (volume > 0 && muted) toggleMute();
	}

	function fullscreen() {
		if (document.fullscreenElement) document.exitFullscreen();
		else box?.requestFullscreen?.().catch(() => {});
	}

	/** The host's player tells the room the title and length (the others see the title before loading YouTube). */
	function describe() {
		if (!host || !player || !currentId || described === currentId) return;
		const duration = player.getDuration();
		const data = player.getVideoData();
		if (duration > 0 && data.video_id === currentId) {
			described = currentId;
			conn.describe(currentId, data.title ?? '', duration);
		}
	}

	/** At the end of the video the host's player pauses the room there (once per state). */
	function endOfVideo() {
		const state = conn.playback;
		if (!host || !player || !state?.playing || ytState !== YT_STATE.ENDED || endedVersion === state.version) return;
		endedVersion = state.version;
		conn.control('pause', player.getDuration());
	}

	function reportState(): PlayerState {
		if (!consent) return 'consent';
		if (error) return 'error';
		if (phase !== 'ready') return 'loading';
		if (mutedByBrowser || needsClick) return 'muted';
		if (ytState === YT_STATE.PLAYING) return 'playing';
		if (ytState === YT_STATE.BUFFERING) return 'buffering';
		if (ytState === YT_STATE.PAUSED || ytState === YT_STATE.ENDED) return 'paused';
		return 'ready';
	}

	/** the own state for the others' list: at once when it changed, otherwise every 5 s with the drift */
	function report(force: boolean, code: string | null = null) {
		const state = reportState();
		const key = `${state}|${code ?? ''}`;
		const now = performance.now();
		if (!force && key === lastReport.key && now - lastReport.at < 5000) return;
		lastReport = { key, at: now };
		conn.report(state, state === 'error' ? (code ?? 'video') : null, state === 'playing' ? drift : null);
	}

	$effect(() => {
		void consent;
		report(true);
	});
</script>

<div class="screen" bind:this={box}>
	<div class="mount" bind:this={mount} class:hidden={!consent || !video}></div>
	<!-- the room steers the video: clicks on it would only pause one player -->
	<div class="shield" aria-hidden="true"></div>

	{#if !video}
		<div class="card">
			<p class="h">{tr('Noch kein Video', 'No video yet')}</p>
			<p>{host ? tr('Füg unten einen YouTube-Link ein.', 'Paste a YouTube link below.') : tr('Der Host wählt gleich eins aus.', 'The host will choose one in a moment.')}</p>
		</div>
	{:else if !consent}
		<div class="card consent">
			<p class="h">{tr('Video von YouTube', 'Video from YouTube')}</p>
			{#if video.title}<p class="title">„{video.title}“</p>{/if}
			<p class="small">
				{tr(
					'Das Video kommt von YouTube (Google). Erst wenn du es lädst, verbindet sich dein Browser mit YouTube; dabei erhält Google deine IP-Adresse und kann Daten in deinem Browser speichern. Mehr in der',
					'The video comes from YouTube (Google). Only when you load it does your browser connect to YouTube; Google then gets your IP address and can store data in your browser. More in the'
				)}
				<a href="/datenschutz/#pixel-kino">{tr('Datenschutzerklärung', 'privacy policy (German)')}</a>.
			</p>
			<label class="check remember"><input type="checkbox" bind:checked={remember} /> {tr('Auf diesem Gerät merken', 'Remember on this device')}</label>
			<button class="btn" data-tone="lava" type="button" onclick={agree}>{tr('YouTube laden', 'Load YouTube')}</button>
			<p class="small soft">{tr('Ohne YouTube bleibst du im Raum und kannst chatten.', 'Without YouTube you stay in the room and can chat.')}</p>
		</div>
	{:else if error}
		<div class="card problem" role="alert">
			<p class="h">{tr('Geht hier nicht', 'Doesn’t work here')}</p>
			<p>{error}</p>
			<p class="small soft">{tr('Du bleibst im Raum', 'You stay in the room')}{host ? tr('; wähl ein anderes Video', '; choose another video') : ''}.</p>
		</div>
	{:else if phase !== 'ready'}
		<div class="card"><p class="h">{tr('YouTube lädt …', 'YouTube is loading …')}</p></div>
	{:else if needsClick}
		<button class="card start" type="button" onclick={startByHand}>
			<span class="h">▶ {tr('Mitschauen', 'Watch along')}</span>
			<span class="small">{tr('Dein Browser startet Videos erst nach einem Klick.', 'Your browser only starts videos after a click.')}</span>
		</button>
	{/if}
</div>

<div class="bar">
	{#if video && consent && phase === 'ready' && !error}
		<span class="chip sync" data-tone={sync.tone} title={drift === null
						? tr('Abstand zum Raum', 'Offset from the room')
						: `${tr('Abstand zum Raum', 'Offset from the room')}: ${drift >= 0 ? '+' : '−'}${Math.abs(drift).toFixed(2)} s`}>
			<span class="dot" style:--dot="var(--tone)"></span>{ytState === YT_STATE.BUFFERING ? 'puffert' : sync.text}
		</span>
		{#if mutedByBrowser}
			<button class="btn small" data-tone="gold" type="button" onclick={soundOn}>{tr('Ton einschalten', 'Turn sound on')}</button>
		{:else}
			<MediaToggle kind="sound" on={!muted} onclick={toggleMute} />
			<label class="volume">
				<span class="visually-hidden">{tr('Lautstärke', 'Volume')}</span>
				<input type="range" min="0" max="100" step="5" value={volume} oninput={setVolume} />
			</label>
		{/if}
		<button class="btn small" type="button" onclick={fullscreen}>{tr('Vollbild', 'Full screen')}</button>
		<button class="btn small" type="button" title={tr('Sofort auf den Stand des Raums springen', 'Jump to the room’s position right away')} onclick={() => { lastSeek = 0; drift = null; apply(); }}>Sync</button>
	{/if}
	{#if consent}
		<button class="link" type="button" onclick={withdraw}>{tr('YouTube ausschalten', 'Turn YouTube off')}</button>
	{/if}
</div>

<style>
	.screen {
		position: relative;
		width: min(100%, calc(var(--room, 70vh) * 16 / 9));
		aspect-ratio: 16 / 9;
		margin-inline: auto;
		background: #0e0c0b;
		box-shadow: var(--outline), var(--drop);
		margin-bottom: calc(var(--px) * 3);
		overflow: hidden;
	}

	.screen:fullscreen {
		width: 100%;
		height: 100%;
		box-shadow: none;
	}

	.mount,
	.mount :global(iframe) {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		border: 0;
	}

	.hidden {
		visibility: hidden;
	}

	.shield {
		position: absolute;
		inset: 0;
	}

	.card {
		position: absolute;
		inset: 50% auto auto 50%;
		translate: -50% -50%;
		display: grid;
		gap: 10px;
		justify-items: center;
		width: min(88%, 480px);
		padding: 22px;
		text-align: center;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
		border: 0;
		font: inherit;
	}

	.card p {
		margin: 0;
	}

	.h {
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 24px;
		text-transform: uppercase;
	}

	.title {
		font-weight: 800;
		overflow-wrap: anywhere;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
	}

	.soft {
		color: var(--ink-soft);
	}

	.remember {
		font-size: 0.9rem;
	}

	.card .btn {
		margin-block: 4px 0;
	}

	.problem {
		box-shadow: var(--outline), var(--drop), inset 0 4px 0 var(--redstone);
	}

	.start {
		cursor: pointer;
	}

	@media (max-width: 560px) {
		.card {
			gap: 6px;
			padding: 12px;
		}

		.consent .small {
			display: none;
		}
	}

	.bar {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 6px 8px;
		width: min(100%, calc(var(--room, 70vh) * 16 / 9));
		margin: 0 auto;
	}

	.bar .btn {
		margin-block: 0;
	}

	.sync {
		font-weight: 800;
	}

	.volume input {
		width: 110px;
		accent-color: var(--ink);
	}

	.link {
		margin-left: auto;
		padding: 0;
		border: 0;
		background: none;
		color: inherit;
		opacity: 0.75;
		font: inherit;
		font-size: 0.85rem;
		font-weight: 700;
		text-decoration: underline;
		cursor: pointer;
	}
</style>
