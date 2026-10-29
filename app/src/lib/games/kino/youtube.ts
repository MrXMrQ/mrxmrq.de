/**
 * YouTube's IFrame Player API, loaded only after the visitor agreed (two-click solution: before
 * that, no request goes to Google). The player itself comes from youtube-nocookie.com. Nothing
 * here bypasses YouTube's rules: videos whose owners forbid embedding show YouTube's refusal.
 */

import { tr } from '../../i18n.ts';

export const CONSENT_KEY = 'kino:youtube';

/** The part of the API this site uses. */
export interface YTPlayer {
	playVideo(): void;
	pauseVideo(): void;
	seekTo(seconds: number, allowSeekAhead: boolean): void;
	cueVideoById(options: { videoId: string; startSeconds?: number }): void;
	getCurrentTime(): number;
	getDuration(): number;
	getPlayerState(): number;
	getVideoData(): { video_id?: string; title?: string };
	mute(): void;
	unMute(): void;
	isMuted(): boolean;
	setVolume(volume: number): void;
	destroy(): void;
}

interface YTNamespace {
	Player: new (
		element: HTMLElement,
		options: {
			host?: string;
			videoId?: string;
			width?: string;
			height?: string;
			playerVars?: Record<string, string | number>;
			events?: {
				onReady?: () => void;
				onStateChange?: (event: { data: number }) => void;
				onError?: (event: { data: number }) => void;
			};
		}
	) => YTPlayer;
}

declare global {
	interface Window {
		YT?: YTNamespace;
		onYouTubeIframeAPIReady?: () => void;
	}
}

/** YT.PlayerState */
export const YT_STATE = { UNSTARTED: -1, ENDED: 0, PLAYING: 1, PAUSED: 2, BUFFERING: 3, CUED: 5 } as const;

let loading: Promise<YTNamespace> | null = null;

export function loadYouTube(): Promise<YTNamespace> {
	if (window.YT?.Player) return Promise.resolve(window.YT);
	loading ??= new Promise((resolve, reject) => {
		const before = window.onYouTubeIframeAPIReady;
		window.onYouTubeIframeAPIReady = () => {
			before?.();
			if (window.YT) resolve(window.YT);
		};
		const script = Object.assign(document.createElement('script'), { src: 'https://www.youtube.com/iframe_api', async: true });
		script.onerror = () => {
			loading = null;
			script.remove();
			reject(new Error('youtube'));
		};
		document.head.append(script);
	});
	return loading;
}

export function createPlayer(YT: YTNamespace, element: HTMLElement, videoId: string, events: NonNullable<ConstructorParameters<YTNamespace['Player']>[1]['events']>): YTPlayer {
	return new YT.Player(element, {
		host: 'https://www.youtube-nocookie.com',
		videoId,
		width: '100%',
		height: '100%',
		playerVars: {
			// the room steers: no own controls, no keyboard, no suggestions of other channels at the end
			controls: 0,
			disablekb: 1,
			rel: 0,
			playsinline: 1,
			iv_load_policy: 3,
			fs: 0,
			origin: location.origin
		},
		events
	});
}

/** YouTube's error codes (onError) as text for the room. */
export function errorText(code: string | number | null): string {
	switch (String(code)) {
		case '2':
			return tr('Dieser Link führt zu keinem gültigen Video.', 'This link doesn’t lead to a valid video.');
		case '5':
			return tr('Dein Browser kann dieses Video nicht abspielen.', 'Your browser can’t play this video.');
		case '100':
			return tr('Das Video gibt es nicht (mehr) oder es ist privat.', 'The video doesn’t exist (anymore) or is private.');
		case '101':
		case '150':
			return tr('Wer das Video hochgeladen hat, erlaubt das Abspielen auf anderen Seiten nicht.', 'The uploader doesn’t allow playing it on other sites.');
		case '153':
			return tr('YouTube hat den Player abgelehnt. Lade die Seite neu.', 'YouTube refused the player. Reload the page.');
		case 'script':
			return tr('YouTube ist gerade nicht erreichbar (oder ein Blocker verhindert es).', 'YouTube can’t be reached right now (or a blocker prevents it).');
		default:
			return tr('Das Video lässt sich gerade nicht abspielen.', 'The video can’t be played right now.');
	}
}

export function storedConsent(): boolean {
	try {
		return localStorage.getItem(CONSENT_KEY) === '1';
	} catch {
		return false;
	}
}

export function storeConsent(on: boolean) {
	try {
		if (on) localStorage.setItem(CONSENT_KEY, '1');
		else localStorage.removeItem(CONSENT_KEY);
	} catch {
		// private mode: the consent lasts for this page
	}
}
