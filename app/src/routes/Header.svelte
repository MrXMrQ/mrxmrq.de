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
			<img src="/favicon.svg" alt="" width="28" height="28" />
			<span>mrxmrq</span>
		</a>

		<nav aria-label="Hauptnavigation">
			<ul>
				{#each links as link (link.href)}
					<li>
						<a
							href={link.href}
							aria-current={link.match(page.url.pathname) ? 'page' : undefined}
						>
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
		background: var(--paper);
		box-shadow: 0 var(--px) 0 0 var(--ink);
		position: sticky;
		top: 0;
		z-index: 10;
	}

	.bar {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 16px;
		min-height: 68px;
		flex-wrap: wrap;
		padding-block: 10px;
	}

	.brand {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		font-family: var(--font-display);
		font-size: 1.3rem;
		text-decoration: none;
	}

	.brand img {
		image-rendering: pixelated;
	}

	nav {
		max-width: 100%;
		overflow-x: auto;
	}

	ul {
		display: flex;
		gap: 4px;
		margin: 0;
		padding: var(--px);
		list-style: none;
	}

	nav a {
		display: block;
		padding: 8px 12px;
		font-family: var(--font-display);
		font-size: 0.85rem;
		text-decoration: none;
		white-space: nowrap;
	}

	nav a:hover {
		background: var(--paper-2);
	}

	nav a[aria-current='page'] {
		background: var(--grass);
		box-shadow: var(--outline);
	}

	@media (max-width: 560px) {
		.bar {
			justify-content: center;
		}
	}
</style>
