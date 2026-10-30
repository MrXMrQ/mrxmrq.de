import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

// The inline script of app.html (theme and language before the first paint) as a CSP hash, taken
// from the file itself so it can't go stale. SvelteKit hashes its own inline scripts.
const inlineScripts = [...readFileSync('src/app.html', 'utf8').matchAll(/<script>([\s\S]*?)<\/script>/g)].map(
	([, script]) => `sha256-${createHash('sha256').update(script).digest('base64')}` as const
);

export default defineConfig({
	// development: the accounts API runs separately (npm run api:dev); it also answers the short
	// links under /s/ (dead ones as JSON here, nginx shows the status pages in production)
	server: {
		// keep the Host header: the API compares it with Origin, like behind nginx
		proxy: {
			'/api': { target: 'http://127.0.0.1:3000', changeOrigin: false, ws: true },
			'/s/': { target: 'http://127.0.0.1:3000', changeOrigin: false }
		}
	},
	plugins: [
		sveltekit({
			adapter: adapter({
				pages: 'build',
				assets: 'build',
				// the site's own 404 page (nginx: error_page 404); it renders in the browser
				fallback: '404.html',
				precompress: false,
				strict: true
			}),
			// absolute asset paths (/_app/…): nginx shows the Pixel-Link status pages under any
			// /s/… address, where relative ones would point into the wrong folder
			paths: { relative: false },
			// written into every prerendered page as a meta tag (a static site has no headers per
			// page); Pixel-Kino needs YouTube, downloads and the QR code need blobs. Inline styles
			// stay allowed: Svelte's `style:` directives are style attributes.
			csp: {
				mode: 'hash',
				directives: {
					'default-src': ['self'],
					'script-src': ['self', ...inlineScripts, 'https://www.youtube.com'],
					'style-src': ['self', 'unsafe-inline'],
					'img-src': ['self', 'data:', 'blob:'],
					'font-src': ['self'],
					'media-src': ['self', 'blob:'],
					'connect-src': ['self', 'wss://mrxmrq.de'],
					'frame-src': ['https://www.youtube-nocookie.com'],
					'object-src': ['none'],
					'base-uri': ['self'],
					'form-action': ['self']
				}
			},
			prerender: {
				entries: ['*', '/sitemap.xml'],
				// routes/games/[game] serves the "kommt bald" page of planned games: without one
				// it has nothing to render, which is fine; any other unseen route is a mistake
				handleUnseenRoutes: ({ routes, message }) => {
					if (routes.some((id) => id !== '/games/[game]')) throw new Error(message);
				}
			}
		})
	]
});