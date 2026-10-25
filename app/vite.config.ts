import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	// development: the accounts API runs separately (npm run api:dev)
	server: {
		// keep the Host header: the API compares it with Origin, like behind nginx
		proxy: { '/api': { target: 'http://127.0.0.1:3000', changeOrigin: false } }
	},
	plugins: [
		sveltekit({
			adapter: adapter({
				pages: 'build',
				assets: 'build',
				fallback: undefined,
				precompress: false,
				strict: true
			})
		})
	]
});