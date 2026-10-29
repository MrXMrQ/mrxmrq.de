<script lang="ts">
	import { locale, tr } from '$lib/i18n';
	import { st } from '$lib/server-text';
	import { tick } from 'svelte';
	import type { KinoConnection } from './connection.svelte';

	/** The room's chat and its notices (joins, leaves, host changes); only in memory, gone with the room. */
	let { conn }: { conn: KinoConnection } = $props();

	const MAX = 300;
	let text = $state('');
	let list = $state<HTMLOListElement>();

	const time = (at: number) => new Date(at).toLocaleTimeString(locale(), { hour: '2-digit', minute: '2-digit' });

	// new lines scroll into view, unless someone scrolled up to read
	$effect(() => {
		void conn.feed.length;
		const el = list;
		if (!el) return;
		const atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 60;
		tick().then(() => {
			if (atBottom) el.scrollTop = el.scrollHeight;
		});
	});

	function send(event: SubmitEvent) {
		event.preventDefault();
		const message = text.trim();
		if (!message) return;
		conn.chat(message);
		text = '';
	}
</script>

<section class="chat" aria-labelledby="chat-h">
	<h2 id="chat-h" class="eyebrow">Chat</h2>
	<ol bind:this={list} aria-live="polite">
		{#each conn.feed as item (item.key)}
			{#if item.kind === 'chat'}
				<li class:mine={item.from === conn.room?.you}>
					<span class="who">{item.name}</span>
					<time datetime={new Date(item.at).toISOString()}>{time(item.at)}</time>
					<p>{item.text}</p>
				</li>
			{:else}
				<li class="notice">{st(item.text)}</li>
			{/if}
		{:else}
			<li class="notice">{tr('Noch still hier. Sag Hallo!', 'Quiet so far. Say hello!')}</li>
		{/each}
	</ol>
	<form onsubmit={send}>
		<label class="visually-hidden" for="chat-input">{tr('Nachricht', 'Message')}</label>
		<input id="chat-input" class="input" type="text" autocomplete="off" maxlength={MAX} placeholder={tr('Nachricht …', 'Message …')} bind:value={text} />
		<button class="btn small" type="submit" disabled={!text.trim()}>{tr('Senden', 'Send')}</button>
	</form>
</section>

<style>
	.chat {
		display: grid;
		gap: 8px;
	}

	.chat h2 {
		margin: 0;
	}

	ol {
		display: grid;
		align-content: start;
		gap: 6px;
		height: clamp(180px, 32vh, 340px);
		margin: 0;
		padding: 8px;
		overflow-y: auto;
		list-style: none;
		background: var(--white);
		color: var(--ink);
		box-shadow: var(--outline-thin);
		margin: 2px;
		overscroll-behavior: contain;
	}

	li {
		display: grid;
		grid-template-columns: minmax(0, 1fr) auto;
		gap: 0 8px;
		font-size: 0.9rem;
	}

	.who {
		font-weight: 800;
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.mine .who {
		color: color-mix(in srgb, var(--lava) 55%, var(--ink));
	}

	time {
		color: var(--ink-soft);
		font-size: 0.75rem;
	}

	li p {
		grid-column: 1 / -1;
		margin: 0;
		overflow-wrap: anywhere;
	}

	.notice {
		display: block;
		color: var(--ink-soft);
		font-size: 0.8rem;
		font-style: italic;
	}

	form {
		display: flex;
		gap: 4px;
	}

	form .input {
		flex: 1;
		min-width: 0;
		width: 100%;
	}

	form .btn {
		margin-block: 0;
	}

	.btn:disabled {
		opacity: 0.55;
		cursor: not-allowed;
	}
</style>
