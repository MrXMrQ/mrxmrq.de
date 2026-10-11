<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';

	const links = [
		{ href: resolve('/'), label: 'Portfolio', match: (p: string) => p === '/' },
		{ href: resolve('/games/'), label: 'Game Download', match: (p: string) => p.startsWith('/games') },
		{ href: resolve('/minecraft/'), label: 'Minecraft', match: (p: string) => p.startsWith('/minecraft') }
	];
</script>

<header>
	<div class="wrap bar">
		<a class="brand" href={resolve('/')}>
			<img src="/favicon.svg" alt="" width="26" height="26" />
			<span>mrxmrq</span>
		</a>

		<nav aria-label="Hauptnavigation">
			<ul>
				{#each links as link (link.href)}
					<li>
						<a href={link.href} aria-current={link.match(page.url.pathname) ? 'page' : undefined}>
							{link.label}
						</a>
					</li>
				{/each}
			</ul>
		</nav>
	</div>
</header>

<style>
	header {
		position: sticky;
		top: 0;
		z-index: 10;
		background: color-mix(in srgb, var(--paper) 82%, transparent);
		backdrop-filter: blur(10px) saturate(1.2);
		-webkit-backdrop-filter: blur(10px) saturate(1.2);
		box-shadow: 0 2px 0 0 var(--ink);
		view-transition-name: site-header;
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
		font-size: 1.2rem;
		text-decoration: none;
	}

	.brand img {
		image-rendering: pixelated;
		transition: transform var(--fast) var(--ease);
	}

	.brand:hover img {
		transform: rotate(-8deg) scale(1.08);
	}

	nav {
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
		font-size: 0.8rem;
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

	@media (max-width: 560px) {
		.bar {
			justify-content: center;
		}
	}
</style>
