<script lang="ts">
	import { i18n, tr } from '$lib/i18n';
	import { CATEGORIES_MAX, CATEGORIES_MIN, CATEGORY_MAX, categoryProblem, moved } from './rules';
	import type { Settings, Template } from './types';

	/**
	 * The host's category list: start from a template, then add, rename, sort and remove. Every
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

	const list = $derived(settings.categories);
	const full = $derived(list.length >= CATEGORIES_MAX);
	const least = $derived(list.length <= CATEGORIES_MIN);

	const names = (t: Template) => (i18n.lang === 'en' ? t.categoriesEn : t.categories);

	function choose(t: Template) {
		problem = null;
		onchange([...names(t)], t.id);
	}

	function add(event: SubmitEvent) {
		event.preventDefault();
		const name = fresh.trim();
		if (!name) return;
		problem = full ? tr(`Höchstens ${CATEGORIES_MAX} Kategorien.`, `At most ${CATEGORIES_MAX} categories.`) : categoryProblem(name, list);
		if (problem) return;
		onchange([...list, name], null);
		fresh = '';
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
</div>

<div class="head">
	<p class="count"><span class="num">{list.length}</span> {tr(`von ${CATEGORIES_MAX} Kategorien`, `of ${CATEGORIES_MAX} categories`)}</p>
	<p class="soft small">{settings.template ? tr('Aus der Vorlage', 'From the template') : tr('Eigene Liste', 'Your own list')}</p>
</div>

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
				<button type="button" class="tool" disabled={i === 0} aria-label={tr(`${name} nach oben`, `Move ${name} up`)} onclick={() => move(i, -1)}>▲</button>
				<button type="button" class="tool" disabled={i === list.length - 1} aria-label={tr(`${name} nach unten`, `Move ${name} down`)} onclick={() => move(i, 1)}>▼</button>
				<button type="button" class="tool remove" disabled={least} aria-label={tr(`${name} entfernen`, `Remove ${name}`)} onclick={() => remove(i)}>✕</button>
			</span>
		</li>
	{/each}
</ol>

<form class="add" onsubmit={add}>
	<input class="input" bind:value={fresh} maxlength={CATEGORY_MAX} disabled={full} placeholder={tr('Neue Kategorie', 'New category')} aria-label={tr('Neue Kategorie', 'New category')} />
	<button class="btn small" data-tone="grass" disabled={full || !fresh.trim()}>{tr('Dazu', 'Add')}</button>
</form>

<p class="message" role="status">
	{#if problem}<span class="error">{problem}</span>{:else if least}{tr(`Mindestens ${CATEGORIES_MIN} Kategorien.`, `At least ${CATEGORIES_MIN} categories.`)}{:else if full}{tr('Die Liste ist voll.', 'The list is full.')}{/if}
</p>

<style>
	.templates {
		display: flex;
		flex-wrap: wrap;
		gap: 6px;
	}

	.template {
		padding: 6px 10px;
		border: 0;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font: inherit;
		font-size: 0.9rem;
		font-weight: 800;
		cursor: pointer;
		transition: translate var(--fast) var(--ease);
	}

	@media (hover: hover) {
		.template:hover {
			translate: 0 -2px;
		}
	}

	.template[aria-pressed='true'] {
		background: var(--gold);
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
	}

	.head p {
		margin: 0;
	}

	.count {
		font-weight: 800;
	}

	.small {
		font-size: 0.85rem;
	}

	.list {
		display: grid;
		gap: 6px;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.list li {
		display: grid;
		grid-template-columns: 28px minmax(0, 1fr) auto;
		align-items: center;
		gap: 8px;
	}

	.index {
		color: var(--ink-soft);
		text-align: right;
	}

	.list .input {
		width: 100%;
		padding-block: 6px;
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.tools {
		display: flex;
		gap: 4px;
	}

	.tool {
		width: 32px;
		height: 32px;
		padding: 0;
		border: 0;
		background: var(--paper-2);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		font-size: 0.75rem;
		font-weight: 800;
		cursor: pointer;
	}

	.tool.remove {
		color: var(--redstone);
	}

	.tool:disabled {
		cursor: default;
		opacity: 0.35;
	}

	.add {
		display: flex;
		align-items: center;
		gap: 8px;
		padding-left: 36px;
	}

	.add .input {
		flex: 1;
		min-width: 0;
		width: auto;
		padding-block: 6px;
		box-shadow: var(--outline-thin);
		margin: 2px;
	}

	.add .btn {
		margin-block: 0 8px;
	}

	.add .btn:disabled {
		cursor: default;
		filter: grayscale(1);
		opacity: 0.55;
		transform: none;
	}

	.message {
		min-height: 22px;
		margin: 0;
		color: var(--ink-soft);
		font-size: 0.85rem;
		font-weight: 700;
	}

	.error {
		color: var(--redstone);
	}

	@media (max-width: 480px) {
		.list li {
			grid-template-columns: 22px minmax(0, 1fr) auto;
			gap: 4px;
		}

		.tool {
			width: 28px;
			height: 32px;
		}

		.add {
			padding-left: 0;
		}
	}
</style>
