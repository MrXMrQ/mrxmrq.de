<script lang="ts">
	/**
	 * A button for a step that can't be undone (closing a question, ending the game): the first
	 * click only asks, the second within a few seconds does it. Nothing happens by accident.
	 */
	let {
		label,
		confirm,
		disabled = false,
		onconfirm
	}: {
		label: string;
		/** what it says while it waits for the second click */
		confirm: string;
		disabled?: boolean;
		onconfirm: () => void;
	} = $props();

	let asking = $state(false);
	let timer: ReturnType<typeof setTimeout> | undefined;

	function click() {
		if (!asking) {
			asking = true;
			timer = setTimeout(() => (asking = false), 3000);
			return;
		}
		clearTimeout(timer);
		asking = false;
		onconfirm();
	}

	$effect(() => () => clearTimeout(timer));
</script>

<button class="btn small danger" class:asking {disabled} onclick={click} onblur={() => (asking = false)}>
	{asking ? confirm : label}
</button>

<style>
	/* the same button, in the colour of danger; red all over while it asks */
	.danger {
		--btn-fg: var(--redstone);
	}

	.asking {
		--btn-bg: var(--redstone);
		--btn-fg: var(--on-tone);
	}

	.danger:disabled {
		cursor: default;
		opacity: 0.55;
		transform: none;
	}
</style>
