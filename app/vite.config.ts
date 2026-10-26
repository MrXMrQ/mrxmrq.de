import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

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
				fallback: undefined,
				precompress: false,
				strict: true
			}),
			// absolute asset paths (/_app/…): nginx shows the Pixel-Link status pages under any
			// /s/… address, where relative ones would point into the wrong folder
			paths: { relative: false },
			prerender: {
				// routes/games/[game] serves the "kommt bald" page of planned games: without one
				// it has nothing to render, which is fine; any other unseen route is a mistake
				handleUnseenRoutes: ({ routes, message }) => {
					if (routes.some((id) => id !== '/games/[game]')) throw new Error(message);
				}
			}
		})
	]
});