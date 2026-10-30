<script lang="ts">
	import { Gold } from '$lib/aio/gold';
	import Scene from '$lib/aio/Scene.svelte';
</script>

<Scene name="gold" make={(canvas, hooks) => new Gold(canvas, hooks)} />
