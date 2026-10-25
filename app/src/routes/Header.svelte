<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { onMount } from 'svelte';
	import logo from '$lib/assets/logo.svg';

	const links = [
		{ href: resolve('/'), label: 'Portfolio', match: (p: string) => p === '/' },
		{ href: resolve('/games/'), label: 'Game Download', short: 'Games', match: (p: string) => p.startsWith('/games') },
		{ href: resolve('/minecraft/'), label: 'Minecraft', match: (p: string) => p.startsWith('/minecraft') }
	];

	// Theme: the saved choice (set in app.html) or the system preference
	let dark = $state(false);

	onMount(() => {
		const saved = document.documentElement.dataset.theme;
		dark = saved ? saved === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
	});

	function toggleTheme() {
		const apply = () => {
			dark = !dark;
			const theme = dark ? 'dark' : 'light';
			document.documentElement.dataset.theme = theme;
			try {
				localStorage.setItem('theme', theme);
			} catch {
				// private mode: theme still applies for this page view
			}
		};
		if (document.startViewTransition && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
			document.startViewTransition(apply);
		} else {
			apply();
		}
	}
</script>

<header>
	<div class="wrap bar">
		<a class="brand" href={resolve('/')}>
			<img src={logo} alt="" width="26" height="26" />
			<span>mrxmrq</span>
		</a>

		<nav aria-label="Hauptnavigation">
			<ul>
				{#each links as link (link.href)}
					<li>
						<a href={link.href} aria-current={link.match(page.url.pathname) ? 'page' : undefined}>
							{#if link.short}
								<span class="full">{link.label}</span><span class="short" aria-hidden="true">{link.short}</span>
							{:else}
								{link.label}
							{/if}
						</a>
					</li>
				{/each}
			</ul>
		</nav>

		<button
			class="theme"
			onclick={toggleTheme}
			aria-label={dark ? 'Helles Design' : 'Dunkles Design'}
			title={dark ? 'Helles Design' : 'Dunkles Design'}
		>
			<svg viewBox="0 0 8 8" width="16" height="16" shape-rendering="crispEdges" aria-hidden="true">
				{#if dark}
					<!-- pixel sun -->
					<path fill="currentColor" d="M3 0h2v1H3zM3 7h2v1H3zM0 3h1v2H0zM7 3h1v2H7zM1 1h1v1H1zM6 1h1v1H6zM1 6h1v1H1zM6 6h1v1H6zM2 2h4v4H2z" />
				{:else}
					<!-- pixel moon -->
					<path fill="currentColor" d="M3 0h3v1H3zM2 1h1v1H2zM1 2h1v4H1zM2 6h1v1H2zM3 7h3v1H3zM6 6h1v1H6zM5 5h1v1H5zM4 4h1v1H4zM3 2h1v2H3zM4 1h1v1H4z" />
				{/if}
			</svg>
		</button>
	</div>
	<!-- reading progress, driven by the scroll position (where supported) -->
	<span class="progress" aria-hidden="true"></span>
</header>

<style>
	header {
		position: sticky;
		top: 0;
		z-index: 10;
		background: color-mix(in srgb, var(--paper) 82%, transparent);
		backdrop-filter: blur(10px) saturate(1.2);
		-webkit-backdrop-filter: blur(10px) saturate(1.2);
		box-shadow: 0 2px 0 0 var(--line);
		view-transition-name: site-header;
	}

	.progress {
		display: none;
	}

	@supports (animation-timeline: scroll()) {
		.progress {
			position: absolute;
			inset: auto 0 -4px;
			display: block;
			height: 4px;
			background: linear-gradient(90deg, var(--grass), var(--emerald), var(--diamond), var(--amethyst), var(--pink));
			transform-origin: left;
			animation: progress linear both;
			animation-timeline: scroll(root);
		}

		@keyframes progress {
			from {
				transform: scaleX(0);
			}
		}
	}

	.bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px 16px;
		min-height: 64px;
		flex-wrap: wrap;
		padding-block: 8px;
	}

	.brand {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		font-family: var(--font-display);
		font-size: var(--pix-3);
		line-height: 28px;
		text-decoration: none;
	}

	.brand img {
		image-rendering: pixelated;
		transition: transform var(--fast) var(--ease);
	}

	.brand:hover img {
		transform: translateY(-2px);
	}

	nav {
		margin-left: auto;
		max-width: 100%;
		overflow-x: auto;
		scrollbar-width: none;
	}

	ul {
		display: flex;
		gap: 2px;
		margin: 0;
		padding: 4px;
		list-style: none;
		background: var(--paper-2);
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	nav a {
		display: block;
		padding: 6px 12px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-decoration: none;
		white-space: nowrap;
		transition:
			background var(--fast) var(--ease),
			color var(--fast) var(--ease);
	}

	nav a:hover {
		background: var(--white);
	}

	nav a[aria-current='page'] {
		background: var(--ink);
		color: var(--paper);
	}

	.short {
		display: none;
	}

	.theme {
		display: grid;
		place-items: center;
		width: 38px;
		height: 38px;
		flex: none;
		border: 0;
		padding: 0;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		cursor: pointer;
		transition:
			background var(--fast) var(--ease),
			transform var(--fast) var(--ease);
	}

	.theme:hover {
		background: var(--white);
		transform: translateY(-2px);
	}

	/* Phone: logo + theme toggle in the first row, navigation below */
	@media (max-width: 560px) {
		.brand {
			order: 1;
		}

		.theme {
			order: 2;
			margin-left: auto;
		}

		nav {
			order: 3;
			flex-basis: 100%;
			margin-left: 0;
		}

		nav ul {
			justify-content: center;
		}

		/* the full labels do not fit next to each other on phones */
		.full {
			position: absolute;
			width: 1px;
			height: 1px;
			overflow: hidden;
			clip: rect(0 0 0 0);
			white-space: nowrap;
		}

		.short {
			display: inline;
		}
	}
</style>
