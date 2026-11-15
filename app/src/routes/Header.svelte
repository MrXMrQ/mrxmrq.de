<script lang="ts">
	import { afterNavigate } from '$app/navigation';
	import { page } from '$app/state';
	import { onMount } from 'svelte';
	import logo from '$lib/assets/logo.svg';
	import { account } from '$lib/account.svelte';
	import { i18n, setLang, tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { ACCOUNT, SECTIONS, sectionOf } from '$lib/nav';
	import ScrollArrows from '$lib/components/ScrollArrows.svelte';
	import CoinPill from '$lib/gamecenter/CoinPill.svelte';

	const current = $derived(sectionOf(page.url.pathname));
	const isCurrent = (href: string) => page.url.pathname === href;

	// ----- submenus: open on hover (mouse) or with the caret button (keyboard, touch) -----
	let open = $state<string | null>(null);
	// after a click in a menu the pointer is still over it: keep that one shut until it leaves
	let rest = $state<string | null>(null);

	// Phones: the tabs scroll sideways and the last ones may sit outside the strip. Keep the
	// current one in view; only the strip scrolls, never the page.
	let strip = $state<HTMLElement>();
	// the strip fades out at the edge that has more, so the tabs behind it can be guessed
	let more = $state({ left: false, right: false });
	function measure() {
		if (strip) more = { left: strip.scrollLeft > 1, right: strip.scrollLeft + strip.clientWidth < strip.scrollWidth - 1 };
	}

	function showCurrentTab() {
		const tab = strip?.querySelector<HTMLElement>('.tab.active');
		if (!strip || !tab || strip.scrollWidth <= strip.clientWidth) return;
		const left = tab.getBoundingClientRect().left - strip.getBoundingClientRect().left + strip.scrollLeft;
		if (left < strip.scrollLeft || left + tab.offsetWidth > strip.scrollLeft + strip.clientWidth) {
			strip.scrollLeft = left - (strip.clientWidth - tab.offsetWidth) / 2;
		}
	}

	$effect(() => {
		if (!strip) return;
		const observer = new ResizeObserver(measure);
		observer.observe(strip);
		return () => observer.disconnect();
	});

	// Above phone width the tabs share the row with the logo and the buttons while they fit. The
	// pixel font is larger on scaled screens (app.html) and German tabs are longer, so it is
	// measured: when the row is too long for the bar's --wrap but the window has the room, the bar
	// grows; only when the window is too narrow do the tabs get their own row. The media queries
	// below guess that from the width for the first paint. layout.css gives the taller header its
	// --header-h.
	let header = $state<HTMLElement>();
	let bar = $state<HTMLElement>();
	function fit() {
		if (!header || !bar) return;
		const root = document.documentElement;
		bar.style.maxWidth = '';
		if (matchMedia('(max-width: 760px)').matches) {
			delete root.dataset.header;
			return;
		}
		const part = (selector: string) => bar!.querySelector<HTMLElement>(selector)?.offsetWidth ?? 0;
		const tabs = bar.querySelector<HTMLElement>('.tabs');
		const style = getComputedStyle(bar);
		const padding = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
		// the logo keeps a little air (margin-right: auto) towards the tabs
		const need = part('.brand') + (tabs?.scrollWidth ?? 0) + part('.actions') + 2 * parseFloat(style.columnGap) + 24;
		if (need <= bar.clientWidth - padding) {
			delete root.dataset.header;
		} else if (need + padding <= header.clientWidth) {
			bar.style.maxWidth = `${Math.ceil(need + padding)}px`;
			delete root.dataset.header;
		} else {
			root.dataset.header = 'stacked';
		}
	}

	$effect(() => {
		if (!header || !bar) return;
		const observer = new ResizeObserver(() => fit());
		observer.observe(header);
		for (const el of bar.querySelectorAll('.brand, .tabs, .actions')) observer.observe(el);
		document.fonts?.ready.then(fit);
		fit();
		return () => observer.disconnect();
	});

	afterNavigate(() => {
		showCurrentTab();
		measure();
		open = null;
		rest = document.querySelector<HTMLElement>('.has-menu:hover')?.dataset.menu ?? null;
	});

	function toggle(id: string) {
		open = open === id ? null : id;
	}

	function onKeydown(event: KeyboardEvent) {
		if (event.key !== 'Escape' || !open) return;
		document.getElementById(`caret-${open}`)?.focus();
		open = null;
	}

	function onPointerdown(event: PointerEvent) {
		if (open && !(event.target as Element).closest(`[data-menu="${open}"]`)) open = null;
	}

	function onFocusout(event: FocusEvent, id: string) {
		const li = event.currentTarget as HTMLElement;
		if (open === id && !li.contains(event.relatedTarget as Node | null)) open = null;
	}

	// ----- theme: the saved choice (set in app.html) or the system preference -----
	let dark = $state(false);

	onMount(() => {
		const system = matchMedia('(prefers-color-scheme: dark)');
		const read = () => {
			const saved = document.documentElement.dataset.theme;
			dark = saved ? saved === 'dark' : system.matches;
		};
		read();
		// without a saved choice the theme follows the system, live
		system.addEventListener('change', read);
		return () => system.removeEventListener('change', read);
	});

	function toggleTheme() {
		const root = document.documentElement;
		const apply = () => {
			dark = !dark;
			const theme = dark ? 'dark' : 'light';
			root.dataset.theme = theme;
			try {
				localStorage.setItem('theme', theme);
			} catch {
				// private mode: theme still applies for this page view
			}
		};
		if (document.startViewTransition && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
			// the page cross-fades, the sky and this switch animate live (layout.css, Sky.svelte)
			root.classList.add('theme-switch');
			document.startViewTransition(apply).finished.finally(() => root.classList.remove('theme-switch'));
		} else {
			apply();
		}
	}
</script>

<svelte:window onkeydown={onKeydown} onpointerdown={onPointerdown} />

<header bind:this={header}>
	<div class="wrap bar" bind:this={bar}>
		<a class="brand" href="/">
			<img src={logo} alt="" width="32" height="32" />
			<span>mrxmrq</span>
		</a>

		<div class="strip">
			<nav aria-label={tr('Hauptnavigation', 'Main navigation')} bind:this={strip} class:more-left={more.left} class:more-right={more.right} onscroll={measure}>
				<ul class="tabs">
					{#each SECTIONS as section (section.id)}
						<li
							class="tab"
							class:active={current?.id === section.id}
							class:has-menu={!!section.items}
							class:open={open === section.id}
							class:rest={rest === section.id}
							data-tone={section.tone}
							data-menu={section.id}
							onpointerleave={() => (rest = null)}
							onfocusout={(e) => onFocusout(e, section.id)}
						>
							<a class="tab-link" href={section.href} aria-current={current?.id === section.id ? 'page' : undefined}>
								{section.label}
							</a>
							{#if section.items}
								<button
									id="caret-{section.id}"
									class="caret"
									aria-expanded={open === section.id}
									aria-controls="menu-{section.id}"
									aria-label={tr(`Menü ${section.label}`, `${section.label} menu`)}
									onclick={() => toggle(section.id)}
								>
									<PixelIcon name="chevron" size={16} />
								</button>
								<div class="menu" id="menu-{section.id}">
									<ul>
										{#each section.items as item (item.href)}
											<li class:separate={item.separate}>
												<a class="item" href={item.href} aria-current={isCurrent(item.href) ? 'page' : undefined}>
													<span class="ico" data-tone={item.tone}>
														{#if item.icon}<PixelIcon name={item.icon} size={16} />{/if}
													</span>
													<span class="txt">
														<span class="name">{item.label}</span>
														{#if item.description}<span class="desc">{item.description}</span>{/if}
													</span>
													{#if item.planned}
														<span class="badge">{tr('bald', 'soon')}</span>
													{:else if item.live}
														<span class="badge live">live</span>
													{/if}
												</a>
											</li>
										{/each}
									</ul>
									{#if section.all}
										<a class="all" href={section.all.href}>{section.all.label} →</a>
									{/if}
								</div>
							{/if}
						</li>
					{/each}
				</ul>
			</nav>
			<ScrollArrows row={strip} {more} />
		</div>

		<div class="actions">
			<button
				class="theme"
				onclick={toggleTheme}
				aria-label={dark ? tr('Helles Design', 'Light theme') : tr('Dunkles Design', 'Dark theme')}
				title={dark ? tr('Helles Design', 'Light theme') : tr('Dunkles Design', 'Dark theme')}
			>
				<!-- a little window into the sky: the sun sets, the moon rises (follows --nightfall) -->
				<span class="orb" aria-hidden="true">
					<svg class="sun" viewBox="0 0 8 8" width="16" height="16" shape-rendering="crispEdges">
						<path fill="currentColor" d="M3 0h2v1H3zM3 7h2v1H3zM0 3h1v2H0zM7 3h1v2H7zM1 1h1v1H1zM6 1h1v1H6zM1 6h1v1H1zM6 6h1v1H6zM2 2h4v4H2z" />
					</svg>
					<svg class="moon" viewBox="0 0 8 8" width="16" height="16" shape-rendering="crispEdges">
						<path fill="currentColor" d="M2 0h2v1H2zM1 1h2v1H1zM0 2h3v3H0zM0 5h4v1H0zM7 5h1v1H7zM1 6h6v1H1zM2 7h4v1H2z" />
					</svg>
				</span>
			</button>

			<button
				class="lang"
				onclick={() => setLang(i18n.lang === 'en' ? 'de' : 'en')}
				lang={i18n.lang === 'en' ? 'de' : 'en'}
				aria-label={i18n.lang === 'en' ? 'Auf Deutsch umstellen' : 'Switch to English'}
				title={i18n.lang === 'en' ? 'Auf Deutsch umstellen' : 'Switch to English'}
			>
				<span aria-hidden="true">{i18n.lang === 'en' ? 'EN' : 'DE'}</span>
			</button>

			<CoinPill />

			<a
				class="account"
				href={ACCOUNT.href}
				data-tone={ACCOUNT.tone}
				aria-current={current?.id === ACCOUNT.id ? 'page' : undefined}
				aria-label={account.user
					? tr(`Konto von ${account.user.name}`, `Account of ${account.user.name}`)
					: tr('Konto: anmelden oder registrieren', 'Account: sign in or sign up')}
				title={account.user ? tr(`Angemeldet als ${account.user.name}`, `Signed in as ${account.user.name}`) : tr('Anmelden', 'Sign in')}
			>
				<span class="avatar"><PixelIcon name={ACCOUNT.icon ?? 'user'} size={16} /></span>
				<!-- signed in, the coins next to it take the room of the name (it is in the title) -->
				{#if !account.user}<span class="account-label">{ACCOUNT.label}</span>{/if}
				{#if account.user}<span class="online" aria-hidden="true"></span>{/if}
			</a>
		</div>
	</div>
	<!-- reading progress, driven by the scroll position (where supported) -->
	<span class="progress" aria-hidden="true"></span>
</header>

<style>
	header {
		position: sticky;
		top: 0;
		z-index: 10;
		background: color-mix(in srgb, var(--paper) 86%, transparent);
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

	/* wider than the page content, so six tabs, logo and buttons keep to one row on laptops; wider
	   still when the pixel font is larger on a scaled screen (--pix-grow, app.html), and fit()
	   widens it to what the row really needs */
	.bar {
		--wrap: calc(1340px * var(--pix-grow, 1));
		position: relative;
		display: flex;
		align-items: center;
		gap: 10px 12px;
		min-height: 64px;
		flex-wrap: wrap;
		padding-block: 8px;
	}

	.brand {
		display: inline-flex;
		align-items: center;
		gap: 10px;
		margin-right: auto;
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

	/* ----- tabs ----- */
	/* part of the bar; on phones the frame for the arrows of the scrolling tabs */
	.strip {
		display: contents;
	}

	/* flat: the tabs stand in the bar itself, no frame around them */
	.tabs {
		display: flex;
		gap: 2px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.tab {
		position: relative;
		display: flex;
		transition: background var(--fast) var(--ease);
	}

	.tab-link {
		display: block;
		padding: 7px 9px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-decoration: none;
		white-space: nowrap;
	}

	.has-menu .tab-link {
		padding-right: 4px;
	}

	.caret {
		display: grid;
		place-items: center;
		width: 26px;
		padding: 0 4px 0 2px;
		border: 0;
		background: none;
		color: inherit;
		cursor: pointer;
	}

	.caret :global(svg) {
		transition: transform var(--fast) var(--ease);
	}

	.open .caret :global(svg) {
		transform: translateY(2px);
	}

	@media (hover: hover) {
		.tab:hover {
			background: color-mix(in srgb, var(--ink) 7%, transparent);
		}
	}

	/* the current section: a wash of its tone and a bar of it underneath */
	.tab.active {
		background: color-mix(in srgb, var(--tone) 22%, transparent);
	}

	.tab.active::after {
		content: '';
		position: absolute;
		inset: auto 0 0;
		height: 3px;
		background: var(--tone);
	}

	/* ----- dropdown ----- */
	/* hangs just below the header's bottom line */
	.menu {
		position: absolute;
		top: calc(100% + 24px);
		left: -4px;
		z-index: 20;
		display: none;
		width: 300px;
		padding: 8px;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline), var(--drop);
	}

	/* the last tab opens towards the left so the menu stays on screen */
	.tab:last-child .menu {
		left: auto;
		right: -4px;
	}

	/* bridge over the gap, so the pointer can travel from tab to menu */
	.menu::before {
		content: '';
		position: absolute;
		inset: -28px 0 100%;
	}

	.open .menu {
		display: block;
		animation: menu-in var(--fast) var(--ease) both;
	}

	@media (hover: hover) {
		.has-menu:not(.rest):hover .menu {
			display: block;
			animation: menu-in var(--fast) var(--ease) both;
		}
	}

	@keyframes menu-in {
		from {
			opacity: 0;
			translate: 0 -6px;
		}
	}

	.menu ul {
		display: grid;
		gap: 2px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.separate {
		margin-top: 4px;
		padding-top: 6px;
		border-top: 2px solid var(--paper-2);
	}

	.item {
		display: grid;
		grid-template-columns: 32px minmax(0, 1fr) auto;
		align-items: center;
		gap: 12px;
		padding: 8px;
		text-decoration: none;
		transition: background var(--fast) var(--ease);
	}

	.item:hover,
	.item[aria-current='page'] {
		background: var(--tone-soft);
	}

	.ico {
		display: grid;
		place-items: center;
		width: 32px;
		height: 32px;
		background: var(--tone);
		color: var(--tone-fg);
		box-shadow: var(--bevel), var(--outline-thin);
		margin: 2px;
	}

	.txt {
		display: grid;
		min-width: 0;
		line-height: 1.25;
	}

	.name {
		font-weight: 700;
	}

	.desc {
		overflow: hidden;
		font-size: 0.82rem;
		color: var(--ink-soft);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.badge {
		padding: 1px 6px;
		background: var(--paper-2);
		color: var(--ink-soft);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.7rem;
		font-weight: 800;
		text-transform: uppercase;
	}

	.badge.live {
		background: var(--grass);
		color: var(--on-tone);
	}

	.all {
		display: block;
		margin-top: 6px;
		padding: 10px 8px 4px;
		border-top: 2px solid var(--paper-2);
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
		text-decoration: none;
	}

	.all:hover {
		color: var(--ink-soft);
	}

	/* ----- theme switch and account ----- */
	.actions {
		display: flex;
		align-items: center;
		gap: 6px;
	}

	/* flat like the tabs: no frames, a soft wash under the pointer */
	.theme,
	.lang,
	.account {
		display: flex;
		align-items: center;
		justify-content: center;
		height: 40px;
		flex: none;
		border: 0;
		padding: 0;
		background: none;
		color: var(--ink);
		cursor: pointer;
		text-decoration: none;
		transition: background var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.theme:hover,
		.lang:hover,
		.account:hover {
			background: color-mix(in srgb, var(--ink) 7%, transparent);
		}
	}

	.theme {
		width: 40px;
	}

	/* the language: the current one in the pixel font, a square as wide as the sky button */
	.lang {
		justify-content: center;
		width: 40px;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 18px;
	}

	/* day sky; the night sky fades in on top, so both ends are exactly --sky and --night */
	.orb {
		position: relative;
		display: block;
		width: 28px;
		height: 28px;
		overflow: hidden;
		background: var(--sky);
		transition: --nightfall var(--dusk);
	}

	.orb::before,
	.orb::after {
		content: '';
		position: absolute;
		inset: 0;
	}

	.orb::before {
		background: var(--night);
		opacity: var(--nightfall);
	}

	/* a thin edge, so the night sky stands out from a dark header */
	.orb::after {
		z-index: 2;
		box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--ink) 18%, transparent);
	}

	:global(.theme-switch) .orb {
		view-transition-name: theme-orb;
	}

	.orb svg {
		position: absolute;
		z-index: 1;
		top: 6px;
		left: 6px;
	}

	.orb .sun {
		color: #ffe14f;
		translate: 0 calc(var(--nightfall) * 20px);
		opacity: calc(1 - var(--nightfall));
	}

	.orb .moon {
		color: var(--moon);
		translate: 0 calc((1 - var(--nightfall)) * 20px);
		opacity: var(--nightfall);
	}

	.account {
		position: relative;
		gap: 8px;
		padding: 0 10px 0 6px;
	}

	/* signed in: only the avatar (the coins beside it are as wide as the name was) */
	.account:not(:has(.account-label)) {
		width: 40px;
		padding: 0;
	}

	/* logged in: a small green pixel on the avatar */
	.online {
		position: absolute;
		left: 26px;
		top: 24px;
		width: 8px;
		height: 8px;
		background: var(--grass);
		box-shadow: 0 0 0 2px var(--paper);
	}

	.avatar {
		display: grid;
		place-items: center;
		width: 28px;
		height: 28px;
		background: var(--tone);
		color: var(--tone-fg);
	}

	.account-label {
		/* always 7 characters wide (Monocraft is monospaced): "Konto" and "Account" take the same
		   room, so switching the language never moves the tabs; signed in, the coins stand here
		   instead and the name is in the title */
		width: 7ch;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
		font-family: var(--font-display);
		font-size: var(--pix-2);
		line-height: 1;
	}

	/* on the Konto page: the same wash and bar as a current tab */
	.account[aria-current='page'] {
		background: color-mix(in srgb, var(--tone) 22%, transparent);
	}

	.account[aria-current='page']::after {
		content: '';
		position: absolute;
		inset: auto 0 0;
		height: 3px;
		background: var(--tone);
	}

	/* Logo, six tabs and the buttons in one row need about 1340px: narrower, the account button
	   shows only its icon, then the tabs move closer, then they get their own row (submenus stay).
	   The header's height for the layout is --header-h in layout.css. */
	@media (max-width: 1250px) {
		.tab-link {
			padding-inline: 7px;
		}

		.has-menu .tab-link {
			padding-right: 4px;
		}
	}

	/* the tabs' own row on small tablets: closer, so all six fit without scrolling */
	@media (max-width: 900px) and (min-width: 761px) {
		.tab-link {
			padding-inline: 5px;
		}

		.has-menu .tab-link {
			padding-right: 2px;
		}
	}

	@media (max-width: 1225px) {
		.actions {
			order: 2;
		}

		nav {
			order: 3;
			display: flex;
			justify-content: center;
			flex-basis: 100%;
		}
	}

	/* measured (fit()): logo, tabs and buttons don't fit one row, so the tabs get their own */
	@media (min-width: 761px) {
		:global(html[data-header='stacked']) .actions {
			order: 2;
		}

		:global(html[data-header='stacked']) nav {
			order: 3;
			display: flex;
			justify-content: center;
			flex-basis: 100%;
		}
	}

	/* signed in, the coins (CoinPill) take the name's room, only the coin below 1350px: the row
	   is full about 60px earlier, so the tabs get their own row from 1295px */
	@media (max-width: 1295px) and (min-width: 761px) {
		.bar:has(:global(.pill)) .actions {
			order: 2;
		}

		.bar:has(:global(.pill)) nav {
			order: 3;
			display: flex;
			justify-content: center;
			flex-basis: 100%;
		}
	}

	@media (max-width: 1350px) {
		.account {
			padding: 0;
		}

		.account-label {
			display: none;
		}
	}

	/* Phones and small tablets: logo and buttons in the first row, the tabs below without
	   submenus (the hub pages /games/ and /minecraft/ list everything), scrolling sideways */
	@media (max-width: 760px) {
		/* two rows of a small screen stay out of the way of the content */
		header {
			position: relative;
		}

		.bar {
			gap: 8px 12px;
		}

		.actions {
			order: 2;
		}

		.strip {
			position: relative;
			display: block;
			order: 3;
			flex-basis: 100%;
			min-width: 0;
		}

		nav {
			/* not the centring flexbox of the tablet row: it would push the scrolling strip out of reach */
			display: block;
			overflow-x: auto;
			overscroll-behavior-x: contain;
			scrollbar-width: none;
		}

		nav.more-right {
			mask-image: linear-gradient(90deg, #000 calc(100% - 40px), transparent);
		}

		nav.more-left {
			mask-image: linear-gradient(90deg, transparent, #000 40px);
		}

		nav.more-left.more-right {
			mask-image: linear-gradient(90deg, transparent, #000 40px, #000 calc(100% - 40px), transparent);
		}

		.tabs {
			justify-content: center;
			width: max-content;
			min-width: calc(100% - 4px);
		}

		.tab-link,
		.has-menu .tab-link {
			padding-inline: 9px;
		}

		.caret,
		.menu {
			display: none !important;
		}
	}
</style>
