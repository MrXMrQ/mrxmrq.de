<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
	import PixelIcon from '$lib/minecraft/PixelIcon.svelte';
	import { CATEGORIES_MAX, CATEGORIES_MIN, CATEGORY_MAX, categoriesMissing, categoryProblem, moved } from './rules';
	import type { Settings, Template } from './types';

	/**
	 * The host's category list: start from a template or from an empty own list, then add, rename,
	 * sort and remove. Every
	 * finished change goes to the server at once (and from there to everyone in the lobby); a
	 * change the list wouldn't allow stays here with its reason.
	 */
	let {
		settings,
		templates,
		onchange
	}: {
		settings: Settings;
		templates: Template[];
		/** the new list; `template` if it is a template as it stands */
		onchange: (categories: string[], template: string | null) => void;
	} = $props();

	let fresh = $state('');
	let problem = $state<string | null>(null);
	/** a list changed by hand is work: emptying it takes a second click */
	let asking = $state(false);
	let askTimer: ReturnType<typeof setTimeout> | undefined;
	let adder = $state<HTMLInputElement>();

	$effect(() => () => clearTimeout(askTimer));

	const list = $derived(settings.categories);
	const full = $derived(list.length >= CATEGORIES_MAX);
	const missing = $derived(categoriesMissing(list));

	const names = (t: Template) => (i18n.lang === 'en' ? t.categoriesEn : t.categories);

	function choose(t: Template) {
		problem = null;
		asking = false;
		onchange([...names(t)], t.id);
	}

	function ownList() {
		problem = null;
		clearTimeout(askTimer);
		if (!settings.template && list.length && !asking) {
			asking = true;
			askTimer = setTimeout(() => (asking = false), 3000);
			return;
		}
		asking = false;
		if (list.length || settings.template) onchange([], null);
		adder?.focus();
	}

	function add(event: SubmitEvent) {
		event.preventDefault();
		const name = fresh.trim();
		if (!name) return;
		problem = full ? tr(`Höchstens ${CATEGORIES_MAX} Kategorien.`, `At most ${CATEGORIES_MAX} categories.`) : categoryProblem(name, list);
		if (problem) return;
		onchange([...list, name], null);
		fresh = '';
		adder?.focus();
	}

	function rename(index: number, input: HTMLInputElement) {
		const name = input.value.trim();
		if (name === list[index]) return;
		problem = categoryProblem(name, list, index);
		if (problem) {
			input.value = list[index];
			return;
		}
		onchange(list.map((c, i) => (i === index ? name : c)), null);
	}

	function remove(index: number) {
		problem = null;
		onchange(list.filter((_, i) => i !== index), null);
	}

	function move(index: number, step: -1 | 1) {
		problem = null;
		onchange(moved(list, index, step), null);
	}
</script>

<div class="templates" role="group" aria-label={tr('Vorlagen', 'Templates')}>
	{#each templates as t (t.id)}
		<button type="button" class="template" aria-pressed={settings.template === t.id} title={names(t).join(' · ')} onclick={() => choose(t)}>
			{i18n.lang === 'en' ? t.nameEn : t.name}
		</button>
	{/each}
	<button type="button" class="template own" class:asking aria-pressed={!settings.template} title={tr('Startet mit einer leeren Liste', 'Starts with an empty list')} onclick={ownList} onblur={() => (asking = false)}>
		{asking ? tr('Liste wirklich leeren?', 'Really empty the list?') : tr('Eigene', 'Custom')}
	</button>
</div>

<div class="head">
	<p class="count">{tr(`${list.length} von ${CATEGORIES_MAX} Kategorien`, `${list.length} of ${CATEGORIES_MAX} categories`)}</p>
	<p class="soft small">
		{#if missing}{tr(`Mindestens ${CATEGORIES_MIN}`, `At least ${CATEGORIES_MIN}`)}{:else if settings.template}{tr('Aus der Vorlage', 'From the template')}{:else}{tr('Eigene Liste', 'Your own list')}{/if}
	</p>
</div>

{#if !list.length}
	<p class="empty soft">{tr('Noch leer. Schreib unten deine erste Kategorie hinein.', 'Still empty. Write your first category below.')}</p>
{/if}

<ol class="list">
	{#each list as name, i (name)}
		<li>
			<span class="index num">{i + 1}</span>
			<input
				class="input"
				value={name}
				maxlength={CATEGORY_MAX}
				aria-label={tr(`Kategorie ${i + 1}`, `Category ${i + 1}`)}
				onchange={(e) => rename(i, e.currentTarget)}
				onkeydown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
			/>
			<span class="tools">
				<button type="button" class="tool" disabled={i === 0} aria-label={tr(`${name} nach oben`, `Move ${name} up`)} onclick={() => move(i, -1)}><PixelIcon name="arrow" size={16} /></button>
				<button type="button" class="tool" disabled={i === list.length - 1} aria-label={tr(`${name} nach unten`, `Move ${name} down`)} onclick={() => move(i, 1)}><PixelIcon name="fall" size={16} /></button>
				<button type="button" class="tool remove" aria-label={tr(`${name} entfernen`, `Remove ${name}`)} onclick={() => remove(i)}><PixelIcon name="cross" size={16} /></button>
			</span>
		</li>
	{/each}
</ol>

<form class="add" onsubmit={add}>
	<span class="index" aria-hidden="true">+</span>
	<input class="input" bind:this={adder} bind:value={fresh} maxlength={CATEGORY_MAX} disabled={full} placeholder={tr('Neue Kategorie', 'New category')} aria-label={tr('Neue Kategorie', 'New category')} />
	<button class="btn small" data-tone="grass" disabled={full || !fresh.trim()}>{tr('Dazu', 'Add')}</button>
</form>

{#if problem || full}
	<p class="message" role="status">
		{#if problem}<span class="error">{problem}</span>{:else}{tr('Die Liste ist voll.', 'The list is full.')}{/if}
	</p>
{/if}

<style>
	/* three even columns, two on a phone: no template left alone in a row */
	.templates {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 6px;
	}

	.template {
		min-height: 38px;
		padding: 6px 8px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font: inherit;
		font-size: 0.9rem;
		font-weight: 800;
		line-height: 1.15;
		cursor: pointer;
		transition:
			translate var(--fast) var(--ease),
			background var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.template:hover {
			translate: 0 -2px;
		}
	}

	.template[aria-pressed='true'] {
		background: var(--gold);
		color: var(--on-tone);
		box-shadow: var(--bevel), var(--outline-thin);
	}

	.own {
		grid-column: 1 / -1;
	}

	.template.asking {
		background: var(--redstone);
		color: var(--on-tone);
	}

	.template:focus-visible,
	.tool:focus-visible {
		outline: 3px solid var(--focus);
		outline-offset: 2px;
	}

	.head {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		justify-content: space-between;
		gap: 2px 12px;
		padding-top: 4px;
	}

	.head p {
		margin: 0;
	}

	.count {
		font-weight: 800;
	}

	.small:not(.btn) {
		font-size: 0.85rem;
		font-weight: 600;
	}

	/* the list and the line below it share their columns: number, name, tools */
	.list,
	.add {
		--tools: 116px;
		--number: 28px;
	}

	.list {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.list li,
	.add {
		display: grid;
		grid-template-columns: var(--number) minmax(0, 1fr) var(--tools);
		align-items: center;
		gap: 8px;
	}

	.index {
		color: var(--ink-soft);
		font-weight: 800;
		text-align: right;
	}

	.list .input,
	.add .input {
		width: calc(100% - 4px);
		min-height: 38px;
		padding-block: 6px;
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.list .input:focus,
	.add .input:focus {
		box-shadow: var(--outline-thin), 0 0 0 calc(var(--px) + 2px) var(--gold);
	}

	.tools {
		display: grid;
		grid-template-columns: repeat(3, minmax(0, 1fr));
		gap: 4px;
	}

	.tool {
		display: grid;
		place-items: center;
		height: 34px;
		padding: 0;
		border: 0;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		cursor: pointer;
		transition: translate var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.tool:not(:disabled):hover {
			translate: 0 -2px;
		}
	}

	.tool.remove {
		color: var(--redstone);
	}

	.tool:disabled {
		cursor: default;
		opacity: 0.3;
	}

	.add .btn {
		min-height: 38px;
		margin: 2px 8px 6px 2px;
		padding-inline: 6px;
	}

	.add .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}

	.empty {
		margin: 0;
		padding: 14px 12px;
		box-shadow: inset 0 0 0 2px color-mix(in srgb, var(--ink) 18%, transparent);
		font-weight: 700;
		text-align: center;
	}

	.list:empty {
		display: none;
	}

	.message {
		margin: 0;
		color: var(--ink-soft);
		font-size: 0.85rem;
		font-weight: 700;
	}

	.error {
		color: var(--redstone);
	}

	@media (max-width: 480px) {
		.templates {
			grid-template-columns: repeat(2, minmax(0, 1fr));
		}

		.list,
		.add {
			--tools: 100px;
			--number: 18px;
		}

		.list li,
		.add {
			gap: 4px;
		}
	}
</style>
